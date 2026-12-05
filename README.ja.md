# ai-quota — AI サブスクリプション残量モニター

[English](README.md) | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md) | **日本語**

外部ライブラリ依存なしで **Claude**・**GPT (ChatGPT / Codex)**・**Gemini (Antigravity)** の **5時間枠** と **週間枠** の残量およびリセット時刻を一覧表示するツールです。

対応環境：
- **macOS コマンドライン (CLI)**
- **macOS メニューバーアプリ**（`AIQuotaBar.app`, Swift + AppKit ネイティブ）
- **WSL / Linux CLI**（WSL では Windows 側の認証情報も自動スキャン）

対応言語：**English (`en`)**・**繁體中文 (`zh-TW`)**・**简体中文 (`zh-CN`)**・**日本語 (`ja`)**、および **`auto`**（システム設定を自動検出）。

---

## インストール

```bash
git clone https://github.com/lingrui96/ai-quota.git
cd ai-quota
bash install.sh
```

`install.sh` は以下を実行します：
1. `bin/ai-quota` を `~/.local/bin/ai-quota` へシンボリックリンク（macOS / WSL / Linux 共通）。
2. macOS の場合、標準の `swiftc` でネイティブメニューバーアプリ `macos/build/AIQuotaBar.app` をビルド（Xcode や pip パッケージ不要）。

`~/.local/bin` が `PATH` に含まれていない場合は `~/.zshrc`（macOS）または `~/.bashrc`（WSL）に追加してください：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

---

## CLI の使い方（macOS & WSL）

```bash
# 全プロバイダの5時間・週間残量とリセット時刻を表示
ai-quota

# 表示言語を指定 (auto | en | zh-TW | zh-CN | ja)
ai-quota --lang ja
ai-quota --lang en

# モデル別・共有プールの詳細を表示
ai-quota --detail

# 1行サマリー（プロンプトや tmux 向け）
ai-quota --oneline

# 自動更新ウォッチモード（既定: 120秒ごと）
ai-quota --watch 60

# 60秒キャッシュを無視して最新を取得
ai-quota --refresh

# 指定したプロバイダのみ取得
ai-quota --provider claude,gpt

# JSON 出力
ai-quota --json

# デモデータで表示確認（認証不要）
ai-quota --demo --detail

# 環境と認証情報の検出状態を診断
ai-quota --doctor
```

---

## macOS メニューバーアプリ

メニューバーアプリを起動：

```bash
open macos/build/AIQuotaBar.app
```

デモデータでプレビュー：

```bash
./macos/build/AIQuotaBar.app/Contents/MacOS/AIQuotaBar --demo
```

ログイン時の自動起動（LaunchAgent）を設定：

```bash
bash macos/install_launchagent.sh --install
# 解除する場合：
bash macos/install_launchagent.sh --uninstall
```

メニューバーにはコンパクトな残量（例：`C:63% G:85% Gem:80%`、20% 未満で `!` 警告）が表示され、メニューを開くと進捗バー・カウントダウン・ローカルリセット時刻・更新間隔・**言語切り替え (`Auto` / `English` / `繁體中文` / `简体中文` / `日本語`)**・デモモード・サマリーコピーが使えます。

---

## 認証情報の自動検出

各公式 CLI のローカル認証情報を自動的に検出します（キャッシュやログにトークンを保存することはありません）：

1. **Claude**
   - 環境変数 `CLAUDE_OAUTH_TOKEN`
   - `~/.config/ai-quota/config.json` の `claude.access_token`
   - **macOS**：キーチェーン項目 `Claude Code-credentials`（`claude login` で作成）
   - **WSL / Linux**：`~/.claude/.credentials.json`（WSL では `/mnt/c/Users/<user>/.claude/.credentials.json` も自動スキャン）

2. **GPT (ChatGPT / Codex)**
   - 環境変数 `CHATGPT_ACCESS_TOKEN`（任意で `CHATGPT_ACCOUNT_ID`）
   - `~/.config/ai-quota/config.json` の `gpt.access_token`
   - `~/.codex/auth.json`（`codex login` で作成。WSL では `/mnt/c/Users/<user>/.codex/auth.json` もスキャン）
   - **macOS**：キーチェーン項目 `Codex Auth`

3. **Gemini（Antigravity CLI `agy` 経由）**
   - **Antigravity CLI (`agy -p /usage --output-format json`)** を使用して個人プラン（Free / Google AI Pro / Ultra）の5時間・週間残量を取得します：
     ```bash
     curl -fsSL https://antigravity.google/cli/install.sh | bash
     # macOS (Homebrew): brew install --cask antigravity-cli
     agy
     ```
   - `AGY_BIN` / `GEMINI_OAUTH_TOKEN` 環境変数、`~/.config/ai-quota/config.json`、旧 `oauth_creds.json` にも対応しています。

既定言語の設定や手動トークン記入用の雛形（権限 `600`）を作成するには：

```bash
ai-quota --init-config
```
