"""CLI entrypoint for ai-quota."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import List, Optional

from . import __version__
from .config import CONFIG_PATH, detect_environment, init_config, load_config
from .formatting import render_doctor, render_oneline, render_table, should_use_color
from .i18n import SUPPORTED_LANGS, resolve_lang, t
from .providers import PROVIDER_ORDER, diagnose_providers, fetch_all_usage


def _parse_providers(raw: Optional[str]) -> Optional[List[str]]:
    if not raw:
        return None
    items = [part.strip().lower() for part in raw.split(",") if part.strip()]
    invalid = [item for item in items if item not in PROVIDER_ORDER]
    if invalid:
        lang = resolve_lang()
        raise argparse.ArgumentTypeError(
            t("invalid_provider", lang, items=", ".join(invalid), allowed=", ".join(PROVIDER_ORDER))
        )
    return items


def build_parser(lang: str = "en") -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-quota",
        description=t("cli_desc", lang),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--json", action="store_true", help=t("help_json", lang))
    parser.add_argument("-1", "--oneline", action="store_true", help=t("help_oneline", lang))
    parser.add_argument(
        "-w",
        "--watch",
        nargs="?",
        const=120,
        type=int,
        metavar="SECONDS",
        help=t("help_watch", lang),
    )
    parser.add_argument("-r", "--refresh", action="store_true", help=t("help_refresh", lang))
    parser.add_argument("-d", "--detail", action="store_true", help=t("help_detail", lang))
    parser.add_argument(
        "-p",
        "--provider",
        type=_parse_providers,
        help=t("help_provider", lang),
    )
    parser.add_argument(
        "-l",
        "--lang",
        choices=["auto", *SUPPORTED_LANGS],
        default=None,
        help=t("help_lang", lang),
    )
    parser.add_argument("--no-color", action="store_true", help=t("help_no_color", lang))
    parser.add_argument("--demo", action="store_true", help=t("help_demo", lang))
    parser.add_argument("--doctor", action="store_true", help=t("help_doctor", lang))
    parser.add_argument("--init-config", action="store_true", help=t("help_init_config", lang))
    return parser


def _render_once(args: argparse.Namespace, lang: str) -> str:
    report = fetch_all_usage(
        providers=args.provider,
        force_refresh=args.refresh,
        demo=args.demo,
        lang=lang,
    )
    if args.json:
        return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
    use_color = should_use_color(args.no_color)
    if args.oneline:
        return render_oneline(report, use_color=use_color, lang=lang)
    return render_table(report, detail=args.detail, use_color=use_color, lang=lang)


def _extract_early_lang(argv: Optional[List[str]]) -> Optional[str]:
    if argv is None:
        argv = sys.argv[1:]
    for idx, tok in enumerate(argv):
        if tok in ("-l", "--lang") and idx + 1 < len(argv):
            return argv[idx + 1]
        if tok.startswith("--lang="):
            return tok.split("=", 1)[1]
    return None


def main(argv: Optional[List[str]] = None) -> int:
    cfg = load_config()
    early_lang = resolve_lang(_extract_early_lang(argv), cfg)
    parser = build_parser(lang=early_lang)
    args = parser.parse_args(argv)
    lang = resolve_lang(args.lang, cfg)

    if args.init_config:
        path = init_config()
        print(t("config_created", lang, path=path))
        return 0

    if args.doctor:
        use_color = should_use_color(args.no_color)
        items = diagnose_providers(config=cfg, lang=lang)
        print(render_doctor(detect_environment(), items, CONFIG_PATH, use_color=use_color, lang=lang))
        return 0

    if args.watch is not None:
        interval = max(10, int(args.watch))
        try:
            while True:
                output = _render_once(args, lang)
                if not args.json and sys.stdout.isatty():
                    sys.stdout.write("\033[2J\033[H")
                print(output)
                if not args.json:
                    print("\n" + t("watch_footer", lang, interval=interval))
                sys.stdout.flush()
                time.sleep(interval)
        except KeyboardInterrupt:
            return 0

    print(_render_once(args, lang))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
