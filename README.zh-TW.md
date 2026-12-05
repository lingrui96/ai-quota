# ai-quota — AI 訂閱用量監控

[English](README.md) | **繁體中文** | [简体中文](README.zh-CN.md) | [日本語](README.ja.md)

一個零第三方套件依賴的小型工具，同時顯示 **Claude**、**GPT (ChatGPT / Codex)** 與 **Gemini (Antigravity)** 訂閱方案的 **5 小時用量剩餘**、**一週用量剩餘** 以及 **重置時間**。

支援環境：
- **macOS 命令列 (CLI)**
- **macOS 任務欄 / 選單列 (Menu Bar App)**
- **WSL / Linux 命令列 (CLI)**（WSL 會自動掃描 Windows 側憑證）

支援多語言顯示：**English (`en`)**、**繁體中文 (`zh-TW`)**、**简体中文 (`zh-CN`)**、**日本語 (`ja`)**，預設為 **`auto`**（自動跟隨系統語言）。

---

## 安裝方式

```bash
git clone https://github.com/lingrui96/ai-quota.git
cd ai-quota
bash install.sh
```

`install.sh` 會執行：
1. 將 `bin/ai-quota` 連結到 `~/.local/bin/ai-quota`（macOS、WSL 與 Linux 皆適用）。
2. 若在 macOS 上，自動以系統內建 `swiftc` 編譯原生任務欄應用程式 `macos/build/AIQuotaBar.app`（無需安裝 Xcode 或任何 pip / Homebrew 套件）。

若 `~/.local/bin` 尚未在 `PATH` 中，請在 `~/.zshrc`（macOS）或 `~/.bashrc`（WSL）加入：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

---

## 命令列使用方式（macOS & WSL）

```bash
# 查看所有訂閱的 5 小時與一週剩餘用量及重置時間
ai-quota

# 指定顯示語言 (auto | en | zh-TW | zh-CN | ja)
ai-quota --lang zh-TW
ai-quota --lang en

# 顯示各模型與配額池細項
ai-quota --detail

# 單行精簡顯示（適合放在 shell prompt 或 tmux）
ai-quota --oneline

# 持續監控（預設每 120 秒自動刷新）
ai-quota --watch 60

# 強制略過 60 秒快取，立即重新查詢
ai-quota --refresh

# 僅查詢特定服務
ai-quota --provider claude,gpt

# 輸出 JSON 格式
ai-quota --json

# 使用示範資料預覽顯示效果（不需登入即可測試）
ai-quota --demo --detail

# 檢查憑證偵測狀態
ai-quota --doctor
```

---

## macOS 任務欄 (Menu Bar) 使用方式

啟動任務欄圖示：

```bash
open macos/build/AIQuotaBar.app
```

使用示範資料預覽：

```bash
./macos/build/AIQuotaBar.app/Contents/MacOS/AIQuotaBar --demo
```

設定開機自動啟動任務欄圖示：

```bash
bash macos/install_launchagent.sh --install
# 若要取消開機啟動：
bash macos/install_launchagent.sh --uninstall
```

任務欄列會顯示簡潔摘要（例如 `C:63% G:85% Gem:80%`，任一視窗低於 20% 會加上 `!` 提醒），展開選單可查看完整進度條、重置倒數、本地重置時間、刷新間隔、**語言切換 (`Auto` / `English` / `繁體中文` / `简体中文` / `日本語`)**、Demo 模式與複製摘要。

---

## 憑證自動偵測與設定方式

工具會優先自動讀取各官方 CLI 登入後在本機儲存的憑證（**不會在快取或日誌儲存任何 Token**）：

1. **Claude**
   - 環境變數 `CLAUDE_OAUTH_TOKEN`
   - `~/.config/ai-quota/config.json` 的 `claude.access_token`
   - **macOS**：系統 Keychain 中的 `Claude Code-credentials`（由 `claude login` 建立）
   - **WSL / Linux**：`~/.claude/.credentials.json`（WSL 會自動掃描 `/mnt/c/Users/<使用者>/.claude/.credentials.json`）

2. **GPT (ChatGPT / Codex)**
   - 環境變數 `CHATGPT_ACCESS_TOKEN`（與選填 `CHATGPT_ACCOUNT_ID`）
   - `~/.config/ai-quota/config.json` 的 `gpt.access_token`
   - `~/.codex/auth.json`（由 `codex login` 建立；WSL 也會掃描 `/mnt/c/Users/<使用者>/.codex/auth.json`）
   - **macOS**：Keychain 中的 `Codex Auth`

3. **Gemini（透過 Antigravity CLI `agy`）**
   - Google 已停用舊版 `@google/gemini-cli` 個人登入，改由 **Antigravity CLI (`agy`)** 查詢個人訂閱（Free / Google AI Pro / Ultra）的 5 小時與一週額度：
     ```bash
     curl -fsSL https://antigravity.google/cli/install.sh | bash
     # 或在 macOS 使用 Homebrew：brew install --cask antigravity-cli
     agy
     ```
   - 亦支援 `AGY_BIN` / `GEMINI_OAUTH_TOKEN` 環境變數、`~/.config/ai-quota/config.json` 設定與舊版 `oauth_creds.json` 備援。

若要手動設定預設語言或 Token，可建立設定檔範本（權限 `600`）：

```bash
ai-quota --init-config
```
