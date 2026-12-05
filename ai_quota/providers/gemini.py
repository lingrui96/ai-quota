"""Gemini subscription quota fetcher (Gemini CLI oauth_creds.json & Cloud Code internal quota API)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..config import find_wsl_windows_homes, get_cached_provider
from ..i18n import t
from ..models import ProviderQuota, QuotaWindow
from .common import (
    HttpRequestError,
    clamp_percent,
    handle_fetch_error,
    http_json_request,
    parse_iso_datetime,
    save_and_return,
    utc_now_iso,
)

GEMINI_LOAD_URL = "https://cloudcode-pa.googleapis.com/v1internal:loadCodeAssist"
GEMINI_QUOTA_URL = "https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GEMINI_AUTH_HINT = "憑證已過期或無效，請執行 agy 重新登入 Google 帳號"
AGY_UNCONFIGURED_MSG = (
    "未偵測到 Antigravity CLI (agy) 或憑證；舊版 gemini-cli 個人登入已停用，"
    "請執行 curl -fsSL https://antigravity.google/cli/install.sh | bash 安裝 agy 並登入"
)


def discover_agy_binary(config: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Locate the Antigravity CLI (`agy`) executable."""
    candidates: List[str] = []
    env_bin = os.environ.get("AGY_BIN", "").strip()
    if env_bin:
        candidates.append(env_bin)

    cfg_bin = str(((config or {}).get("gemini") or {}).get("agy_bin") or "").strip()
    if cfg_bin:
        candidates.append(cfg_bin)

    which_bin = shutil.which("agy")
    if which_bin:
        candidates.append(which_bin)

    home = Path.home()
    candidates.extend(
        [
            str(home / ".local" / "bin" / "agy"),
            "/opt/homebrew/bin/agy",
            "/usr/local/bin/agy",
            str(home / ".antigravity" / "bin" / "agy"),
        ]
    )

    for raw in candidates:
        path = Path(raw).expanduser()
        if path.is_file() and os.access(str(path), os.X_OK):
            return str(path)
    return None


def _parse_gemini_cred_blob(
    raw_text: str,
) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str], Optional[str], Optional[int]]:
    """Parse flat oauth_creds.json or nested Keychain token JSON."""
    text = raw_text.strip()
    if not text:
        return None, None, None, None, None, None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, None, None, None, None, None

    if not isinstance(data, dict):
        return None, None, None, None, None, None

    token_obj = data.get("token") if isinstance(data.get("token"), dict) else data

    token = str(token_obj.get("access_token") or token_obj.get("accessToken") or "").strip() or None
    refresh = str(token_obj.get("refresh_token") or token_obj.get("refreshToken") or "").strip() or None
    cid = str(token_obj.get("client_id") or data.get("client_id") or "").strip() or None
    csec = str(token_obj.get("client_secret") or data.get("client_secret") or "").strip() or None
    proj = str(token_obj.get("project_id") or data.get("project_id") or "").strip() or None
    expiry_raw = token_obj.get("expiry_date") if token_obj.get("expiry_date") is not None else token_obj.get("expiresAt")
    expiry_ms = int(expiry_raw) if isinstance(expiry_raw, (int, float)) else None
    return token, refresh, cid, csec, proj, expiry_ms


def _read_gemini_oauth_file(path: Path) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str], Optional[str], Optional[int]]:
    try:
        return _parse_gemini_cred_blob(path.read_text(encoding="utf-8"))
    except OSError:
        return None, None, None, None, None, None


def discover_gemini_credentials(
    config: Optional[Dict[str, Any]] = None,
) -> Tuple[
    Optional[str],
    Optional[str],
    Optional[str],
    Optional[str],
    Optional[str],
    Optional[int],
    Optional[str],
]:
    """Locate Gemini OAuth token and optional refresh metadata.

    Returns (access_token, refresh_token, client_id, client_secret, project_id, expiry_ms, source_label).
    """
    env_token = os.environ.get("GEMINI_OAUTH_TOKEN", "").strip()
    env_project = os.environ.get("GEMINI_PROJECT_ID", "").strip() or None
    if env_token:
        return env_token, None, None, None, env_project, None, "env:GEMINI_OAUTH_TOKEN"

    cfg = (config or {}).get("gemini") or {}
    cfg_token = str(cfg.get("access_token") or "").strip()
    cfg_refresh = str(cfg.get("refresh_token") or "").strip() or None
    cfg_cid = str(cfg.get("client_id") or "").strip() or None
    cfg_csec = str(cfg.get("client_secret") or "").strip() or None
    cfg_proj = str(cfg.get("project_id") or "").strip() or None
    if cfg_token or (cfg_refresh and cfg_cid and cfg_csec):
        return (
            cfg_token or None,
            cfg_refresh,
            cfg_cid,
            cfg_csec,
            cfg_proj or env_project,
            None,
            "config:gemini",
        )

    candidates = [(Path.home() / ".gemini" / "oauth_creds.json", "~/.gemini/oauth_creds.json")]
    for win_home in find_wsl_windows_homes():
        candidates.append((win_home / ".gemini" / "oauth_creds.json", f"{win_home}/.gemini/oauth_creds.json"))

    for cred_path, label in candidates:
        if not cred_path.is_file():
            continue
        token, refresh, cid, csec, proj, expiry_ms = _read_gemini_oauth_file(cred_path)
        proj = proj or cfg_proj or env_project
        if token or (refresh and cid and csec):
            return token, refresh, cid, csec, proj, expiry_ms, f"file:{label}"

    if sys.platform == "darwin":
        keychain_queries = [
            (["security", "find-generic-password", "-s", "gemini-cli-oauth", "-a", "main-account", "-w"], "keychain:gemini-cli-oauth"),
            (["security", "find-generic-password", "-s", "gemini-cli-oauth", "-w"], "keychain:gemini-cli-oauth"),
            (["security", "find-generic-password", "-s", "gemini-cli", "-w"], "keychain:gemini-cli"),
        ]
        for cmd, src_label in keychain_queries:
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
                if proc.returncode == 0 and proc.stdout.strip():
                    token, refresh, cid, csec, proj, expiry_ms = _parse_gemini_cred_blob(proc.stdout)
                    proj = proj or cfg_proj or env_project
                    if token or (refresh and cid and csec):
                        return token, refresh, cid, csec, proj, expiry_ms, src_label
            except (OSError, subprocess.SubprocessError):
                continue

    return None, None, None, None, None, None, None


def _refresh_google_access_token(
    refresh_token: str,
    client_id: str,
    client_secret: str,
    timeout: int = 10,
) -> Optional[str]:
    form = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")
    try:
        resp = http_json_request(
            GOOGLE_TOKEN_URL,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            form_body=form,
            timeout=timeout,
        )
        token = resp.get("access_token")
        return str(token).strip() if token else None
    except HttpRequestError:
        return None


def _extract_project_and_plan(load_resp: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    project_raw = load_resp.get("cloudaicompanionProject")
    project_id: Optional[str] = None
    if isinstance(project_raw, str) and project_raw.strip():
        project_id = project_raw.strip()
    elif isinstance(project_raw, dict) and project_raw.get("id"):
        project_id = str(project_raw["id"]).strip()

    plan: Optional[str] = None
    for tier_key in ("paidTier", "currentTier"):
        tier = load_resp.get(tier_key)
        if isinstance(tier, dict) and tier.get("name"):
            plan = str(tier["name"]).strip()
            break
    return project_id, plan


def parse_gemini_usage(
    data: Dict[str, Any],
    now: Optional[datetime] = None,
    plan: Optional[str] = None,
    auth_source: Optional[str] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Parse Cloud Code retrieveUserQuota buckets into ProviderQuota."""
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    buckets = data.get("buckets")
    if not isinstance(buckets, list):
        buckets = []

    short_candidates: List[Tuple[QuotaWindow, bool]] = []
    weekly_candidates: List[Tuple[QuotaWindow, bool]] = []
    extra_windows: List[QuotaWindow] = []
    seen_models: Dict[str, QuotaWindow] = {}

    for item in buckets:
        if not isinstance(item, dict):
            continue
        frac_raw = item.get("remainingFraction")
        if frac_raw is None:
            continue
        remaining = clamp_percent(float(frac_raw) * 100.0)
        used = clamp_percent(100.0 - remaining)
        model_id = str(item.get("modelId") or "gemini").strip()
        token_type = str(item.get("tokenType") or "").strip()
        reset_raw = item.get("resetTime")
        reset_dt = parse_iso_datetime(str(reset_raw)) if reset_raw else None
        reset_iso = reset_dt.isoformat() if reset_dt else (str(reset_raw) if reset_raw else None)

        seconds_left: Optional[float] = None
        if reset_dt is not None:
            seconds_left = (reset_dt - ref_now).total_seconds()

        is_pro = "pro" in model_id.lower()
        is_weekly = seconds_left is not None and seconds_left > 30 * 3600

        if is_weekly:
            label = t("win_weekly", lang)
            win_secs = 604800
        elif seconds_left is not None and seconds_left <= 6 * 3600:
            label = t("win_5h", lang)
            win_secs = 18000
        else:
            label = t("win_24h", lang)
            win_secs = 86400

        window = QuotaWindow(
            label=label,
            remaining_percent=remaining,
            used_percent=used,
            reset_at=reset_iso,
            window_seconds=win_secs,
            note=f"{model_id} ({token_type})" if token_type else model_id,
        )

        if is_weekly:
            weekly_candidates.append((window, is_pro))
        else:
            short_candidates.append((window, is_pro))

        # Keep lowest-remaining bucket per modelId for --detail view
        prev = seen_models.get(model_id)
        if prev is None or (
            window.remaining_percent is not None
            and (prev.remaining_percent is None or window.remaining_percent < prev.remaining_percent)
        ):
            seen_models[model_id] = QuotaWindow(
                label=model_id,
                remaining_percent=remaining,
                used_percent=used,
                reset_at=reset_iso,
                window_seconds=win_secs,
                note=token_type or None,
            )

    def _pick_best(candidates: List[Tuple[QuotaWindow, bool]]) -> Optional[QuotaWindow]:
        if not candidates:
            return None
        pro_only = [w for w, is_pro in candidates if is_pro]
        pool = pro_only if pro_only else [w for w, _ in candidates]
        return min(
            pool,
            key=lambda w: w.remaining_percent if w.remaining_percent is not None else 999.0,
        )

    five_hour = _pick_best(short_candidates)
    weekly = _pick_best(weekly_candidates)
    extra_windows = list(seen_models.values())
    empty_err = (
        t("err_gemini_empty_buckets", lang)
        if five_hour is None and weekly is None
        else None
    )

    return ProviderQuota(
        provider="gemini",
        display_name="Gemini",
        status="ok",
        fetched_at=utc_now_iso(ref_now),
        plan=plan,
        five_hour=five_hour,
        weekly=weekly,
        extra_windows=extra_windows,
        error=empty_err,
        auth_source=auth_source,
    )


def _parse_countdown_to_iso(text: Optional[str], now: datetime) -> Optional[str]:
    """Convert countdown text like '4h 12m' or '5 days 18 hours' to UTC ISO timestamp."""
    if not text or not isinstance(text, str):
        return None
    days = 0.0
    hours = 0.0
    minutes = 0.0
    m_day = re.search(r"(\d+(?:\.\d+)?)\s*(?:d|days?|天)", text, re.IGNORECASE)
    m_hr = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hrs?|hours?|小時)", text, re.IGNORECASE)
    m_min = re.search(r"(\d+(?:\.\d+)?)\s*(?:m|mins?|minutes?|分)", text, re.IGNORECASE)
    if not (m_day or m_hr or m_min):
        return None
    if m_day:
        days = float(m_day.group(1))
    if m_hr:
        hours = float(m_hr.group(1))
    if m_min:
        minutes = float(m_min.group(1))
    total = timedelta(days=days, hours=hours, minutes=minutes)
    if total.total_seconds() <= 0:
        return None
    return (now + total).astimezone(timezone.utc).isoformat()


def _extract_json_dict(raw_text: str) -> Optional[Dict[str, Any]]:
    """Extract a JSON object from raw text or fenced ```json ... ``` blocks."""
    cleaned = raw_text.strip()
    if not cleaned:
        return None
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL | re.IGNORECASE)
    candidate = fence_match.group(1) if fence_match else cleaned
    try:
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return None


def _parse_agy_quotas_payload(
    payload: Dict[str, Any],
    now: datetime,
    auth_source: str,
    lang: str = "en",
) -> ProviderQuota:
    plan_raw = payload.get("plan") or payload.get("tier")
    plan = str(plan_raw).strip() if plan_raw else None
    quotas = payload.get("quotas") or []

    gemini_short: List[QuotaWindow] = []
    gemini_weekly: List[QuotaWindow] = []
    fallback_short: List[QuotaWindow] = []
    fallback_weekly: List[QuotaWindow] = []
    extra_windows: List[QuotaWindow] = []

    for item in quotas:
        if not isinstance(item, dict):
            continue
        group = str(item.get("model_group") or item.get("name") or item.get("label") or "Gemini").strip()
        win_raw = str(item.get("window") or item.get("period") or "").strip().lower()

        rem: Optional[float] = None
        used: Optional[float] = None
        if item.get("remaining_percentage") is not None:
            rem = clamp_percent(float(item["remaining_percentage"]))
        elif item.get("remaining_percent") is not None:
            rem = clamp_percent(float(item["remaining_percent"]))
        elif item.get("remainingFraction") is not None:
            frac = float(item["remainingFraction"])
            rem = clamp_percent(frac * 100.0 if frac <= 1.0 else frac)
        elif item.get("consumed_percentage") is not None:
            used = clamp_percent(float(item["consumed_percentage"]))
            rem = clamp_percent(100.0 - used)
        elif item.get("used_percent") is not None:
            used = clamp_percent(float(item["used_percent"]))
            rem = clamp_percent(100.0 - used)

        if rem is None:
            continue
        if used is None:
            used = clamp_percent(100.0 - rem)

        reset_raw = item.get("resets_at") or item.get("reset_at") or item.get("resetTime")
        reset_dt = parse_iso_datetime(str(reset_raw)) if reset_raw else None
        reset_iso = reset_dt.isoformat() if reset_dt else None
        if reset_iso is None and item.get("reset_countdown"):
            reset_iso = _parse_countdown_to_iso(str(item["reset_countdown"]), now)

        is_weekly = any(tok in win_raw for tok in ("week", "7d", "7-day", "一週", "週", "周", "週間"))
        label = t("win_weekly", lang) if is_weekly else t("win_5h", lang)
        win_secs = 604800 if is_weekly else 18000

        qw = QuotaWindow(
            label=label,
            remaining_percent=rem,
            used_percent=used,
            reset_at=reset_iso,
            window_seconds=win_secs,
            note=group,
        )
        extra_windows.append(
            QuotaWindow(
                label=f"{group} ({label})",
                remaining_percent=rem,
                used_percent=used,
                reset_at=reset_iso,
                window_seconds=win_secs,
            )
        )

        is_shared_other = ("claude" in group.lower() or "gpt" in group.lower()) and "gemini" not in group.lower()
        if is_weekly:
            (fallback_weekly if is_shared_other else gemini_weekly).append(qw)
        else:
            (fallback_short if is_shared_other else gemini_short).append(qw)

    five_hour = (
        min(gemini_short, key=lambda w: w.remaining_percent or 999.0)
        if gemini_short
        else (min(fallback_short, key=lambda w: w.remaining_percent or 999.0) if fallback_short else None)
    )
    weekly = (
        min(gemini_weekly, key=lambda w: w.remaining_percent or 999.0)
        if gemini_weekly
        else (min(fallback_weekly, key=lambda w: w.remaining_percent or 999.0) if fallback_weekly else None)
    )

    return ProviderQuota(
        provider="gemini",
        display_name="Gemini",
        status="ok",
        fetched_at=utc_now_iso(now),
        plan=plan,
        five_hour=five_hour,
        weekly=weekly,
        extra_windows=extra_windows,
        auth_source=auth_source,
    )


def _parse_agy_text_usage(
    text: str,
    now: datetime,
    auth_source: str,
    lang: str = "en",
) -> ProviderQuota:
    five_hour: Optional[QuotaWindow] = None
    weekly: Optional[QuotaWindow] = None
    plan: Optional[str] = None

    plan_match = re.search(r"(?:Plan|Tier|方案)\s*[:：]\s*([^\n]+)", text, re.IGNORECASE)
    if plan_match:
        plan = plan_match.group(1).strip()

    for line in text.splitlines():
        low = line.lower()
        pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", line)
        if not pct_match:
            continue
        val = clamp_percent(float(pct_match.group(1)))
        is_used = any(k in low for k in ("used", "consumed", "已用", "已使用"))
        rem = clamp_percent(100.0 - val) if is_used else val
        used = val if is_used else clamp_percent(100.0 - val)

        iso_match = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)", line)
        reset_iso: Optional[str] = None
        if iso_match:
            parsed_dt = parse_iso_datetime(iso_match.group(1))
            if parsed_dt is not None and parsed_dt.year > 1971:
                reset_iso = parsed_dt.isoformat()
        if reset_iso is None:
            reset_iso = _parse_countdown_to_iso(line, now)

        if any(k in low for k in ("5h", "5-hour", "5 hour", "five hour", "five-hour", "5小時", "5小时", "5時間")) and five_hour is None:
            five_hour = QuotaWindow(
                label=t("win_5h", lang),
                remaining_percent=rem,
                used_percent=used,
                reset_at=reset_iso,
                window_seconds=18000,
            )
        elif any(k in low for k in ("weekly", "7d", "7-day", "7 day", "一週", "週", "一周", "周", "週間")) and weekly is None:
            weekly = QuotaWindow(
                label=t("win_weekly", lang),
                remaining_percent=rem,
                used_percent=used,
                reset_at=reset_iso,
                window_seconds=604800,
            )

    if five_hour is None and weekly is None:
        snippet = " ".join(text.strip().split())[:160]
        return ProviderQuota(
            provider="gemini",
            display_name="Gemini",
            status="error",
            fetched_at=utc_now_iso(now),
            plan=plan,
            error=t("err_agy_parse", lang, snippet=snippet) if snippet else t("err_agy_empty", lang),
            auth_source=auth_source,
        )

    return ProviderQuota(
        provider="gemini",
        display_name="Gemini",
        status="ok",
        fetched_at=utc_now_iso(now),
        plan=plan,
        five_hour=five_hour,
        weekly=weekly,
        auth_source=auth_source,
    )


def _parse_agy_groups_payload(
    groups: List[Any],
    now: datetime,
    auth_source: str,
    plan: Optional[str] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Parse `command.data.groups[].buckets[]` from `agy -p /usage --output-format json`."""
    gemini_short: List[QuotaWindow] = []
    gemini_weekly: List[QuotaWindow] = []
    fallback_short: List[QuotaWindow] = []
    fallback_weekly: List[QuotaWindow] = []
    extra_windows: List[QuotaWindow] = []

    for group in groups:
        if not isinstance(group, dict):
            continue
        group_name = str(group.get("name") or "Gemini").strip()
        buckets = group.get("buckets")
        if not isinstance(buckets, list):
            continue

        for bucket in buckets:
            if not isinstance(bucket, dict):
                continue
            frac_raw = bucket.get("remaining_fraction")
            if frac_raw is None:
                frac_raw = bucket.get("remainingFraction")
            if frac_raw is None:
                continue

            frac = float(frac_raw)
            remaining = clamp_percent(frac * 100.0 if frac <= 1.0 else frac)
            used = clamp_percent(100.0 - remaining)

            reset_raw = bucket.get("reset_time") or bucket.get("resetTime")
            reset_dt = parse_iso_datetime(str(reset_raw)) if reset_raw else None
            reset_iso = reset_dt.isoformat() if (reset_dt is not None and reset_dt.year > 1971) else None

            bucket_id = str(bucket.get("id") or "").lower()
            win_str = str(bucket.get("window") or "").lower()
            bucket_name = str(bucket.get("name") or "").lower()
            combined = f"{win_str} {bucket_id} {bucket_name}"

            is_weekly = any(tok in combined for tok in ("weekly", "week", "7d"))
            is_five_hour = any(tok in combined for tok in ("5h", "5-hour", "five hour"))
            if not is_weekly and not is_five_hour:
                is_five_hour = True

            label = t("win_weekly", lang) if is_weekly else t("win_5h", lang)
            win_secs = 604800 if is_weekly else 18000

            is_gemini_group = "gemini" in group_name.lower() or bucket_id.startswith("gemini")
            qw = QuotaWindow(
                label=label,
                remaining_percent=remaining,
                used_percent=used,
                reset_at=reset_iso,
                window_seconds=win_secs,
                note=group_name if not is_gemini_group else None,
            )

            if is_gemini_group:
                if is_weekly:
                    gemini_weekly.append(qw)
                else:
                    gemini_short.append(qw)
            else:
                if is_weekly:
                    fallback_weekly.append(qw)
                else:
                    fallback_short.append(qw)
                extra_windows.append(
                    QuotaWindow(
                        label=f"{group_name} ({label})",
                        remaining_percent=remaining,
                        used_percent=used,
                        reset_at=reset_iso,
                        window_seconds=win_secs,
                    )
                )

    five_hour = (
        min(gemini_short, key=lambda w: w.remaining_percent if w.remaining_percent is not None else 999.0)
        if gemini_short
        else (min(fallback_short, key=lambda w: w.remaining_percent if w.remaining_percent is not None else 999.0) if fallback_short else None)
    )
    weekly = (
        min(gemini_weekly, key=lambda w: w.remaining_percent if w.remaining_percent is not None else 999.0)
        if gemini_weekly
        else (min(fallback_weekly, key=lambda w: w.remaining_percent if w.remaining_percent is not None else 999.0) if fallback_weekly else None)
    )

    return ProviderQuota(
        provider="gemini",
        display_name="Gemini",
        status="ok",
        fetched_at=utc_now_iso(now),
        plan=plan or "Antigravity",
        five_hour=five_hour,
        weekly=weekly,
        extra_windows=extra_windows,
        auth_source=auth_source,
    )


def parse_agy_usage_output(
    stdout_text: str,
    now: Optional[datetime] = None,
    auth_source: str = "cli:agy",
    lang: str = "en",
) -> ProviderQuota:
    """Parse output from `agy -p /usage --output-format json` into ProviderQuota."""
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    envelope = _extract_json_dict(stdout_text)
    if envelope is not None:
        if str(envelope.get("status") or "").upper() == "ERROR":
            err_msg = str(envelope.get("error") or envelope.get("response") or "agy error").strip()
            return ProviderQuota(
                provider="gemini",
                display_name="Gemini",
                status="error",
                fetched_at=utc_now_iso(ref_now),
                error=err_msg[:200],
                auth_source=auth_source,
            )

        cmd_obj = envelope.get("command")
        cmd_data = cmd_obj.get("data") if isinstance(cmd_obj, dict) else None
        if isinstance(cmd_data, dict) and isinstance(cmd_data.get("groups"), list):
            plan_val = str(cmd_data.get("plan")).strip() if cmd_data.get("plan") else None
            return _parse_agy_groups_payload(
                cmd_data["groups"], ref_now, auth_source, plan=plan_val, lang=lang
            )

        candidates: List[Dict[str, Any]] = [envelope]
        for key in ("structured_output", "data"):
            val = envelope.get(key)
            if isinstance(val, dict):
                candidates.append(val)
        resp_val = envelope.get("response")
        if isinstance(resp_val, dict):
            candidates.append(resp_val)
        elif isinstance(resp_val, str):
            nested = _extract_json_dict(resp_val)
            if nested is not None:
                candidates.append(nested)

        for cand in candidates:
            if isinstance(cand.get("quotas"), list):
                return _parse_agy_quotas_payload(cand, ref_now, auth_source, lang=lang)
            if isinstance(cand.get("buckets"), list):
                plan_val = str(cand.get("plan")).strip() if cand.get("plan") else None
                return parse_gemini_usage(
                    cand, now=ref_now, plan=plan_val, auth_source=auth_source, lang=lang
                )

        if isinstance(resp_val, str) and resp_val.strip():
            return _parse_agy_text_usage(resp_val, ref_now, auth_source, lang=lang)

    return _parse_agy_text_usage(stdout_text, ref_now, auth_source, lang=lang)


def fetch_gemini_via_agy(
    agy_bin: str,
    config: Optional[Dict[str, Any]] = None,
    cache_path: Optional[Path] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Fetch Gemini quota by running `agy -p /usage --output-format json`."""
    timeout = max(20, int((config or {}).get("timeout_seconds") or 10))
    env = dict(os.environ)
    extra_path = f"{Path.home() / '.local' / 'bin'}:/opt/homebrew/bin:/usr/local/bin"
    env["PATH"] = f"{extra_path}:{env.get('PATH', '')}"

    try:
        proc = subprocess.run(
            [agy_bin, "-p", "/usage", "--output-format", "json"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        cached = get_cached_provider("gemini", max_age_seconds=None, cache_path=cache_path)
        if cached is not None:
            cached.status = "cached"
            cached.error = t("err_agy_timeout_cached", lang)
            return cached
        return ProviderQuota(
            provider="gemini",
            display_name="Gemini",
            status="error",
            fetched_at=utc_now_iso(),
            error=t("err_agy_timeout", lang),
            auth_source=f"cli:{agy_bin}",
        )
    except OSError as exc:
        return ProviderQuota(
            provider="gemini",
            display_name="Gemini",
            status="error",
            fetched_at=utc_now_iso(),
            error=t("err_agy_exec", lang, exc=exc),
            auth_source=f"cli:{agy_bin}",
        )

    if proc.returncode != 0:
        err_text = (proc.stderr or proc.stdout or "").strip()
        low = err_text.lower()
        if any(k in low for k in ("login", "auth", "sign in", "unauthorized", "unauthenticated")):
            msg = t("err_agy_login", lang)
        else:
            snippet = " ".join(err_text.split())[:160]
            detail = f": {snippet}" if snippet else ""
            msg = t("err_agy_failed", lang, code=proc.returncode, detail=detail)
        return ProviderQuota(
            provider="gemini",
            display_name="Gemini",
            status="error",
            fetched_at=utc_now_iso(),
            error=msg,
            auth_source=f"cli:{agy_bin}",
        )

    quota = parse_agy_usage_output(proc.stdout, auth_source=f"cli:{agy_bin}", lang=lang)
    return save_and_return(quota, cache_path=cache_path)


def fetch_gemini_quota(
    config: Optional[Dict[str, Any]] = None,
    cache_path: Optional[Path] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Fetch Gemini subscription quota via Antigravity CLI (`agy`) or OAuth fallback."""
    env_token = os.environ.get("GEMINI_OAUTH_TOKEN", "").strip()
    cfg_token = str(((config or {}).get("gemini") or {}).get("access_token") or "").strip()

    if not env_token and not cfg_token:
        agy_bin = discover_agy_binary(config)
        if agy_bin:
            return fetch_gemini_via_agy(agy_bin, config=config, cache_path=cache_path, lang=lang)

    token, refresh, cid, csec, project_id, expiry_ms, source = discover_gemini_credentials(config)
    if not token and not (refresh and cid and csec):
        return ProviderQuota(
            provider="gemini",
            display_name="Gemini",
            status="unconfigured",
            fetched_at=utc_now_iso(),
            error=t("err_gemini_unconfigured", lang),
        )

    timeout = int((config or {}).get("timeout_seconds") or 10)
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    if (not token or (expiry_ms is not None and expiry_ms <= now_ms + 30000)) and refresh and cid and csec:
        refreshed = _refresh_google_access_token(refresh, cid, csec, timeout=timeout)
        if refreshed:
            token = refreshed

    if not token:
        return ProviderQuota(
            provider="gemini",
            display_name="Gemini",
            status="error",
            fetched_at=utc_now_iso(),
            error=t("err_gemini_auth", lang),
            auth_source=source,
        )

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    plan: Optional[str] = None
    if not project_id:
        try:
            load_resp = http_json_request(
                GEMINI_LOAD_URL,
                method="POST",
                headers=headers,
                json_body={
                    "metadata": {
                        "ideType": "GEMINI_CLI",
                        "platform": "PLATFORM_UNSPECIFIED",
                        "pluginType": "GEMINI",
                    }
                },
                timeout=timeout,
                lang=lang,
            )
            discovered_project, plan = _extract_project_and_plan(load_resp)
            if discovered_project:
                project_id = discovered_project
        except HttpRequestError as exc:
            if exc.status_code in (401, 403):
                return handle_fetch_error(
                    provider_key="gemini",
                    display_name="Gemini",
                    exc=exc,
                    auth_expired_hint=t("err_gemini_auth", lang),
                    auth_source=source,
                    cache_path=cache_path,
                    lang=lang,
                )

    quota_body: Dict[str, Any] = {"project": project_id} if project_id else {}
    try:
        data = http_json_request(
            GEMINI_QUOTA_URL,
            method="POST",
            headers=headers,
            json_body=quota_body,
            timeout=timeout,
            lang=lang,
        )
    except HttpRequestError as exc:
        return handle_fetch_error(
            provider_key="gemini",
            display_name="Gemini",
            exc=exc,
            auth_expired_hint=t("err_gemini_auth", lang),
            auth_source=source,
            plan=plan,
            cache_path=cache_path,
            lang=lang,
        )

    quota = parse_gemini_usage(data, plan=plan, auth_source=source, lang=lang)
    return save_and_return(quota, cache_path=cache_path)
