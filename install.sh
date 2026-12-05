#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_BIN="$HOME/.local/bin"
TARGET_LINK="$LOCAL_BIN/ai-quota"

chmod +x "$REPO_ROOT/bin/ai-quota"
mkdir -p "$LOCAL_BIN"
ln -sf "$REPO_ROOT/bin/ai-quota" "$TARGET_LINK"
echo "已建立 CLI 連結：$TARGET_LINK -> $REPO_ROOT/bin/ai-quota"

case ":${PATH}:" in
  *":$LOCAL_BIN:"*)
    ;;
  *)
    echo ""
    echo "提示：$LOCAL_BIN 目前不在您的 PATH 中。"
    echo "請將以下這行加入 ~/.zshrc 或 ~/.bashrc："
    echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
    ;;
esac

if [ "$(uname -s)" = "Darwin" ]; then
  echo ""
  echo "偵測到 macOS，正在編譯任務欄應用程式 AIQuotaBar.app..."
  chmod +x "$REPO_ROOT/macos/build.sh" "$REPO_ROOT/macos/install_launchagent.sh"
  bash "$REPO_ROOT/macos/build.sh"
  echo ""
  echo "啟動任務欄圖示："
  echo "  open \"$REPO_ROOT/macos/build/AIQuotaBar.app\""
  echo "（可用 --demo 預覽效果：$REPO_ROOT/macos/build/AIQuotaBar.app/Contents/MacOS/AIQuotaBar --demo）"
fi
