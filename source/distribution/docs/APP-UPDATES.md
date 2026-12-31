# Publishing macOS app updates

The first release with Sparkle is installed from the normal Mac download. Subsequent versions can be installed from Companion once their update archives are listed in the signed feed.

## Set up the signing key

Use the [official Sparkle 2.10.1 archive](https://github.com/sparkle-project/Sparkle/releases/tag/2.10.1). Its SHA-256 is `1a856d2a9edb8e628de88121d7be04cf0e2167f8641650b78fca00b14244cf27`. The build verifies this checksum before embedding the framework. Extract the archive to a local folder and set `SPARKLE_DIR` to that folder. Set `SPARKLE_ARCHIVE` to the path to the original archive.

```sh
"$SPARKLE_DIR/bin/generate_keys" --account mx2-companion
```

Sparkle keeps the production private key in the macOS Keychain. Keep a secure backup and reuse that key for future releases. The app embeds only the public key. Sparkle and its EdDSA signing tools are free. Apple Developer ID signing and notarization are separate from Sparkle.

## Build and publish

Run the following from the source directory in the Mac build environment. Set `VERSION` to the release version, `BUILD_NUMBER` to a positive integer greater than the previous release, and `UPDATE_DIR` to a staging directory for signed downloads.

```sh
PUBLIC_KEY="$("$SPARKLE_DIR/bin/generate_keys" --account mx2-companion -p)"
python distribution/build_desktop.py --version "$VERSION" --build-number "$BUILD_NUMBER" \
  --sparkle-archive "$SPARKLE_ARCHIVE" --sparkle-public-key "$PUBLIC_KEY"

mkdir -p "$UPDATE_DIR"
UPDATE_NAME="MX2-Companion-$VERSION-Sparkle-arm64"
ditto -c -k --norsrc --noextattr --keepParent \
  "release/MX2-Companion-$VERSION-macOS-arm64/MX2 Companion.app" \
  "$UPDATE_DIR/$UPDATE_NAME.zip"
```

Write the complete release notes in `$UPDATE_DIR/$UPDATE_NAME.html`, converted from `distribution/release-notes/$VERSION.md`; the GitHub release text is that same Markdown file. Copy the previously published `appcast.xml` into the staging directory for subsequent releases to retain its entries. Generate the new entry and sign the feed with the production key.

```sh
"$SPARKLE_DIR/bin/generate_appcast" --account mx2-companion \
  --versions "$BUILD_NUMBER" --maximum-deltas 0 --embed-release-notes \
  --link "https://jean-ceyrien.github.io/mx2-companion/" \
  --download-url-prefix "https://github.com/Jean-Ceyrien/mx2-companion/releases/download/v$VERSION/" \
  "$UPDATE_DIR"
```

Attach the normal Mac download and the Sparkle app-only ZIP to the GitHub release. After the ZIP is downloadable, place the generated file at `docs/appcast.xml` in the GitHub repository. The Pages workflow publishes it at `https://jean-ceyrien.github.io/mx2-companion/appcast.xml`. Serve its exact bytes. Verify that the deployed feed references the correct release and that an older build installs it.

See [Sparkle's publishing guide](https://sparkle-project.org/documentation/publishing/) for signing and appcast details.


## Public preview feed

Use the separate Keychain account `mx2-companion-preview` and the feed at `https://raw.githubusercontent.com/Jean-Ceyrien/mx2-companion/preview-updates/appcast.xml` for builds ending in `-test`. Add the official preview URL using `--sparkle-feed`. Publish the app-only ZIP to the GitHub prerelease and the signed appcast to the root of the `preview-updates` branch. Reuse the preview key and increment the build number for each preview. Preview builds use their own app identifier and preferences.

## Fixed Mac signature

macOS remembers a permission (access to djay's data, for example) for one signing identity. An ad hoc signature is new in every build, so each update looks like another app and the user has to allow djay Pro again. Public releases are therefore signed with one self-signed certificate, reused forever.

- The certificate and its private key live only in the maintainer's Keychain and in the `release` environment of GitHub Actions: secrets `MAC_SIGNING_P12` (base64 of the .p12) and `MAC_SIGNING_PASSWORD`, plus the variable `MAC_SIGNING_SHA1` (the certificate's SHA-1, public). Never commit the .p12 or print it in a log.
- Keep a secure backup. With another certificate, every user has to allow djay Pro again. The build stops if the certificate does not match `MAC_SIGNING_SHA1`.
- The first release signed this way is still a new app for macOS. Tell users in its release notes to do it one last time: Files & Folders → MX2 Companion → select djay Pro, click −, then turn it on when it comes back.
- This is not an Apple Developer ID: the app is still not notarized, and the first launch of a manual download still needs Open Anyway.

`distribution/check_mac_signing.sh` checks the identity macOS sees and a real Sparkle update from an ad hoc version to a signed one, in the Tests workflow, with throwaway keys. It cannot check the Files & Folders switch itself: try that on a Mac.

## Build a release in GitHub Actions

The **Release** workflow builds the Mac and Windows packages from the same commit, installs every build dependency by SHA-256 hash, runs the unit tests, publishes `SHA256SUMS.txt` with a build provenance attestation and opens a **draft** release. It does not sign the appcast: the Sparkle private key stays in your Keychain.

1. Once: in the repository settings, add the variable `SPARKLE_PUBLIC_KEY` (output of `generate_keys --account mx2-companion -p`) and, under Environments, give the `release` environment yourself as required reviewer and the Mac signing secrets described above.
2. Set `VERSION` in `distribution/build_desktop.py` and write `distribution/release-notes/<version>.md` from `TEMPLATE.md`. The workflow refuses to build without its five sections: Major changes, Minor changes, Tested on hardware, Tested without hardware, Experimental. The Windows build skips the MIDI port self-test there (GitHub's machines lack Windows MIDI Services): check it on a Windows 11 25H2 PC.
3. Run it: `gh workflow run release.yml -f version=<version> -f build_number=<build number>`.
4. Download the draft's files, check them against `SHA256SUMS.txt` and `gh attestation verify`, then test them on the MX2.
5. Sign the appcast locally with `generate_appcast` as above, from the draft's Sparkle ZIP. The feed signs those exact bytes: if you rebuild the draft, delete the old draft first and sign again.
6. Publish the draft, check that the Sparkle ZIP downloads, then merge the website changes (its download links need the published files) and merge `docs/appcast.xml` into `main`. The Pages workflow publishes it; compare the live feed with the signed file.

Anyone can check a download with `gh attestation verify <file> --repo Jean-Ceyrien/mx2-companion`.
