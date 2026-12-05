"""Terminal formatting helpers with CJK-aware alignment and ANSI coloring."""

from __future__ import annotations

import os
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .i18n import localize_window_label, t
from .models import ProviderQuota, QuotaWindow, UsageReport

ANSI_RESET = "\033[0m"
ANSI_BOLD = "\033[1m"
ANSI_DIM = "\033[2m"
ANSI_GREEN = "\033[32m"
ANSI_YELLOW = "\033[33m"
ANSI_RED = "\033[31m"
ANSI_CYAN = "\033[36m"

def format_countdown(
    reset_at_iso: Optional[str],
    now: Optional[datetime] = None,
    lang: str = "en",
) -> str:
    """Format time remaining until reset_at in the target language."""
    dt = _parse_dt(reset_at_iso)
    if dt is None:
        return "--"
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    diff = int((dt - ref).total_seconds())
    if diff <= 60:
        return t("reset_soon", lang)
    minutes = diff // 60
    hours = minutes // 60
    days = hours // 24
    rem_hours = hours % 24
    rem_minutes = minutes % 60

    if days > 0:
        return t("cd_days_hours", lang, d=days, h=rem_hours) if rem_hours > 0 else t("cd_days", lang, d=days)
    if hours > 0:
        return t("cd_hours_mins", lang, h=hours, m=rem_minutes) if rem_minutes > 0 else t("cd_hours", lang, h=hours)
    return t("cd_mins", lang, m=rem_minutes)


def format_local_reset(
    reset_at_iso: Optional[str],
    now: Optional[datetime] = None,
    lang: str = "en",
) -> str:
    """Format reset timestamp in local timezone."""
    dt = _parse_dt(reset_at_iso)
    if dt is None:
        return "--"
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    local_dt = dt.astimezone()
    local_now = ref.astimezone()

    day_delta = (local_dt.date() - local_now.date()).days
    hm = local_dt.strftime("%H:%M")
    if day_delta == 0:
        return hm
    if day_delta == 1:
        return t("tomorrow", lang, hm=hm)
    weekday = t(f"wd_{local_dt.weekday()}", lang)
    return f"{weekday} {hm} ({local_dt.strftime('%m/%d')})"


def display_width(text: str) -> int:
    """Compute monospace terminal display width accounting for East Asian Wide/Fullwidth chars."""
    width = 0
    for ch in text:
        if unicodedata.combining(ch):
            continue
        ea = unicodedata.east_asian_width(ch)
        width += 2 if ea in ("W", "F") else 1
    return width


def pad_display(text: str, target_width: int, align_right: bool = False) -> str:
    """Pad text with spaces so its terminal display width reaches target_width."""
    current = display_width(text)
    if current >= target_width:
        return text
    padding = " " * (target_width - current)
    return (padding + text) if align_right else (text + padding)


def should_use_color(no_color: bool = False) -> bool:
    """Determine whether ANSI colors should be emitted."""
    if no_color or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _colorize(text: str, color: str, enabled: bool) -> str:
    if not enabled:
        return text
    return f"{color}{text}{ANSI_RESET}"


def _percent_color(remaining: Optional[float]) -> str:
    if remaining is None:
        return ANSI_DIM
    if remaining >= 50.0:
        return ANSI_GREEN
    if remaining >= 20.0:
        return ANSI_YELLOW
    return ANSI_RED


def _parse_dt(iso_str: Optional[str]) -> Optional[datetime]:
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def make_bar(remaining: Optional[float], width: int = 10) -> str:
    """Render an ASCII/Unicode progress bar representing remaining quota."""
    if remaining is None:
        return "░" * width
    filled = round(max(0.0, min(100.0, remaining)) / 100.0 * width)
    return ("█" * filled) + ("░" * (width - filled))


def _format_window_line(
    label: str,
    window: Optional[QuotaWindow],
    use_color: bool,
    now: datetime,
    lang: str,
    empty_hint: str = "--",
    label_width: int = 8,
) -> str:
    lbl = pad_display(label, label_width)
    if window is None or window.remaining_percent is None:
        dim_hint = _colorize(empty_hint, ANSI_DIM, use_color)
        return f"  {lbl} {dim_hint}"

    rem = window.remaining_percent
    color = _percent_color(rem)
    bar = _colorize(make_bar(rem, 10), color, use_color)
    pct_str = _colorize(f"{rem:5.1f}%", color, use_color)
    countdown = format_countdown(window.reset_at, now=now, lang=lang)
    local_reset = format_local_reset(window.reset_at, now=now, lang=lang)
    reset_info = (
        t("reset_prefix", lang, countdown=countdown, local=local_reset)
        if window.reset_at
        else t("reset_unknown", lang)
    )
    note_suffix = f"  [{window.note}]" if window.note else ""
    rem_word = t("remaining", lang)
    return f"  {lbl} {bar} {rem_word} {pct_str}  │ {reset_info}{note_suffix}"


def _provider_header(pq: ProviderQuota, use_color: bool, lang: str) -> str:
    title = pq.display_name
    if pq.plan:
        title = f"{title} ({pq.plan})"
    title_colored = _colorize(title, ANSI_BOLD + ANSI_CYAN, use_color)

    badge = ""
    if pq.status == "cached":
        badge = " " + _colorize(t("badge_cached", lang), ANSI_YELLOW, use_color)
    elif pq.status == "unconfigured":
        badge = " " + _colorize(t("badge_unconfigured", lang), ANSI_DIM, use_color)
    elif pq.status == "error":
        badge = " " + _colorize(t("badge_error", lang), ANSI_RED, use_color)
    elif pq.auth_source == "demo":
        badge = " " + _colorize("[Demo]", ANSI_DIM, use_color)
    return f"{title_colored}{badge}"


def render_table(
    report: UsageReport,
    detail: bool = False,
    use_color: bool = True,
    now: Optional[datetime] = None,
    lang: Optional[str] = None,
) -> str:
    """Render a full multi-provider summary table for terminal display."""
    eff_lang = lang or report.language or "en"
    ref_now = now or datetime.now(timezone.utc)
    local_gen = (_parse_dt(report.generated_at) or ref_now).astimezone()
    header_time = local_gen.strftime("%Y-%m-%d %H:%M:%S")
    top_line = _colorize(
        t("app_title", eff_lang, env=report.environment, time=header_time),
        ANSI_BOLD,
        use_color,
    )
    sep = _colorize("─" * 66, ANSI_DIM, use_color)

    lines: List[str] = [top_line, sep]
    for idx, pq in enumerate(report.providers):
        lines.append(_provider_header(pq, use_color, eff_lang))
        if pq.status in ("unconfigured", "error") and not pq.five_hour and not pq.weekly:
            err_msg = pq.error or t("no_data", eff_lang)
            err_color = ANSI_DIM if pq.status == "unconfigured" else ANSI_RED
            lines.append("  " + _colorize(err_msg, err_color, use_color))
        else:
            five_lbl = (
                localize_window_label(pq.five_hour.label, eff_lang, pq.five_hour.window_seconds)
                if pq.five_hour
                else t("win_5h", eff_lang)
            )
            week_lbl = (
                localize_window_label(pq.weekly.label, eff_lang, pq.weekly.window_seconds)
                if pq.weekly
                else t("win_weekly", eff_lang)
            )
            extra_pairs = [
                (localize_window_label(extra.label, eff_lang, extra.window_seconds), extra)
                for extra in pq.extra_windows
            ]
            labels = [five_lbl, week_lbl]
            if detail and extra_pairs:
                labels.extend(lbl for lbl, _ in extra_pairs)
            lbl_width = max([8] + [display_width(lbl) for lbl in labels])
            lines.append(
                _format_window_line(
                    five_lbl,
                    pq.five_hour,
                    use_color,
                    ref_now,
                    eff_lang,
                    t("no_data", eff_lang),
                    lbl_width,
                )
            )
            lines.append(
                _format_window_line(
                    week_lbl,
                    pq.weekly,
                    use_color,
                    ref_now,
                    eff_lang,
                    t("no_weekly_limit", eff_lang),
                    lbl_width,
                )
            )
            if detail and extra_pairs:
                for extra_lbl, extra in extra_pairs:
                    lines.append(
                        _format_window_line(extra_lbl, extra, use_color, ref_now, eff_lang, "--", lbl_width)
                    )
            if pq.error:
                lines.append("  " + _colorize(t("note_prefix", eff_lang, err=pq.error), ANSI_YELLOW, use_color))
        if idx < len(report.providers) - 1:
            lines.append("")

    lines.append(sep)
    return "\n".join(lines)


def render_oneline(
    report: UsageReport,
    use_color: bool = True,
    now: Optional[datetime] = None,
    lang: Optional[str] = None,
) -> str:
    """Render a compact single-line summary suitable for prompts or status bars."""
    eff_lang = lang or report.language or "en"
    ref_now = now or datetime.now(timezone.utc)
    parts: List[str] = []

    for pq in report.providers:
        name = pq.display_name
        if pq.status in ("unconfigured", "error") and not pq.five_hour and not pq.weekly:
            tag = t("status_unconfigured", eff_lang) if pq.status == "unconfigured" else t("status_error", eff_lang)
            parts.append(f"{name}: " + _colorize(tag, ANSI_DIM if pq.status == "unconfigured" else ANSI_RED, use_color))
            continue

        segs: List[str] = []
        if pq.five_hour and pq.five_hour.remaining_percent is not None:
            rem5 = pq.five_hour.remaining_percent
            s5 = _colorize(f"5h {rem5:.0f}%", _percent_color(rem5), use_color)
            if pq.five_hour.reset_at:
                s5 += f"({format_countdown(pq.five_hour.reset_at, ref_now, lang=eff_lang)})"
            segs.append(s5)
        if pq.weekly and pq.weekly.remaining_percent is not None:
            rem7 = pq.weekly.remaining_percent
            s7 = _colorize(f"7d {rem7:.0f}%", _percent_color(rem7), use_color)
            if pq.weekly.reset_at:
                s7 += f"({format_countdown(pq.weekly.reset_at, ref_now, lang=eff_lang)})"
            segs.append(s7)
        joined = " / ".join(segs) if segs else "--"
        parts.append(f"{name}: {joined}")

    return "  |  ".join(parts)


def render_doctor(
    env_name: str,
    items: List[Dict[str, object]],
    config_path: Path,
    use_color: bool = True,
    lang: str = "en",
) -> str:
    """Render credential discovery diagnostics."""
    state_str = t("doctor_exists", lang) if config_path.is_file() else t("doctor_missing", lang)
    lines = [
        _colorize(t("doctor_title", lang, env=env_name), ANSI_BOLD, use_color),
        t("doctor_config_path", lang, path=config_path, state=state_str),
        "",
    ]
    for item in items:
        name = pad_display(str(item["display_name"]), 8)
        configured = bool(item["configured"])
        badge = (
            _colorize(t("doctor_detected", lang), ANSI_GREEN, use_color)
            if configured
            else _colorize(t("doctor_not_set", lang), ANSI_YELLOW, use_color)
        )
        src = (
            t("doctor_source", lang, source=item["source"])
            if item.get("source")
            else t("doctor_hint", lang, hint=item["hint"])
        )
        line = f"  {name} {badge}  │ {src}"
        if item.get("detail"):
            line += f" ({item['detail']})"
        lines.append(line)
    return "\n".join(lines)
