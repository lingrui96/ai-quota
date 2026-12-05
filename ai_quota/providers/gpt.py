"""GPT / ChatGPT subscription quota fetcher (Codex auth.json & /backend-api/wham/usage)."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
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

GPT_USAGE_URL = "https://chatgpt.com/backend-api/wham/usage"
GPT_USER_AGENT = "codex-cli/0.1.0"
GPT_AUTH_HINT = "憑證已過期或無效，請執行 codex login"


def extract_account_id_from_jwt(jwt_token: Optional[str]) -> Optional[str]:
    """Extract chatgpt_account_id from an OpenAI JWT payload without signature verification."""
    if not jwt_token or not isinstance(jwt_token, str):
        return None
    parts = jwt_token.split(".")
    if len(parts) < 2:
        return None
    payload_b64 = parts[1]
    padding = "=" * (-len(payload_b64) % 4)
    try:
        decoded = base64.urlsafe_b64decode(payload_b64 + padding).decode("utf-8")
        payload = json.loads(decoded)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None
    auth_claim = payload.get("https://api.openai.com/auth")
    if isinstance(auth_claim, dict) and auth_claim.get("chatgpt_account_id"):
        return str(auth_claim["chatgpt_account_id"])
    if payload.get("chatgpt_account_id"):
        return str(payload["chatgpt_account_id"])
    return None


def _parse_codex_auth_blob(raw_text: str) -> Tuple[Optional[str], Optional[str]]:
    text = raw_text.strip()
    if not text:
        return None, None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, None

    if not isinstance(data, dict):
        return None, None

    tokens = data.get("tokens") if isinstance(data.get("tokens"), dict) else {}
    access_token = tokens.get("access_token") or data.get("access_token")
    account_id = tokens.get("account_id") or data.get("account_id")
    if not account_id:
        account_id = extract_account_id_from_jwt(tokens.get("id_token")) or extract_account_id_from_jwt(
            access_token
        )
    return (
        str(access_token).strip() if access_token else None,
        str(account_id).strip() if account_id else None,
    )


def discover_gpt_credentials(
    config: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Locate ChatGPT/Codex OAuth access token and optional account ID.

    Returns (access_token, account_id, auth_source).
    """
    env_token = os.environ.get("CHATGPT_ACCESS_TOKEN", "").strip()
    env_account = os.environ.get("CHATGPT_ACCOUNT_ID", "").strip() or None
    if env_token:
        return env_token, env_account or extract_account_id_from_jwt(env_token), "env:CHATGPT_ACCESS_TOKEN"

    cfg_gpt = (config or {}).get("gpt") or {}
    cfg_token = str(cfg_gpt.get("access_token") or "").strip()
    cfg_account = str(cfg_gpt.get("account_id") or "").strip() or None
    if cfg_token:
        return cfg_token, cfg_account or extract_account_id_from_jwt(cfg_token), "config:gpt.access_token"

    candidate_files = []
    codex_home = os.environ.get("CODEX_HOME", "").strip()
    if codex_home:
        candidate_files.append((Path(codex_home).expanduser() / "auth.json", "$CODEX_HOME/auth.json"))
    candidate_files.append((Path.home() / ".codex" / "auth.json", "~/.codex/auth.json"))

    for win_home in find_wsl_windows_homes():
        candidate_files.append((win_home / ".codex" / "auth.json", f"{win_home}/.codex/auth.json"))

    for auth_file, label in candidate_files:
        if auth_file.is_file():
            try:
                token, account_id = _parse_codex_auth_blob(auth_file.read_text(encoding="utf-8"))
                if token:
                    return token, account_id, f"file:{label}"
            except OSError:
                continue

    if sys.platform == "darwin":
        try:
            proc = subprocess.run(
                ["security", "find-generic-password", "-s", "Codex Auth", "-w"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                token, account_id = _parse_codex_auth_blob(proc.stdout)
                if token:
                    return token, account_id, "keychain:Codex Auth"
        except (OSError, subprocess.SubprocessError):
            pass

    return None, None, None


def _format_gpt_plan(plan_type: Optional[str]) -> Optional[str]:
    if not plan_type:
        return None
    mapping = {
        "free": "Free",
        "plus": "Plus",
        "pro": "Pro",
        "prolite": "Pro Lite",
        "team": "Team",
        "business": "Business",
        "enterprise": "Enterprise",
        "edu": "Edu",
    }
    return mapping.get(plan_type.lower(), plan_type)


def _format_window_label(window_seconds: Optional[int], default_label: str, lang: str = "en") -> str:
    if window_seconds is None:
        return default_label
    if 14400 <= window_seconds <= 21600:
        return t("win_5h", lang)
    if window_seconds > 86400:
        days = round(window_seconds / 86400)
        return t("win_weekly", lang) if days in (6, 7) else t("win_days", lang, n=days)
    hours = max(1, round(window_seconds / 3600))
    return t("win_hours", lang, n=hours)


def _parse_wham_window(
    raw: Any,
    default_label: str,
    now: datetime,
    lang: str = "en",
) -> Optional[QuotaWindow]:
    if not isinstance(raw, dict):
        return None
    used_raw = raw.get("used_percent")
    if used_raw is None:
        return None

    used = clamp_percent(float(used_raw))
    remaining = clamp_percent(100.0 - used)

    limit_seconds_raw = raw.get("limit_window_seconds")
    limit_seconds = int(limit_seconds_raw) if limit_seconds_raw is not None else None

    reset_iso: Optional[str] = None
    reset_at_raw = raw.get("reset_at")
    reset_after_raw = raw.get("reset_after_seconds")
    if isinstance(reset_at_raw, (int, float)):
        reset_iso = datetime.fromtimestamp(float(reset_at_raw), tz=timezone.utc).isoformat()
    elif isinstance(reset_at_raw, str) and reset_at_raw.strip():
        reset_iso = reset_at_raw.strip()
    elif isinstance(reset_after_raw, (int, float)):
        reset_iso = (now + timedelta(seconds=float(reset_after_raw))).astimezone(timezone.utc).isoformat()

    label = _format_window_label(limit_seconds, default_label, lang=lang)
    return QuotaWindow(
        label=label,
        remaining_percent=remaining,
        used_percent=used,
        reset_at=reset_iso,
        window_seconds=limit_seconds,
    )


def parse_gpt_usage(
    data: Dict[str, Any],
    now: Optional[datetime] = None,
    auth_source: Optional[str] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Parse ChatGPT /wham/usage JSON into ProviderQuota."""
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    rate_limit = data.get("rate_limit") if isinstance(data.get("rate_limit"), dict) else data
    primary_raw = rate_limit.get("primary_window")
    secondary_raw = rate_limit.get("secondary_window")

    five_hour: Optional[QuotaWindow] = None
    weekly: Optional[QuotaWindow] = None

    primary = _parse_wham_window(primary_raw, t("win_5h", lang), ref_now, lang=lang)
    secondary = _parse_wham_window(secondary_raw, t("win_weekly", lang), ref_now, lang=lang)

    for idx, win in enumerate((primary, secondary)):
        if win is None:
            continue
        if win.window_seconds is not None:
            if win.window_seconds <= 86400 and five_hour is None:
                five_hour = win
            elif win.window_seconds > 86400 and weekly is None:
                weekly = win
            elif five_hour is None:
                five_hour = win
            elif weekly is None:
                weekly = win
        else:
            if idx == 0 and five_hour is None:
                five_hour = win
            elif weekly is None:
                weekly = win

    extra_windows = []
    cr_limit = data.get("code_review_rate_limit")
    if isinstance(cr_limit, dict) and cr_limit.get("primary_window"):
        cr_win = _parse_wham_window(cr_limit.get("primary_window"), "Code Review", ref_now, lang=lang)
        if cr_win is not None:
            cr_win.label = f"Code Review ({cr_win.label})"
            extra_windows.append(cr_win)

    return ProviderQuota(
        provider="gpt",
        display_name="GPT",
        status="ok",
        fetched_at=utc_now_iso(ref_now),
        plan=_format_gpt_plan(data.get("plan_type")),
        five_hour=five_hour,
        weekly=weekly,
        extra_windows=extra_windows,
        auth_source=auth_source,
    )


def fetch_gpt_quota(
    config: Optional[Dict[str, Any]] = None,
    cache_path: Optional[Path] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Fetch GPT/ChatGPT subscription quota via /backend-api/wham/usage."""
    token, account_id, source = discover_gpt_credentials(config)
    if not token:
        return ProviderQuota(
            provider="gpt",
            display_name="GPT",
            status="unconfigured",
            fetched_at=utc_now_iso(),
            error=t("err_gpt_unconfigured", lang),
        )

    timeout = int((config or {}).get("timeout_seconds") or 10)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "User-Agent": GPT_USER_AGENT,
    }
    if account_id:
        headers["ChatGPT-Account-Id"] = account_id

    try:
        data = http_json_request(GPT_USAGE_URL, method="GET", headers=headers, timeout=timeout, lang=lang)
    except HttpRequestError as exc:
        return handle_fetch_error(
            provider_key="gpt",
            display_name="GPT",
            exc=exc,
            auth_expired_hint=t("err_gpt_auth", lang),
            auth_source=source,
            cache_path=cache_path,
            lang=lang,
        )

    quota = parse_gpt_usage(data, auth_source=source, lang=lang)
    return save_and_return(quota, cache_path=cache_path)
