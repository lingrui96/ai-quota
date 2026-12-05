"""Shared HTTP, time, and cache-fallback helpers for provider fetchers."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from ..config import get_cached_provider, save_provider_cache
from ..i18n import t
from ..models import ProviderQuota


def utc_now_iso(now: Optional[datetime] = None) -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    dt = now or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def clamp_percent(value: float) -> float:
    """Clamp a percentage into [0.0, 100.0] rounded to 1 decimal place."""
    return round(max(0.0, min(100.0, float(value))), 1)


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp string into an aware UTC datetime."""
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


class HttpRequestError(Exception):
    """Represents an HTTP or network error from a provider endpoint."""

    def __init__(self, message: str, status_code: Optional[int] = None, body: str = "") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body


def http_json_request(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    form_body: Optional[bytes] = None,
    timeout: int = 10,
    lang: str = "en",
) -> Dict[str, Any]:
    """Execute an HTTP request using urllib and parse JSON response."""
    req_headers = dict(headers or {})
    data: Optional[bytes] = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    elif form_body is not None:
        data = form_body

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            if not raw.strip():
                return {}
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {"data": parsed}
    except urllib.error.HTTPError as exc:
        body_text = ""
        try:
            body_text = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        raise HttpRequestError(f"HTTP {exc.code}: {exc.reason}", status_code=exc.code, body=body_text) from exc
    except urllib.error.URLError as exc:
        raise HttpRequestError(t("err_http_network", lang, reason=exc.reason)) from exc
    except json.JSONDecodeError as exc:
        raise HttpRequestError(t("err_http_json", lang, exc=exc)) from exc
    except OSError as exc:
        raise HttpRequestError(t("err_http_conn", lang, exc=exc)) from exc


def handle_fetch_error(
    provider_key: str,
    display_name: str,
    exc: HttpRequestError,
    auth_expired_hint: str,
    auth_source: Optional[str] = None,
    plan: Optional[str] = None,
    cache_path: Optional[Path] = None,
    lang: str = "en",
) -> ProviderQuota:
    """Convert an HttpRequestError into a ProviderQuota with 429 cache fallback."""
    now_iso = utc_now_iso()
    if exc.status_code == 429:
        cached = get_cached_provider(provider_key, max_age_seconds=None, cache_path=cache_path)
        if cached is not None:
            cached.status = "cached"
            cached.error = t("err_429_cached", lang)
            return cached
        return ProviderQuota(
            provider=provider_key,
            display_name=display_name,
            status="error",
            fetched_at=now_iso,
            plan=plan,
            error=t("err_429", lang),
            auth_source=auth_source,
        )

    if exc.status_code in (401, 403):
        return ProviderQuota(
            provider=provider_key,
            display_name=display_name,
            status="error",
            fetched_at=now_iso,
            plan=plan,
            error=auth_expired_hint,
            auth_source=auth_source,
        )

    detail = f" ({exc})" if str(exc) else ""
    return ProviderQuota(
        provider=provider_key,
        display_name=display_name,
        status="error",
        fetched_at=now_iso,
        plan=plan,
        error=t("err_fetch_failed", lang, detail=detail),
        auth_source=auth_source,
    )


def save_and_return(quota: ProviderQuota, cache_path: Optional[Path] = None) -> ProviderQuota:
    """Persist successful quota to cache and return it."""
    if quota.status == "ok":
        save_provider_cache(quota.provider, quota, cache_path=cache_path)
    return quota
