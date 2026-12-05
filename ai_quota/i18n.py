"""Internationalization (i18n) support for English, Traditional Chinese, Simplified Chinese, and Japanese."""

from __future__ import annotations

import locale
import os
import subprocess
import sys
from typing import Any, Dict, Optional

SUPPORTED_LANGS = ("en", "zh-TW", "zh-CN", "ja")

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "en": {
        "cli_desc": "Monitor 5-hour and weekly remaining usage and reset times for Claude, GPT, and Gemini.",
        "help_json": "Output full report as JSON",
        "help_oneline": "Output compact single-line summary",
        "help_watch": "Live watch mode (default refresh every 120s)",
        "help_refresh": "Bypass cache and fetch fresh data",
        "help_detail": "Show per-model/pool extra windows",
        "help_provider": "Query subset of providers, comma-separated (e.g. claude,gpt,gemini)",
        "help_no_color": "Disable ANSI terminal colors",
        "help_demo": "Use sample demo data",
        "help_doctor": "Diagnose environment and credential discovery",
        "help_init_config": "Create config template (~/.config/ai-quota/config.json)",
        "help_lang": "Display language: auto, en, zh-TW, zh-CN, ja",
        "invalid_provider": "Unsupported provider(s): {items} (allowed: {allowed})",
        "app_title": "AI Subscription Quota  |  {env}  |  Updated: {time}",
        "remaining": "left",
        "reset_prefix": "Resets: {countdown} ({local})",
        "reset_unknown": "Reset time unknown",
        "reset_soon": "Soon",
        "tomorrow": "Tomorrow {hm}",
        "no_data": "-- (No data)",
        "no_weekly_limit": "-- (No weekly limit from plan/API)",
        "note_prefix": "Note: {err}",
        "badge_cached": "[Cached]",
        "badge_unconfigured": "[Not Set]",
        "badge_error": "[Error]",
        "status_unconfigured": "Not Set",
        "status_error": "Error",
        "watch_footer": "[Auto-refresh every {interval}s, press Ctrl+C to exit]",
        "config_created": "Created config file: {path}",
        "doctor_title": "ai-quota Environment & Credentials ({env})",
        "doctor_config_path": "Config path: {path} ({state})",
        "doctor_exists": "exists",
        "doctor_missing": "not created",
        "doctor_detected": "✓ Detected",
        "doctor_not_set": "✗ Not Set",
        "doctor_source": "Source: {source}",
        "doctor_hint": "Hint: {hint}",
        "doctor_plan_hint": "Plan hint: {plan}",
        "win_5h": "5-Hour",
        "win_weekly": "Weekly",
        "win_24h": "24-Hour",
        "win_hours": "{n}h",
        "win_days": "{n}d",
        "cd_days_hours": "{d}d {h}h",
        "cd_days": "{d}d",
        "cd_hours_mins": "{h}h {m}m",
        "cd_hours": "{h}h",
        "cd_mins": "{m}m",
        "wd_0": "Mon",
        "wd_1": "Tue",
        "wd_2": "Wed",
        "wd_3": "Thu",
        "wd_4": "Fri",
        "wd_5": "Sat",
        "wd_6": "Sun",
        "err_claude_unconfigured": "No credentials found; run `claude login` or set CLAUDE_OAUTH_TOKEN",
        "err_claude_auth": "Credentials expired or invalid; please run `claude login`",
        "err_gpt_unconfigured": "No credentials found; run `codex login` or set CHATGPT_ACCESS_TOKEN",
        "err_gpt_auth": "Credentials expired or invalid; please run `codex login`",
        "err_gemini_unconfigured": "Antigravity CLI (agy) or credentials not found; install agy (`curl -fsSL https://antigravity.google/cli/install.sh | bash`) and sign in",
        "err_gemini_auth": "Credentials expired or invalid; please run `agy` to sign in again",
        "err_gemini_empty_buckets": "Server returned no model quota buckets for this account",
        "err_agy_timeout_cached": "agy timed out; showing cached data",
        "err_agy_timeout": "agy -p /usage timed out",
        "err_agy_exec": "Failed to execute agy: {exc}",
        "err_agy_login": "Please run `agy` in terminal to sign in with Google first",
        "err_agy_failed": "agy query failed (exit {code}){detail}",
        "err_agy_parse": "Failed to parse agy /usage output: {snippet}",
        "err_agy_empty": "agy /usage returned empty output",
        "err_429_cached": "Rate limited (HTTP 429); showing cached data",
        "err_429": "Rate limited (HTTP 429); please try again later",
        "err_fetch_failed": "Query failed{detail}",
        "err_http_network": "Network error: {reason}",
        "err_http_json": "Invalid JSON response: {exc}",
        "err_http_conn": "Connection error: {exc}",
        "err_unexpected": "Unexpected error: {exc}",
        "hint_claude": "Run `claude login` or set CLAUDE_OAUTH_TOKEN",
        "hint_gpt": "Run `codex login` or set CHATGPT_ACCESS_TOKEN",
        "hint_gemini": "Install & sign in to Antigravity CLI: curl -fsSL https://antigravity.google/cli/install.sh | bash && agy",
    },
    "zh-TW": {
        "cli_desc": "同時顯示 Claude、GPT 與 Gemini 訂閱計畫的 5 小時與一週剩餘用量與重置時間。",
        "help_json": "以 JSON 格式輸出完整資料",
        "help_oneline": "以單行精簡格式輸出",
        "help_watch": "持續監控模式（預設每 120 秒刷新一次）",
        "help_refresh": "忽略快取，強制向伺服器重新查詢",
        "help_detail": "顯示各模型／配額池細項",
        "help_provider": "僅查詢指定服務，以逗號分隔（例：claude,gpt,gemini）",
        "help_no_color": "停用 ANSI 終端機色彩",
        "help_demo": "使用示範資料測試顯示效果",
        "help_doctor": "檢查本機環境與三個服務的憑證偵測狀態",
        "help_init_config": "建立設定檔範本 (~/.config/ai-quota/config.json)",
        "help_lang": "顯示語言：auto, en, zh-TW, zh-CN, ja",
        "invalid_provider": "不支援的服務名稱: {items} (可選: {allowed})",
        "app_title": "AI 訂閱用量監控  │  {env}  │  更新: {time}",
        "remaining": "剩餘",
        "reset_prefix": "重置: {countdown} ({local})",
        "reset_unknown": "重置時間未知",
        "reset_soon": "即將重置",
        "tomorrow": "明天 {hm}",
        "no_data": "-- (無資料)",
        "no_weekly_limit": "-- (此方案/API未提供週限額)",
        "note_prefix": "註: {err}",
        "badge_cached": "[快取]",
        "badge_unconfigured": "[未設定]",
        "badge_error": "[錯誤]",
        "status_unconfigured": "未設定",
        "status_error": "錯誤",
        "watch_footer": "[自動刷新間隔: {interval} 秒，按 Ctrl+C 結束]",
        "config_created": "已建立設定檔：{path}",
        "doctor_title": "ai-quota 環境與憑證診斷 ({env})",
        "doctor_config_path": "設定檔路徑: {path} ({state})",
        "doctor_exists": "存在",
        "doctor_missing": "尚未建立",
        "doctor_detected": "✓ 已偵測",
        "doctor_not_set": "✗ 未設定",
        "doctor_source": "來源: {source}",
        "doctor_hint": "建議: {hint}",
        "doctor_plan_hint": "方案提示: {plan}",
        "win_5h": "5小時",
        "win_weekly": "一週",
        "win_24h": "24小時",
        "win_hours": "{n}小時",
        "win_days": "{n}天",
        "cd_days_hours": "{d}天{h}小時後",
        "cd_days": "{d}天後",
        "cd_hours_mins": "{h}小時{m}分後",
        "cd_hours": "{h}小時後",
        "cd_mins": "{m}分後",
        "wd_0": "週一",
        "wd_1": "週二",
        "wd_2": "週三",
        "wd_3": "週四",
        "wd_4": "週五",
        "wd_5": "週六",
        "wd_6": "週日",
        "err_claude_unconfigured": "未偵測到憑證，請執行 claude login 或設定 CLAUDE_OAUTH_TOKEN",
        "err_claude_auth": "憑證已過期或無效，請執行 claude login",
        "err_gpt_unconfigured": "未偵測到憑證，請執行 codex login 或設定 CHATGPT_ACCESS_TOKEN",
        "err_gpt_auth": "憑證已過期或無效，請執行 codex login",
        "err_gemini_unconfigured": "未偵測到 Antigravity CLI (agy) 或憑證；舊版 gemini-cli 個人登入已停用，請執行 curl -fsSL https://antigravity.google/cli/install.sh | bash 安裝 agy 並登入",
        "err_gemini_auth": "憑證已過期或無效，請執行 agy 重新登入 Google 帳號",
        "err_gemini_empty_buckets": "伺服器未回傳此帳號的模型配額桶 (buckets 為空)",
        "err_agy_timeout_cached": "agy 查詢逾時，顯示快取資料",
        "err_agy_timeout": "agy -p /usage 執行逾時",
        "err_agy_exec": "無法執行 agy: {exc}",
        "err_agy_login": "請先在終端機執行 agy 登入 Google 帳號",
        "err_agy_failed": "agy 查詢失敗 (exit {code}){detail}",
        "err_agy_parse": "無法解析 agy /usage 回傳內容：{snippet}",
        "err_agy_empty": "agy /usage 未回傳任何內容",
        "err_429_cached": "查詢過於頻繁 (HTTP 429)，顯示快取資料",
        "err_429": "查詢過於頻繁 (HTTP 429)，請稍後再試",
        "err_fetch_failed": "查詢失敗{detail}",
        "err_http_network": "網路連線錯誤: {reason}",
        "err_http_json": "回傳資料非有效 JSON: {exc}",
        "err_http_conn": "連線異常: {exc}",
        "err_unexpected": "未預期錯誤: {exc}",
        "hint_claude": "執行 claude login 或設定 CLAUDE_OAUTH_TOKEN",
        "hint_gpt": "執行 codex login 或設定 CHATGPT_ACCESS_TOKEN",
        "hint_gemini": "安裝並登入 Antigravity CLI: curl -fsSL https://antigravity.google/cli/install.sh | bash && agy",
    },
    "zh-CN": {
        "cli_desc": "同时显示 Claude、GPT 与 Gemini 订阅计划的 5 小时与一周剩余用量及重置时间。",
        "help_json": "以 JSON 格式输出完整数据",
        "help_oneline": "以单行精简格式输出",
        "help_watch": "持续监控模式（默认每 120 秒刷新一次）",
        "help_refresh": "忽略缓存，强制向服务器重新查询",
        "help_detail": "显示各模型/配额池明细",
        "help_provider": "仅查询指定服务，以逗号分隔（例：claude,gpt,gemini）",
        "help_no_color": "禁用 ANSI 终端色彩",
        "help_demo": "使用示例数据测试显示效果",
        "help_doctor": "检查本机环境与三个服务的凭证检测状态",
        "help_init_config": "创建配置文件模板 (~/.config/ai-quota/config.json)",
        "help_lang": "显示语言：auto, en, zh-TW, zh-CN, ja",
        "invalid_provider": "不支持的服务名称: {items} (可选: {allowed})",
        "app_title": "AI 订阅用量监控  │  {env}  │  更新: {time}",
        "remaining": "剩余",
        "reset_prefix": "重置: {countdown} ({local})",
        "reset_unknown": "重置时间未知",
        "reset_soon": "即将重置",
        "tomorrow": "明天 {hm}",
        "no_data": "-- (无数据)",
        "no_weekly_limit": "-- (此方案/API未提供周限额)",
        "note_prefix": "注: {err}",
        "badge_cached": "[缓存]",
        "badge_unconfigured": "[未配置]",
        "badge_error": "[错误]",
        "status_unconfigured": "未配置",
        "status_error": "错误",
        "watch_footer": "[自动刷新间隔: {interval} 秒，按 Ctrl+C 退出]",
        "config_created": "已创建配置文件：{path}",
        "doctor_title": "ai-quota 环境与凭证诊断 ({env})",
        "doctor_config_path": "配置文件路径: {path} ({state})",
        "doctor_exists": "存在",
        "doctor_missing": "尚未创建",
        "doctor_detected": "✓ 已检测",
        "doctor_not_set": "✗ 未配置",
        "doctor_source": "来源: {source}",
        "doctor_hint": "建议: {hint}",
        "doctor_plan_hint": "方案提示: {plan}",
        "win_5h": "5小时",
        "win_weekly": "一周",
        "win_24h": "24小时",
        "win_hours": "{n}小时",
        "win_days": "{n}天",
        "cd_days_hours": "{d}天{h}小时后",
        "cd_days": "{d}天后",
        "cd_hours_mins": "{h}小时{m}分后",
        "cd_hours": "{h}小时后",
        "cd_mins": "{m}分后",
        "wd_0": "周一",
        "wd_1": "周二",
        "wd_2": "周三",
        "wd_3": "周四",
        "wd_4": "周五",
        "wd_5": "周六",
        "wd_6": "周日",
        "err_claude_unconfigured": "未检测到凭证，请运行 claude login 或设置 CLAUDE_OAUTH_TOKEN",
        "err_claude_auth": "凭证已过期或无效，请运行 claude login",
        "err_gpt_unconfigured": "未检测到凭证，请运行 codex login 或设置 CHATGPT_ACCESS_TOKEN",
        "err_gpt_auth": "凭证已过期或无效，请运行 codex login",
        "err_gemini_unconfigured": "未检测到 Antigravity CLI (agy) 或凭证；旧版 gemini-cli 个人登录已停用，请运行 curl -fsSL https://antigravity.google/cli/install.sh | bash 安装 agy 并登录",
        "err_gemini_auth": "凭证已过期或无效，请运行 agy 重新登录 Google 账号",
        "err_gemini_empty_buckets": "服务器未返回此账号的模型配额桶 (buckets 为空)",
        "err_agy_timeout_cached": "agy 查询超时，显示缓存数据",
        "err_agy_timeout": "agy -p /usage 执行超时",
        "err_agy_exec": "无法运行 agy: {exc}",
        "err_agy_login": "请先在终端运行 agy 登录 Google 账号",
        "err_agy_failed": "agy 查询失败 (exit {code}){detail}",
        "err_agy_parse": "无法解析 agy /usage 返回内容：{snippet}",
        "err_agy_empty": "agy /usage 未返回任何内容",
        "err_429_cached": "请求过于频繁 (HTTP 429)，显示缓存数据",
        "err_429": "请求过于频繁 (HTTP 429)，请稍后再试",
        "err_fetch_failed": "查询失败{detail}",
        "err_http_network": "网络连接错误: {reason}",
        "err_http_json": "返回数据非有效 JSON: {exc}",
        "err_http_conn": "连接异常: {exc}",
        "err_unexpected": "未预期错误: {exc}",
        "hint_claude": "运行 claude login 或设置 CLAUDE_OAUTH_TOKEN",
        "hint_gpt": "运行 codex login 或设置 CHATGPT_ACCESS_TOKEN",
        "hint_gemini": "安装并登录 Antigravity CLI: curl -fsSL https://antigravity.google/cli/install.sh | bash && agy",
    },
    "ja": {
        "cli_desc": "Claude・GPT・Gemini の5時間枠と週間サブスクリプション残量・リセット時刻を一覧表示します。",
        "help_json": "JSON形式で詳細を出力",
        "help_oneline": "1行のサマリー形式で出力",
        "help_watch": "ライブ監視モード（既定: 120秒ごとに更新）",
        "help_refresh": "キャッシュを無視して再取得",
        "help_detail": "モデル/プール別の詳細枠を表示",
        "help_provider": "取得するプロバイダをカンマ区切りで指定（例: claude,gpt,gemini）",
        "help_no_color": "ANSIカラー出力を無効化",
        "help_demo": "デモデータで表示を確認",
        "help_doctor": "環境と各サービスの認証情報検出を診断",
        "help_init_config": "設定ファイル雛形を作成 (~/.config/ai-quota/config.json)",
        "help_lang": "表示言語: auto, en, zh-TW, zh-CN, ja",
        "invalid_provider": "未対応のプロバイダ: {items} (指定可能: {allowed})",
        "app_title": "AI サブスク残量モニター  │  {env}  │  更新: {time}",
        "remaining": "残り",
        "reset_prefix": "リセット: {countdown} ({local})",
        "reset_unknown": "リセット時刻不明",
        "reset_soon": "まもなく",
        "tomorrow": "明日 {hm}",
        "no_data": "-- (データなし)",
        "no_weekly_limit": "-- (週間枠なし/未提供)",
        "note_prefix": "注記: {err}",
        "badge_cached": "[キャッシュ]",
        "badge_unconfigured": "[未設定]",
        "badge_error": "[エラー]",
        "status_unconfigured": "未設定",
        "status_error": "エラー",
        "watch_footer": "[自動更新間隔: {interval}秒、Ctrl+C で終了]",
        "config_created": "設定ファイルを作成しました: {path}",
        "doctor_title": "ai-quota 環境・認証診断 ({env})",
        "doctor_config_path": "設定ファイル: {path} ({state})",
        "doctor_exists": "あり",
        "doctor_missing": "未作成",
        "doctor_detected": "✓ 検出済み",
        "doctor_not_set": "✗ 未設定",
        "doctor_source": "取得元: {source}",
        "doctor_hint": "ヒント: {hint}",
        "doctor_plan_hint": "プラン: {plan}",
        "win_5h": "5時間",
        "win_weekly": "週間",
        "win_24h": "24時間",
        "win_hours": "{n}時間",
        "win_days": "{n}日間",
        "cd_days_hours": "{d}日{h}時間後",
        "cd_days": "{d}日後",
        "cd_hours_mins": "{h}時間{m}分後",
        "cd_hours": "{h}時間後",
        "cd_mins": "{m}分後",
        "wd_0": "月",
        "wd_1": "火",
        "wd_2": "水",
        "wd_3": "木",
        "wd_4": "金",
        "wd_5": "土",
        "wd_6": "日",
        "err_claude_unconfigured": "認証情報が見つかりません。`claude login` を実行するか CLAUDE_OAUTH_TOKEN を設定してください",
        "err_claude_auth": "認証期限切れまたは無効です。`claude login` を実行してください",
        "err_gpt_unconfigured": "認証情報が見つかりません。`codex login` を実行するか CHATGPT_ACCESS_TOKEN を設定してください",
        "err_gpt_auth": "認証期限切れまたは無効です。`codex login` を実行してください",
        "err_gemini_unconfigured": "Antigravity CLI (agy) または認証情報が見つかりません。`curl -fsSL https://antigravity.google/cli/install.sh | bash` で agy を導入してログインしてください",
        "err_gemini_auth": "認証期限切れまたは無効です。`agy` を実行して再ログインしてください",
        "err_gemini_empty_buckets": "サーバーからモデル別クォータが返されませんでした (buckets が空)",
        "err_agy_timeout_cached": "agy がタイムアウトしたためキャッシュを表示中",
        "err_agy_timeout": "agy -p /usage がタイムアウトしました",
        "err_agy_exec": "agy を実行できません: {exc}",
        "err_agy_login": "先にターミナルで `agy` を実行し Google アカウントでログインしてください",
        "err_agy_failed": "agy の取得に失敗しました (exit {code}){detail}",
        "err_agy_parse": "agy /usage の出力を解析できません: {snippet}",
        "err_agy_empty": "agy /usage から出力がありませんでした",
        "err_429_cached": "レート制限 (HTTP 429) のためキャッシュを表示中",
        "err_429": "レート制限 (HTTP 429)。しばらくしてから再試行してください",
        "err_fetch_failed": "取得失敗{detail}",
        "err_http_network": "ネットワークエラー: {reason}",
        "err_http_json": "無効な JSON 応答: {exc}",
        "err_http_conn": "接続エラー: {exc}",
        "err_unexpected": "予期しないエラー: {exc}",
        "hint_claude": "`claude login` を実行または CLAUDE_OAUTH_TOKEN を設定",
        "hint_gpt": "`codex login` を実行または CHATGPT_ACCESS_TOKEN を設定",
        "hint_gemini": "Antigravity CLI を導入・ログイン: curl -fsSL https://antigravity.google/cli/install.sh | bash && agy",
    },
}


def normalize_lang(raw: Optional[str]) -> Optional[str]:
    """Normalize a locale/language tag into one of SUPPORTED_LANGS, or None for auto/unknown."""
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip().split(".")[0].split("@")[0].replace("_", "-").lower()
    if not cleaned or cleaned in ("auto", "c", "posix", "utf-8", "utf8"):
        return None
    if cleaned.startswith("en"):
        return "en"
    if cleaned.startswith("ja"):
        return "ja"
    if cleaned.startswith("zh"):
        if any(tag in cleaned for tag in ("hant", "tw", "hk", "mo")):
            return "zh-TW"
        return "zh-CN"
    return None


def detect_system_lang() -> str:
    """Detect user's preferred language from environment or macOS defaults."""
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = normalize_lang(os.environ.get(env_key))
        if val:
            return val

    try:
        loc_lang, _ = locale.getlocale()
        val = normalize_lang(loc_lang)
        if val:
            return val
    except Exception:
        pass

    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["defaults", "read", "-g", "AppleLanguages"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    token = line.strip().strip('",()')
                    val = normalize_lang(token)
                    if val:
                        return val
        except (OSError, subprocess.SubprocessError):
            pass

    return "en"


def resolve_lang(
    cli_lang: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
) -> str:
    """Resolve effective language: CLI flag -> AI_QUOTA_LANG env -> config -> system locale."""
    for candidate in (
        cli_lang,
        os.environ.get("AI_QUOTA_LANG"),
        (config or {}).get("language"),
    ):
        if isinstance(candidate, str) and candidate.strip().lower() == "auto":
            return detect_system_lang()
        norm = normalize_lang(candidate)
        if norm:
            return norm
    return detect_system_lang()


def t(key: str, lang: str = "en", **kwargs: Any) -> str:
    """Translate key for the given language with safe fallback to English."""
    norm = normalize_lang(lang) or "en"
    table = TRANSLATIONS.get(norm, TRANSLATIONS["en"])
    template = table.get(key) or TRANSLATIONS["en"].get(key) or key
    if kwargs:
        try:
            return template.format(**kwargs)
        except Exception:
            return template
    return template


def localize_window_label(
    label: str,
    lang: str = "en",
    window_seconds: Optional[int] = None,
) -> str:
    """Map stored or raw window labels into the active UI language."""
    norm = normalize_lang(lang) or "en"
    low = label.strip().lower()

    if low in ("5小時", "5小时", "5時間", "5h", "5-hour", "5 hour", "five hour"):
        return t("win_5h", norm)
    if low in ("一週", "一周", "週間", "weekly", "7d", "7-day", "7 day"):
        return t("win_weekly", norm)
    if low in ("24小時", "24小时", "24時間", "24h", "24-hour"):
        return t("win_24h", norm)

    # Handle dynamic "X小時" / "X天"
    for suffix in ("小時", "小时", "時間", "h"):
        if low.endswith(suffix) and low[: -len(suffix)].strip().isdigit():
            return t("win_hours", norm, n=int(low[: -len(suffix)].strip()))
    for suffix in ("天", "日間", "d"):
        if low.endswith(suffix) and low[: -len(suffix)].strip().isdigit():
            return t("win_days", norm, n=int(low[: -len(suffix)].strip()))

    # Handle composite labels like "一週 (Sonnet)" or "Claude and GPT models (5小時)"
    if "(" in label and label.endswith(")"):
        prefix, paren = label.rsplit("(", 1)
        inner = paren[:-1].strip()
        prefix_clean = prefix.strip()
        loc_prefix = localize_window_label(prefix_clean, norm) if prefix_clean.lower() in (
            "一週", "一周", "週間", "weekly", "5小時", "5小时", "5時間", "5h", "5-hour", "24小時", "24h"
        ) else prefix_clean
        loc_inner = localize_window_label(inner, norm)
        return f"{loc_prefix} ({loc_inner})"

    if window_seconds == 18000 and not label:
        return t("win_5h", norm)
    if window_seconds == 604800 and not label:
        return t("win_weekly", norm)
    return label
