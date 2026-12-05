# ai-quota — AI 订阅用量监控

[English](README.md) | [繁體中文](README.zh-TW.md) | **简体中文** | [日本語](README.ja.md)

一个零第三方依赖的小型工具，同时显示 **Claude**、**GPT (ChatGPT / Codex)** 与 **Gemini (Antigravity)** 订阅计划的 **5 小时剩余用量**、**一周剩余用量** 以及 **重置时间**。

支持环境：
- **macOS 命令行 (CLI)**
- **macOS 菜单栏应用 (Menu Bar App)**
- **WSL / Linux 命令行 (CLI)**（WSL 会自动扫描 Windows 侧凭证）

支持多语言界面：**English (`en`)**、**繁體中文 (`zh-TW`)**、**简体中文 (`zh-CN`)**、**日本語 (`ja`)**，默认为 **`auto`**（自动跟随系统语言）。

---

## 安装方式

```bash
git clone https://github.com/lingrui96/ai-quota.git
cd ai-quota
bash install.sh
```

`install.sh` 会完成：
1. 将 `bin/ai-quota` 软链接到 `~/.local/bin/ai-quota`（macOS、WSL 与 Linux 通用）。
2. 在 macOS 上自动调用系统内置 `swiftc` 编译原生菜单栏应用 `macos/build/AIQuotaBar.app`（无需 Xcode 或任何 pip 包）。

如果 `~/.local/bin` 尚未加入 `PATH`，请在 `~/.zshrc`（macOS）或 `~/.bashrc`（WSL）中加入：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

---

## 命令行使用方式（macOS & WSL）

```bash
# 查看所有订阅的 5 小时与一周剩余用量及重置时间
ai-quota

# 指定显示语言 (auto | en | zh-TW | zh-CN | ja)
ai-quota --lang zh-CN
ai-quota --lang en

# 显示各模型与配额池明细
ai-quota --detail

# 单行精简输出（适合放在 shell prompt 或 tmux）
ai-quota --oneline

# 持续监控（默认每 120 秒自动刷新）
ai-quota --watch 60

# 忽略 60 秒缓存，强制重新查询
ai-quota --refresh

# 仅查询指定服务
ai-quota --provider claude,gpt

# 输出 JSON 格式
ai-quota --json

# 使用示例数据预览效果（无需登录即可测试）
ai-quota --demo --detail

# 检查本机凭证检测状态
ai-quota --doctor
```

---

## macOS 菜单栏使用方式

启动菜单栏图标：

```bash
open macos/build/AIQuotaBar.app
```

使用示例数据预览：

```bash
./macos/build/AIQuotaBar.app/Contents/MacOS/AIQuotaBar --demo
```

配置开机自启动：

```bash
bash macos/install_launchagent.sh --install
# 取消开机自启动：
bash macos/install_launchagent.sh --uninstall
```

菜单栏会显示简洁摘要（如 `C:63% G:85% Gem:80%`，低于 20% 会加 `!` 提示），展开菜单可查看完整进度条、倒计时、本地重置时间、刷新间隔、**语言切换 (`Auto` / `English` / `繁體中文` / `简体中文` / `日本語`)**、示例模式与复制摘要。

---

## 凭证自动检测与配置

工具会自动读取官方 CLI 在本机保存的凭证（**不会在缓存或日志中保存任何 Token**）：

1. **Claude**
   - 环境变量 `CLAUDE_OAUTH_TOKEN`
   - `~/.config/ai-quota/config.json` 中的 `claude.access_token`
   - **macOS**：钥匙串中的 `Claude Code-credentials`（由 `claude login` 创建）
   - **WSL / Linux**：`~/.claude/.credentials.json`（WSL 会自动扫描 `/mnt/c/Users/<用户名>/.claude/.credentials.json`）

2. **GPT (ChatGPT / Codex)**
   - 环境变量 `CHATGPT_ACCESS_TOKEN`（及可选 `CHATGPT_ACCOUNT_ID`）
   - `~/.config/ai-quota/config.json` 中的 `gpt.access_token`
   - `~/.codex/auth.json`（由 `codex login` 创建；WSL 也会扫描 `/mnt/c/Users/<用户名>/.codex/auth.json`）
   - **macOS**：钥匙串中的 `Codex Auth`

3. **Gemini（通过 Antigravity CLI `agy`）**
   - Google 已停用旧版 `@google/gemini-cli` 个人登录，改由 **Antigravity CLI (`agy`)** 查询个人订阅（Free / Google AI Pro / Ultra）的 5 小时与一周配额：
     ```bash
     curl -fsSL https://antigravity.google/cli/install.sh | bash
     # 或在 macOS 使用 Homebrew：brew install --cask antigravity-cli
     agy
     ```
   - 也支持 `AGY_BIN` / `GEMINI_OAUTH_TOKEN` 环境变量、`~/.config/ai-quota/config.json` 与旧版 `oauth_creds.json` 兜底。

如需手动设置默认语言或 Token，可创建配置文件模板（权限 `600`）：

```bash
ai-quota --init-config
```
