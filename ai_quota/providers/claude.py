"""Claude subscription quota fetcher (Claude Code OAuth credentials & /api/oauth/usage)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from ..config import find_wsl_windows_homes
from ..i18n import t
from ..models import ProviderQuota, QuotaWindow
from .common import (
    HttpRequestError,
    clamp_percent,
    handle_fetch_error,
    http_json_request,
    save_and_return,
    utc_now_iso,
)

CLAUDE_USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
CLAUDE_USER_AGENT = "claude-code/2.1.0"
CLAUDE_AUTH_HINT = "憑證已過期或無效，請執行 claude login"


def _extract_claude_token_from_blob(raw_text: str) -> Tuple[Optional[str], Optional[str]]:
    text = raw_text.strip()
    if not text:
        return None, None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return text, None

    if isinstance(parsed, dict):
        oauth = parsed.get("claudeAiOauth")
        if isinstance(oauth, dict):
            token = oauth.get("accessToken") or oauth.get("access_token")
            sub = oauth.get("subscriptionType") or oauth.get("rateLimitTier")
            if token:
                return str(token), str(sub) if sub else None
        token = parsed.get("accessToken") or parsed.get("access_token")
        sub = parsed.get("subscriptionType")
        if token:
            return str(token), str(sub) if sub else None
    return None, None


def _format_claude_plan(plan_hint: Optional[str]) -> Optional[str]:
    if not plan_hint:
        return None
    low = plan_hint.lower()
    if "max" in low:
        return "Max"
    if "pro" in low:
        return "Pro"
    if "team" in low:
        return "Team"
    if "enterprise" in low:
        return "Enterprise"
    return plan_hint


def discover_claude_credentials(
    config: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Locate Claude OAuth token in priority order.

    Returns (access_token, auth_source, plan_hint).
    """
    env_token = os.environ.get("CLAUDE_OAUTH_TOKEN", "").strip()
    if env_token:
        return env_token, "env:CLAUDE_OAUTH_TOKEN", None

    cfg_token = str(((config or {}).get("claude") or {}).get("access_token") or "").strip()
    if cfg_token:
        return cfg_token, "config:claude.access_token", None

    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                token, plan = _extract_claude_token_from_blob(proc.stdout)
                if token:
                    return token, "keychain:Claude Code-credentials", _format_claude_plan(plan)
        except (OSError, subprocess.SubprocessError):
            pass

    candidate_dirs = []
    claude_cfg_dir = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    if claude_cfg_dir:
        candidate_dirs.append((Path(claude_cfg_dir).expanduser(), "$CLAUDE_CONFIG_DIR/.credentials.json"))
    candidate_dirs.append((Path.home() / ".claude", "~/.claude/.credentials.json"))

    for win_home in find_wsl_windows_homes():
        candidate_dirs.append((win_home / ".claude", f"{win_home}/.claude/.credentials.json"))

    for base_dir, label in candidate_dirs:
        cred_file = base_dir / ".credentials.json"
        if cred_file.is_file():
            try:
                content = cred_file.read_text(encoding="utf-8")
                token, plan = _extract_claude_token_from_blob(content)
                if token:
                    return token, f"file:{label}", _format_claude_plan(plan)
            except OSError:
                continue

    return None, None, None


def _build_claude_window(label: str, raw: Any, window_seconds: int) -> Optional[QuotaWindow]:
    if not isinstance(raw, dict):
        return None
    util = raw.get("utilization")
    if util is None:
        return None
    used = clamp_percent(float(util))
    remaining = clamp_percent(100.0 - used)
    reset_at = raw.get("resets_at") or raw.get("reset_at")
    return QuotaWindow(
        label=label,
        remaining_percent=remaining,
        used_percent=used,
        reset_at=str(reset_at) if reset_at else None,
        window_seconds=window_seconds,
    )


def parse_claude_usage(
    data: Dict[str, Any],
    auth_source: Optional[str] = None,
    plan_hint: Optional[str] = None,
    fetched_at: Optional[str] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Parse /api/oauth/usage JSON into ProviderQuota."""
    five_hour = _build_claude_window(t("win_5h", lang), data.get("five_hour"), 18000)
    weekly = _build_claude_window(t("win_weekly", lang), data.get("seven_day"), 604800)

    extra_windows = []
    for key, suffix in (("seven_day_sonnet", "Sonnet"), ("seven_day_opus", "Opus")):
        win = _build_claude_window(f"{t('win_weekly', lang)} ({suffix})", data.get(key), 604800)
        if win is not None:
            extra_windows.append(win)

    return ProviderQuota(
        provider="claude",
        display_name="Claude",
        status="ok",
        fetched_at=fetched_at or utc_now_iso(),
        plan=plan_hint,
        five_hour=five_hour,
        weekly=weekly,
        extra_windows=extra_windows,
        auth_source=auth_source,
    )


def fetch_claude_quota(
    config: Optional[Dict[str, Any]] = None,
    cache_path: Optional[Path] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Fetch Claude subscription quota using discovered OAuth credentials."""
    token, source, plan_hint = discover_claude_credentials(config)
    if not token:
        return ProviderQuota(
            provider="claude",
            display_name="Claude",
            status="unconfigured",
            fetched_at=utc_now_iso(),
            error=t("err_claude_unconfigured", lang),
        )

    timeout = int((config or {}).get("timeout_seconds") or 10)
    headers = {
        "Authorization": f"Bearer {token}",
        "anthropic-beta": "oauth-2025-04-20",
        "User-Agent": CLAUDE_USER_AGENT,
        "Accept": "application/json",
    }
    try:
        data = http_json_request(
            CLAUDE_USAGE_URL,
            method="GET",
            headers=headers,
            timeout=timeout,
            lang=lang,
        )
    except HttpRequestError as exc:
        return handle_fetch_error(
            provider_key="claude",
            display_name="Claude",
            exc=exc,
            auth_expired_hint=t("err_claude_auth", lang),
            auth_source=source,
            plan=plan_hint,
            cache_path=cache_path,
            lang=lang,
        )

    quota = parse_claude_usage(data, auth_source=source, plan_hint=plan_hint, lang=lang)
    return save_and_return(quota, cache_path=cache_path)
