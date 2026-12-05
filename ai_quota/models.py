"""Data models for AI subscription quota reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class QuotaWindow:
    """Represents a single rate-limit/usage window (e.g. 5-hour or weekly)."""

    label: str
    remaining_percent: Optional[float]
    used_percent: Optional[float]
    reset_at: Optional[str]
    window_seconds: Optional[int] = None
    note: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuotaWindow":
        return cls(
            label=str(data.get("label", "")),
            remaining_percent=data.get("remaining_percent"),
            used_percent=data.get("used_percent"),
            reset_at=data.get("reset_at"),
            window_seconds=data.get("window_seconds"),
            note=data.get("note"),
        )


@dataclass
class ProviderQuota:
    """Aggregated quota status for a single AI subscription provider."""

    provider: str
    display_name: str
    status: str  # "ok" | "cached" | "unconfigured" | "error"
    fetched_at: str
    plan: Optional[str] = None
    five_hour: Optional[QuotaWindow] = None
    weekly: Optional[QuotaWindow] = None
    extra_windows: List[QuotaWindow] = field(default_factory=list)
    error: Optional[str] = None
    auth_source: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "display_name": self.display_name,
            "status": self.status,
            "fetched_at": self.fetched_at,
            "plan": self.plan,
            "five_hour": self.five_hour.to_dict() if self.five_hour else None,
            "weekly": self.weekly.to_dict() if self.weekly else None,
            "extra_windows": [w.to_dict() for w in self.extra_windows],
            "error": self.error,
            "auth_source": self.auth_source,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProviderQuota":
        five_hour_raw = data.get("five_hour")
        weekly_raw = data.get("weekly")
        extras_raw = data.get("extra_windows") or []
        return cls(
            provider=str(data.get("provider", "")),
            display_name=str(data.get("display_name", "")),
            status=str(data.get("status", "error")),
            fetched_at=str(data.get("fetched_at", "")),
            plan=data.get("plan"),
            five_hour=QuotaWindow.from_dict(five_hour_raw) if isinstance(five_hour_raw, dict) else None,
            weekly=QuotaWindow.from_dict(weekly_raw) if isinstance(weekly_raw, dict) else None,
            extra_windows=[
                QuotaWindow.from_dict(item) for item in extras_raw if isinstance(item, dict)
            ],
            error=data.get("error"),
            auth_source=data.get("auth_source"),
        )


@dataclass
class UsageReport:
    """Complete report across all requested providers."""

    generated_at: str
    environment: str
    providers: List[ProviderQuota]
    language: str = "en"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "environment": self.environment,
            "language": self.language,
            "providers": [p.to_dict() for p in self.providers],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UsageReport":
        providers_raw = data.get("providers") or []
        return cls(
            generated_at=str(data.get("generated_at", "")),
            environment=str(data.get("environment", "")),
            language=str(data.get("language", "en")),
            providers=[
                ProviderQuota.from_dict(item) for item in providers_raw if isinstance(item, dict)
            ],
        )
