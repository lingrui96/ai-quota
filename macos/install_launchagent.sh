#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_BIN="$SCRIPT_DIR/build/AIQuotaBar.app/Contents/MacOS/AIQuotaBar"
PLIST_PATH="$HOME/Library/LaunchAgents/com.local.ai-quota-bar.plist"

usage() {
  echo "用法: $0 [--install | --uninstall]"
  exit 1
}

if [ $# -ne 1 ]; then
  usage
fi

case "$1" in
  --install)
    if [ ! -x "$APP_BIN" ]; then
      echo "尚未找到編譯後的應用程式，先執行 build.sh..."
      bash "$SCRIPT_DIR/build.sh"
    fi
    mkdir -p "$HOME/Library/LaunchAgents"
    cat > "$PLIST_PATH" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.local.ai-quota-bar</string>
  <key>ProgramArguments</key>
  <array>
    <string>${APP_BIN}</string>
  </array>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <false/>
</dict>
</plist>
PLIST
    launchctl unload "$PLIST_PATH" 2>/dev/null || true
    launchctl load "$PLIST_PATH"
    echo "已安裝並啟動開機自動執行：$PLIST_PATH"
    ;;
  --uninstall)
    launchctl unload "$PLIST_PATH" 2>/dev/null || true
    rm -f "$PLIST_PATH"
    echo "已移除開機自動執行：$PLIST_PATH"
    ;;
  *)
    usage
    ;;
esac
