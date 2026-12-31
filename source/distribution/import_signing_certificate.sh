#!/bin/bash
# Import the fixed Mac signing certificate into a temporary keychain (CI only).
# Reads MAC_SIGNING_P12 (base64), MAC_SIGNING_PASSWORD and MAC_SIGNING_SHA1 from the environment.
# Never prints the key. Delete the keychain afterwards: security delete-keychain "$1"
set -euo pipefail
keychain="$1"
: "${MAC_SIGNING_P12:?Add the secret MAC_SIGNING_P12}" "${MAC_SIGNING_PASSWORD:?Add the secret MAC_SIGNING_PASSWORD}"
: "${MAC_SIGNING_SHA1:?Set the variable MAC_SIGNING_SHA1}"
folder="$(mktemp -d)"
trap 'rm -rf "$folder"' EXIT
(umask 077; printf %s "$MAC_SIGNING_P12" | base64 -D > "$folder/certificate.p12")
password="$(uuidgen)"
security create-keychain -p "$password" "$keychain"
security set-keychain-settings -t 3600 "$keychain"
security unlock-keychain -p "$password" "$keychain"
security import "$folder/certificate.p12" -k "$keychain" -P "$MAC_SIGNING_PASSWORD" -T /usr/bin/codesign >/dev/null
security set-key-partition-list -S apple-tool:,apple: -s -k "$password" "$keychain" >/dev/null
# codesign only searches the listed keychains.
security list-keychains -d user -s "$keychain" $(security list-keychains -d user | tr -d '"')
# Another certificate would be another app for macOS: every user would lose the djay access again.
security find-identity -p codesigning "$keychain" | grep -qi "$MAC_SIGNING_SHA1" \
  || { echo "::error::The certificate does not match MAC_SIGNING_SHA1"; exit 1; }
