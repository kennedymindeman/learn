#!/bin/sh
# Archive Learn and upload it to TestFlight; testers in the app's internal group get
# each build automatically. Signs with the App Store Connect API key in
# ~/.config/ios-signing/ (asc.env names ASC_KEY_ID and ASC_ISSUER_ID) and the
# certificate in the ios-signing keychain, as Xcode does.
# An ssh or agent shell can't see user keychains, so it re-runs itself as a one-shot
# launchd job in the logged-in GUI session and waits (needs the developer logged in at the
# console). Agent shells without SSH_CONNECTION: run with SSH_CONNECTION=forced.
#
# Versions (learn#89): pyproject.toml's version is the only number anyone manages. Every
# upload bumps it and commits that, retries included (a failed upload is retried as the next
# patch): minor when you can do something new, patch for fixes, behaviour or look changes, and
# retries. version.py derives the build number (major × 10000 + minor × 100 + patch), which
# project.yml's Version build phase writes into every build, and here refuses one not above
# line 2 of ~/.config/learn-ios/last-upload, which holds the last upload's commit and build.
# --dry-run prints the version and build and stops.
set -eu

VB=$("$(dirname "$0")/version.py" ~/.config/learn-ios/last-upload)
VERSION=${VB% *} BUILD=${VB#* }
echo "Learn $VERSION ($BUILD)"
[ "${1:-}" = --dry-run ] && exit 0

if [ -n "${SSH_CONNECTION:-}" ]; then
  SELF=$(cd "$(dirname "$0")" && pwd)/$(basename "$0")
  LOG=$(mktemp -t learn-testflight)
  rm -f "$LOG.status"
  cat > "$LOG.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>learn-testflight</string>
<key>ProgramArguments</key><array><string>/bin/sh</string><string>-c</string>
<string>"$SELF"; echo \$? > "$LOG.status"</string></array>
<key>EnvironmentVariables</key><dict>
<key>PATH</key><string>$PATH</string><key>HOME</key><string>$HOME</string>
</dict>
<key>StandardOutPath</key><string>$LOG</string><key>StandardErrorPath</key><string>$LOG</string>
<key>RunAtLoad</key><true/>
</dict></plist>
EOF
  launchctl bootout "gui/$(id -u)/learn-testflight" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$LOG.plist"
  i=0
  while [ ! -s "$LOG.status" ]; do
    i=$((i + 1))
    [ "$i" -gt 720 ] && echo 124 > "$LOG.status" && echo "Timed out after 60 min" >> "$LOG"
    sleep 5
  done
  launchctl bootout "gui/$(id -u)/learn-testflight" 2>/dev/null || true
  cat "$LOG"
  echo "log: $LOG"
  exit "$(cat "$LOG.status")"
fi

KC=~/Library/Keychains/ios-signing.keychain-db
# Through stdin, so the password never shows in ps.
printf 'unlock-keychain -p "%s" %s\n' "$(cat ~/.config/ios-signing/keychain.pass)" "$KC" | security -i
. ~/.config/ios-signing/asc.env
KEY="-authenticationKeyPath $HOME/.config/ios-signing/AuthKey_$ASC_KEY_ID.p8 -authenticationKeyID $ASC_KEY_ID -authenticationKeyIssuerID $ASC_ISSUER_ID"

cd "$(dirname "$0")/.."
xcodegen generate -q
rm -rf build && mkdir build
cat > build/ExportOptions.plist <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>method</key><string>app-store-connect</string>
<key>destination</key><string>upload</string>
<key>teamID</key><string>LQ6N9KX7C5</string>
<key>signingStyle</key><string>automatic</string>
</dict></plist>
EOF
# shellcheck disable=SC2086
xcodebuild -project Learn.xcodeproj -scheme Learn -configuration Release \
  -destination generic/platform=iOS -archivePath build/Learn.xcarchive \
  -allowProvisioningUpdates $KEY \
  OTHER_CODE_SIGN_FLAGS="--keychain $KC" archive
# shellcheck disable=SC2086
xcodebuild -exportArchive -archivePath build/Learn.xcarchive \
  -exportOptionsPlist build/ExportOptions.plist -exportPath build/export \
  -allowProvisioningUpdates $KEY
mkdir -p ~/.config/learn-ios
printf '%s\n%s\n' "$(git rev-parse HEAD)" "$BUILD" > ~/.config/learn-ios/last-upload
