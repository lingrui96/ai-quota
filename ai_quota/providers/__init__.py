"""Provider orchestration, demo report generator, and credential diagnostics."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from ..config import detect_environment, get_cached_provider, load_config
from ..i18n import resolve_lang, t
from ..models import ProviderQuota, QuotaWindow, UsageReport
from .claude import discover_claude_credentials, fetch_claude_quota
from .common import utc_now_iso
from .gemini import discover_agy_binary, discover_gemini_credentials, fetch_gemini_quota
from .gpt import discover_gpt_credentials, fetch_gpt_quota

PROVIDER_ORDER = ("claude", "gpt", "gemini")

FETCHERS: Dict[str, Callable[..., ProviderQuota]] = {
    "claude": fetch_claude_quota,
    "gpt": fetch_gpt_quota,
    "gemini": fetch_gemini_quota,
}


def build_demo_report(
    providers: Optional[Iterable[str]] = None,
    now: Optional[datetime] = None,
    lang: str = "en",
) -> UsageReport:
    """Return realistic demo quota data for testing CLI and Menu Bar rendering."""
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)

    selected = list(providers) if providers else list(PROVIDER_ORDER)
    demo_map: Dict[str, ProviderQuota] = {
        "claude": ProviderQuota(
            provider="claude",
            display_name="Claude",
            status="ok",
            fetched_at=utc_now_iso(ref),
            plan="Max",
            five_hour=QuotaWindow(
                label=t("win_5h", lang),
                remaining_percent=63.0,
                used_percent=37.0,
                reset_at=(ref + timedelta(hours=2, minutes=15)).isoformat(),
                window_seconds=18000,
            ),
            weekly=QuotaWindow(
                label=t("win_weekly", lang),
                remaining_percent=74.0,
                used_percent=26.0,
                reset_at=(ref + timedelta(days=3, hours=4)).isoformat(),
                window_seconds=604800,
            ),
            extra_windows=[
                QuotaWindow(
                    label=f"{t('win_weekly', lang)} (Sonnet)",
                    remaining_percent=91.0,
                    used_percent=9.0,
                    reset_at=(ref + timedelta(days=3, hours=4)).isoformat(),
                    window_seconds=604800,
                )
            ],
            auth_source="demo",
        ),
        "gpt": ProviderQuota(
            provider="gpt",
            display_name="GPT",
            status="ok",
            fetched_at=utc_now_iso(ref),
            plan="Plus",
            five_hour=QuotaWindow(
                label=t("win_5h", lang),
                remaining_percent=85.0,
                used_percent=15.0,
                reset_at=(ref + timedelta(hours=4, minutes=20)).isoformat(),
                window_seconds=18000,
            ),
            weekly=QuotaWindow(
                label=t("win_weekly", lang),
                remaining_percent=42.0,
                used_percent=58.0,
                reset_at=(ref + timedelta(days=2, hours=11)).isoformat(),
                window_seconds=604800,
            ),
            auth_source="demo",
        ),
        "gemini": ProviderQuota(
            provider="gemini",
            display_name="Gemini",
            status="ok",
            fetched_at=utc_now_iso(ref),
            plan="AI Pro",
            five_hour=QuotaWindow(
                label=t("win_5h", lang),
                remaining_percent=80.0,
                used_percent=20.0,
                reset_at=(ref + timedelta(hours=3, minutes=5)).isoformat(),
                window_seconds=18000,
                note="gemini-2.5-pro",
            ),
            weekly=QuotaWindow(
                label=t("win_weekly", lang),
                remaining_percent=88.0,
                used_percent=12.0,
                reset_at=(ref + timedelta(days=5, hours=2)).isoformat(),
                window_seconds=604800,
                note="gemini-2.5-pro",
            ),
            extra_windows=[
                QuotaWindow(
                    label="gemini-2.5-pro",
                    remaining_percent=80.0,
                    used_percent=20.0,
                    reset_at=(ref + timedelta(hours=3, minutes=5)).isoformat(),
                    window_seconds=18000,
                ),
                QuotaWindow(
                    label="gemini-2.5-flash",
                    remaining_percent=96.0,
                    used_percent=4.0,
                    reset_at=(ref + timedelta(hours=18, minutes=30)).isoformat(),
                    window_seconds=86400,
                ),
            ],
            auth_source="demo",
        ),
    }

    return UsageReport(
        generated_at=utc_now_iso(ref),
        environment=detect_environment(),
        language=lang,
        providers=[demo_map[p] for p in selected if p in demo_map],
    )


def fetch_all_usage(
    providers: Optional[Iterable[str]] = None,
    force_refresh: bool = False,
    demo: bool = False,
    config: Optional[Dict[str, Any]] = None,
    cache_path: Optional[Path] = None,
    lang: Optional[str] = None,
) -> UsageReport:
    """Fetch quota status for all selected providers concurrently."""
    cfg = config if config is not None else load_config()
    eff_lang = resolve_lang(lang, cfg)
    selected = [p for p in (providers or PROVIDER_ORDER) if p in FETCHERS]
    if demo:
        return build_demo_report(selected, lang=eff_lang)

    ttl = int(cfg.get("cache_ttl_seconds") or 60)

    results: Dict[str, ProviderQuota] = {}
    to_fetch: List[str] = []

    for key in selected:
        if not force_refresh and ttl > 0:
            cached = get_cached_provider(key, max_age_seconds=ttl, cache_path=cache_path)
            if cached is not None and cached.status in ("ok", "cached"):
                cached.status = "cached"
                results[key] = cached
                continue
        to_fetch.append(key)

    if to_fetch:
        with ThreadPoolExecutor(max_workers=len(to_fetch)) as pool:
            future_map = {
                key: pool.submit(FETCHERS[key], cfg, cache_path, eff_lang) for key in to_fetch
            }
            for key, fut in future_map.items():
                try:
                    results[key] = fut.result()
                except Exception as exc:
                    results[key] = ProviderQuota(
                        provider=key,
                        display_name=key.upper(),
                        status="error",
                        fetched_at=utc_now_iso(),
                        error=t("err_unexpected", eff_lang, exc=exc),
                    )

    return UsageReport(
        generated_at=utc_now_iso(),
        environment=detect_environment(),
        language=eff_lang,
        providers=[results[k] for k in selected if k in results],
    )


def diagnose_providers(
    config: Optional[Dict[str, Any]] = None,
    lang: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Inspect credential discovery status without revealing raw secrets."""
    cfg = config if config is not None else load_config()
    eff_lang = resolve_lang(lang, cfg)

    claude_tok, claude_src, claude_plan = discover_claude_credentials(cfg)
    gpt_tok, gpt_acct, gpt_src = discover_gpt_credentials(cfg)
    agy_bin = discover_agy_binary(cfg)
    gem_tok, gem_ref, gem_cid, gem_csec, gem_proj, _, gem_src = discover_gemini_credentials(cfg)
    gem_configured = bool(agy_bin or gem_tok or (gem_ref and gem_cid and gem_csec))
    gem_source = f"cli:{agy_bin}" if agy_bin else gem_src

    return [
        {
            "provider": "claude",
            "display_name": "Claude",
            "configured": bool(claude_tok),
            "source": claude_src,
            "detail": t("doctor_plan_hint", eff_lang, plan=claude_plan) if claude_plan else None,
            "hint": t("hint_claude", eff_lang),
        },
        {
            "provider": "gpt",
            "display_name": "GPT",
            "configured": bool(gpt_tok),
            "source": gpt_src,
            "detail": f"Account ID: {gpt_acct[:8]}..." if gpt_acct else None,
            "hint": t("hint_gpt", eff_lang),
        },
        {
            "provider": "gemini",
            "display_name": "Gemini",
            "configured": gem_configured,
            "source": gem_source,
            "detail": f"Project: {gem_proj}" if gem_proj else None,
            "hint": t("hint_gemini", eff_lang),
        },
    ]
