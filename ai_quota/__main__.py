"""Allow running via `python3 -m ai_quota`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
