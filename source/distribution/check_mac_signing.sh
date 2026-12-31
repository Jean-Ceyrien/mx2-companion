#!/bin/bash
# Prove, with throwaway keys, that a fixed certificate gives every version the same identity for macOS,
# and that Sparkle accepts the move from an ad hoc version to a signed one.
# Usage: check_mac_signing.sh Sparkle-2.10.1.tar.xz   (macOS, meant for CI)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
keychain="$work/check.keychain-db"
server=
cleanup() { [ -z "$server" ] || kill "$server" || true; security delete-keychain "$keychain" 2>/dev/null || true; rm -rf "$work"; }
trap cleanup EXIT
mkdir "$work/sparkle" && tar -xJf "$1" -C "$work/sparkle"

echo '== Throwaway certificate, imported like the real one'
/usr/bin/openssl req -x509 -newkey rsa:2048 -nodes -days 2 -keyout "$work/key.pem" -out "$work/cert.pem" -config <(printf '%s\n' \
  '[req]' 'distinguished_name=dn' 'x509_extensions=ext' 'prompt=no' '[dn]' 'CN=MX2 Companion CI throwaway' \
  '[ext]' 'basicConstraints=critical,CA:false' 'keyUsage=critical,digitalSignature' 'extendedKeyUsage=critical,codeSigning') 2>/dev/null
/usr/bin/openssl pkcs12 -export -inkey "$work/key.pem" -in "$work/cert.pem" -passout pass:throwaway -out "$work/cert.p12"
sha1="$(/usr/bin/openssl x509 -in "$work/cert.pem" -noout -fingerprint -sha1 | cut -d= -f2 | tr -d :)"
MAC_SIGNING_P12="$(base64 -i "$work/cert.p12")" MAC_SIGNING_PASSWORD=throwaway MAC_SIGNING_SHA1="$sha1" \
  bash "$here/import_signing_certificate.sh" "$keychain"

echo '== Throwaway Sparkle key'
swift - > "$work/keys" <<'S'
import CryptoKit
let key = Curve25519.Signing.PrivateKey()
print(key.rawRepresentation.base64EncodedString())
print(key.publicKey.rawRepresentation.base64EncodedString())
S
head -1 "$work/keys" > "$work/ed.key"; public="$(tail -1 "$work/keys")"
port=8765

echo '== Test app: "check update" runs its own Sparkle, as MX2 Companion does'
cat > "$work/check.m" <<'M'
#import <Cocoa/Cocoa.h>
#import <Sparkle/Sparkle.h>
@interface Driver : NSObject <SPUUserDriver>
@end
@implementation Driver
- (void)stop:(NSString *)why error:(NSError *)error { NSLog(@"%@: %@", why, error); exit(1); }
- (void)showUpdatePermissionRequest:(SPUUpdatePermissionRequest *)r reply:(void (^)(SUUpdatePermissionResponse *))reply {
  reply([[SUUpdatePermissionResponse alloc] initWithAutomaticUpdateChecks:NO sendSystemProfile:NO]);
}
- (void)showUserInitiatedUpdateCheckWithCancellation:(void (^)(void))c {}
- (void)showUpdateFoundWithAppcastItem:(SUAppcastItem *)i state:(SPUUserUpdateState *)s reply:(void (^)(SPUUserUpdateChoice))reply {
  NSLog(@"Sparkle found version %@", i.versionString); reply(SPUUserUpdateChoiceInstall);
}
- (void)showUpdateReleaseNotesWithDownloadData:(SPUDownloadData *)d {}
- (void)showUpdateReleaseNotesFailedToDownloadWithError:(NSError *)e {}
- (void)showUpdateNotFoundWithError:(NSError *)e acknowledgement:(void (^)(void))a { [self stop:@"Sparkle found no update" error:e]; }
- (void)showUpdaterError:(NSError *)e acknowledgement:(void (^)(void))a { [self stop:@"Sparkle refused the update" error:e]; }
- (void)showDownloadInitiatedWithCancellation:(void (^)(void))c {}
- (void)showDownloadDidReceiveExpectedContentLength:(uint64_t)l {}
- (void)showDownloadDidReceiveDataOfLength:(uint64_t)l {}
- (void)showDownloadDidStartExtractingUpdate {}
- (void)showExtractionReceivedProgress:(double)p {}
- (void)showReadyToInstallAndRelaunch:(void (^)(SPUUserUpdateChoice))reply { NSLog(@"Sparkle is ready to install"); reply(SPUUserUpdateChoiceInstall); }
- (void)showInstallingUpdateWithApplicationTerminated:(BOOL)done retryTerminatingApplication:(void (^)(void))retry {
  if (!done) dispatch_async(dispatch_get_main_queue(), ^{ [NSApp terminate:nil]; });
}
- (void)showUpdateInstalledAndRelaunched:(BOOL)r acknowledgement:(void (^)(void))a { a(); }
- (void)dismissUpdateInstallation {}
@end
int main(int argc, char **argv) { @autoreleasepool {
  if (argc < 2 || strcmp(argv[1], "update")) return 0; // Sparkle relaunches the installed app: nothing to do
  [NSApplication sharedApplication].activationPolicy = NSApplicationActivationPolicyAccessory;
  Driver *driver = [Driver new];
  SPUUpdater *updater = [[SPUUpdater alloc] initWithHostBundle:NSBundle.mainBundle applicationBundle:NSBundle.mainBundle userDriver:driver delegate:nil];
  dispatch_async(dispatch_get_main_queue(), ^{
    NSError *error = nil;
    if (![updater startUpdater:&error]) [driver stop:@"Sparkle did not start" error:error];
    [updater checkForUpdates];
  });
  [NSApp run];
} }
M
clang -fobjc-arc -F "$work/sparkle" -framework Cocoa -framework Sparkle -Wl,-rpath,@executable_path/../Frameworks "$work/check.m" -o "$work/check"

make_app() { # version, identity
  local app="$work/v$1/Signing Check.app"
  mkdir -p "$app/Contents/MacOS" "$app/Contents/Frameworks"
  cp "$work/check" "$app/Contents/MacOS/check"
  cp -R "$work/sparkle/Sparkle.framework" "$app/Contents/Frameworks/"
  python3 - "$app/Contents/Info.plist" "$1" "$public" "http://127.0.0.1:$port/appcast.xml" <<'P'
import plistlib, sys
path, version, public, feed = sys.argv[1:]
with open(path, 'wb') as f:
    plistlib.dump({'CFBundleIdentifier': 'community.mx2.signing-check', 'CFBundleName': 'Signing Check',
                   'CFBundleExecutable': 'check', 'CFBundlePackageType': 'APPL', 'CFBundleVersion': version,
                   'CFBundleShortVersionString': version, 'SUFeedURL': feed, 'SUPublicEDKey': public,
                   'SUVerifyUpdateBeforeExtraction': True, 'SURequireSignedFeed': True,
                   'SUSignedFeedFailureExpirationInterval': 0, 'SUEnableAutomaticChecks': False,
                   'NSAppTransportSecurity': {'NSAllowsLocalNetworking': True}}, f)
P
  codesign --force --sign - "$app"
  [ "$2" = - ] || codesign --force --deep --preserve-metadata=identifier,entitlements --sign "$2" "$app"
  codesign --verify --deep --strict "$app"
}
requirement() { codesign -d -r- "$1" 2>/dev/null | sed -n 's/^.*designated => //p'; }
accepts() { codesign --verify -R="$(requirement "$1")" "$2" 2>/dev/null; } # does macOS see $2 as the app $1?

make_app 1 -; make_app 2 -; make_app 3 "$sha1"; make_app 4 "$sha1"
app() { echo "$work/v$1/Signing Check.app"; }
for v in 1 2 3 4; do echo "v$v: $(requirement "$(app $v)")"; done
! accepts "$(app 1)" "$(app 2)" || { echo 'Unexpected: two ad hoc versions share an identity'; exit 1; }
echo 'OK ad hoc -> ad hoc: another app for macOS (today)'
! accepts "$(app 2)" "$(app 3)" || { echo 'Unexpected: ad hoc and signed versions share an identity'; exit 1; }
echo 'OK ad hoc -> certificate: another app one last time'
accepts "$(app 3)" "$(app 4)" || { echo 'FAILED: two signed versions do not share an identity'; exit 1; }
echo 'OK certificate -> certificate: same app for macOS'

mkdir "$work/feed" "$work/installed"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$work/feed" >/dev/null 2>&1 & server=$!
ditto "$(app 2)" "$work/installed/Signing Check.app"
for v in 3 4; do
  rm -rf "$work/feed/"*
  ditto -c -k --norsrc --noextattr --keepParent "$(app $v)" "$work/feed/check-$v.zip"
  "$work/sparkle/bin/generate_appcast" --ed-key-file "$work/ed.key" --maximum-deltas 0 \
    --download-url-prefix "http://127.0.0.1:$port/" "$work/feed"
  "$work/installed/Signing Check.app/Contents/MacOS/check" update &
  updater=$!
  # The app quits before Autoupdate replaces it: wait for the end of both.
  for _ in $(seq 90); do kill -0 "$updater" 2>/dev/null || pgrep -x Autoupdate >/dev/null || break; sleep 1; done
  kill "$updater" 2>/dev/null && { echo "FAILED: Sparkle timed out on v$v"; exit 1; }
  wait "$updater" || { echo "FAILED: Sparkle did not install v$v, see its message above"; exit 1; }
  installed="$(plutil -extract CFBundleVersion raw "$work/installed/Signing Check.app/Contents/Info.plist")"
  [ "$installed" = "$v" ] || { echo "FAILED: version $installed installed instead of $v"; exit 1; }
  codesign --verify --deep --strict "$work/installed/Signing Check.app"
  echo "OK Sparkle installed v$v"
done
accepts "$(app 3)" "$work/installed/Signing Check.app"
echo 'OK the app installed by Sparkle keeps the identity of the previous signed version'
