"""Configuration, environment detection, and safe quota caching."""

from __future__ import annotations

import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import ProviderQuota

CONFIG_PATH = Path.home() / ".config" / "ai-quota" / "config.json"
CACHE_PATH = Path.home() / ".cache" / "ai-quota" / "cache.json"

DEFAULT_CONFIG: Dict[str, Any] = {
    "language": "auto",
    "cache_ttl_seconds": 60,
    "timeout_seconds": 10,
    "claude": {
        "access_token": "",
    },
    "gpt": {
        "access_token": "",
        "account_id": "",
    },
    "gemini": {
        "agy_bin": "",
        "access_token": "",
        "refresh_token": "",
        "client_id": "",
        "client_secret": "",
        "project_id": "",
    },
}

_WSL_EXCLUDED_USERS = {
    "public",
    "default",
    "default user",
    "all users",
    "desktop.ini",
}


def is_wsl() -> bool:
    """Detect whether the current process is running under Windows Subsystem for Linux."""
    if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
        return True
    if platform.system() != "Linux":
        return False
    try:
        proc_version = Path("/proc/version").read_text(encoding="utf-8", errors="ignore")
        return "microsoft" in proc_version.lower()
    except OSError:
        return False


def detect_environment() -> str:
    """Return human-readable OS environment name."""
    sys_name = platform.system()
    if sys_name == "Darwin":
        return "macOS"
    if sys_name == "Windows":
        return "Windows"
    if sys_name == "Linux":
        return "WSL" if is_wsl() else "Linux"
    return sys_name or "Unknown"


def find_wsl_windows_homes() -> List[Path]:
    """Return candidate Windows user home directories under /mnt/c/Users when on WSL."""
    if not is_wsl():
        return []
    users_root = Path("/mnt/c/Users")
    if not users_root.is_dir():
        return []
    homes: List[Path] = []
    try:
        for entry in sorted(users_root.iterdir()):
            if not entry.is_dir():
                continue
            if entry.name.lower() in _WSL_EXCLUDED_USERS:
                continue
            homes.append(entry)
    except OSError:
        return []
    return homes


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged: Dict[str, Any] = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load user configuration merged over defaults."""
    path = config_path or CONFIG_PATH
    if not path.is_file():
        return _deep_merge(DEFAULT_CONFIG, {})
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return _deep_merge(DEFAULT_CONFIG, raw)
    except (OSError, json.JSONDecodeError):
        pass
    return _deep_merge(DEFAULT_CONFIG, {})


def init_config(config_path: Optional[Path] = None) -> Path:
    """Write a template config file with restrictive permissions if missing or empty."""
    path = config_path or CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(
            json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def load_cache(cache_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load cached provider quota snapshots (never stores auth tokens)."""
    path = cache_path or CACHE_PATH
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_provider_cache(
    provider_key: str,
    quota: ProviderQuota,
    cache_path: Optional[Path] = None,
) -> None:
    """Persist a provider's latest successful quota snapshot to disk."""
    path = cache_path or CACHE_PATH
    cache = load_cache(path)
    cache[provider_key] = {
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "quota": quota.to_dict(),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except OSError:
        pass


def get_cached_provider(
    provider_key: str,
    max_age_seconds: Optional[int],
    cache_path: Optional[Path] = None,
) -> Optional[ProviderQuota]:
    """Return cached ProviderQuota if present and within max_age_seconds (None means any age)."""
    cache = load_cache(cache_path)
    entry = cache.get(provider_key)
    if not isinstance(entry, dict):
        return None
    saved_at_raw = entry.get("saved_at")
    quota_raw = entry.get("quota")
    if not isinstance(quota_raw, dict):
        return None

    if max_age_seconds is not None:
        if not isinstance(saved_at_raw, str):
            return None
        try:
            saved_at = datetime.fromisoformat(saved_at_raw.replace("Z", "+00:00"))
            if saved_at.tzinfo is None:
                saved_at = saved_at.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - saved_at).total_seconds()
            if age > max_age_seconds:
                return None
        except ValueError:
            return None

    return ProviderQuota.from_dict(quota_raw)
