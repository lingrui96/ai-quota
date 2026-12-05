# ai-quota — AI Subscription Quota Monitor

**English** | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md)

A zero-dependency tool to monitor **5-hour** and **weekly** remaining quotas and reset times for **Claude**, **GPT (ChatGPT / Codex)**, and **Gemini (Antigravity)** side by side.

Supported environments:
- **macOS CLI** (Python 3.9+ stdlib only)
- **macOS Menu Bar App** (`AIQuotaBar.app`, native Swift + AppKit)
- **WSL / Linux CLI** (Python 3.9+ stdlib only, with automatic Windows-side credential scanning on WSL)

Supported UI languages: **English (`en`)**, **Traditional Chinese (`zh-TW`)**, **Simplified Chinese (`zh-CN`)**, **Japanese (`ja`)**, or **`auto`** (system locale detection).

---

## Installation

```bash
git clone https://github.com/lingrui96/ai-quota.git
cd ai-quota
bash install.sh
```

`install.sh` will:
1. Symlink `bin/ai-quota` to `~/.local/bin/ai-quota` (macOS, WSL, and Linux).
2. On macOS, compile the native menu bar app `macos/build/AIQuotaBar.app` using the system `swiftc` compiler (no Xcode or `pip` packages required).

If `~/.local/bin` is not in your `PATH`, add it to `~/.zshrc` (macOS) or `~/.bashrc` (WSL/Linux):

```bash
export PATH="$HOME/.local/bin:$PATH"
```

---

## CLI Usage (macOS & WSL)

```bash
# Show 5-hour & weekly remaining quotas and reset times
ai-quota

# Switch display language (auto | en | zh-TW | zh-CN | ja)
ai-quota --lang en
ai-quota --lang zh-TW
ai-quota --lang zh-CN
ai-quota --lang ja

# Show per-model / extra quota pools
ai-quota --detail

# Compact single-line summary (great for shell prompts / tmux)
ai-quota --oneline

# Live watch mode (default: refresh every 120s)
ai-quota --watch 60

# Bypass 60s cache and fetch fresh data
ai-quota --refresh

# Query a subset of providers
ai-quota --provider claude,gpt

# JSON output
ai-quota --json

# Preview with demo data (no credentials required)
ai-quota --demo --detail

# Diagnose environment and credential discovery
ai-quota --doctor
```

---

## macOS Menu Bar App

Launch the menu bar widget:

```bash
open macos/build/AIQuotaBar.app
```

Preview with demo data:

```bash
./macos/build/AIQuotaBar.app/Contents/MacOS/AIQuotaBar --demo
```

Optional auto-start on login (LaunchAgent):

```bash
bash macos/install_launchagent.sh --install
# To remove:
bash macos/install_launchagent.sh --uninstall
```

The menu bar displays a compact status string (`C:63% G:85% Gem:80%`, appending `!` when any window drops below 20%). Clicking it opens full progress bars, countdowns, local reset times, refresh interval controls, an interactive **Language** switcher (`Auto`, `English`, `繁體中文`, `简体中文`, `日本語`), Demo mode toggle, and Copy Summary.

---

## Credential Discovery & Configuration

`ai-quota` automatically discovers existing local CLI credentials (never storing tokens in cache or logs):

1. **Claude**
   - `CLAUDE_OAUTH_TOKEN` environment variable
   - `claude.access_token` in `~/.config/ai-quota/config.json`
   - **macOS**: Keychain item `Claude Code-credentials` (created by `claude login`)
   - **WSL / Linux**: `~/.claude/.credentials.json` (plus `/mnt/c/Users/<user>/.claude/.credentials.json` on WSL)

2. **GPT (ChatGPT / Codex)**
   - `CHATGPT_ACCESS_TOKEN` (and optional `CHATGPT_ACCOUNT_ID`) environment variables
   - `gpt.access_token` in `~/.config/ai-quota/config.json`
   - `~/.codex/auth.json` (created by `codex login`; on WSL also scans `/mnt/c/Users/<user>/.codex/auth.json`)
   - **macOS**: Keychain item `Codex Auth`

3. **Gemini (via Antigravity CLI `agy`)**
   - Uses **Antigravity CLI (`agy -p /usage --output-format json`)** for personal Free / Google AI Pro / Ultra 5-hour and weekly quotas:
     ```bash
     curl -fsSL https://antigravity.google/cli/install.sh | bash
     # Or on macOS via Homebrew: brew install --cask antigravity-cli
     agy
     ```
   - Also supports `AGY_BIN` / `GEMINI_OAUTH_TOKEN` environment variables, `~/.config/ai-quota/config.json`, or legacy `~/.gemini/oauth_creds.json` / Keychain fallback.

To create a template config file (`chmod 600`) for setting a default language (`"language": "auto"`) or manual tokens:

```bash
ai-quota --init-config
```
