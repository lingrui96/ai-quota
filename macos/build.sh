#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
APP_DIR="$SCRIPT_DIR/build/AIQuotaBar.app"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
CLI_PATH="$REPO_ROOT/bin/ai-quota"

mkdir -p "$MACOS_DIR"

echo "正在編譯 AIQuotaBar.swift..."
swiftc -O -framework AppKit \
  "$SCRIPT_DIR/AIQuotaBar.swift" \
  -o "$MACOS_DIR/AIQuotaBar"

cat > "$CONTENTS_DIR/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>zh_TW</string>
  <key>CFBundleExecutable</key>
  <string>AIQuotaBar</string>
  <key>CFBundleIdentifier</key>
  <string>com.local.ai-quota-bar</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>AIQuotaBar</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>0.1.0</string>
  <key>CFBundleVersion</key>
  <string>1</string>
  <key>LSUIElement</key>
  <true/>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>AIQuotaCLIPath</key>
  <string>${CLI_PATH}</string>
</dict>
</plist>
PLIST

chmod +x "$MACOS_DIR/AIQuotaBar"
echo "編譯完成：$APP_DIR"
