"""Unit and CLI integration tests for ai-quota."""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_quota.cli import main as cli_main
from ai_quota.config import get_cached_provider, save_provider_cache
from ai_quota.formatting import display_width, format_countdown, format_local_reset, pad_display
from ai_quota.i18n import localize_window_label, normalize_lang, resolve_lang
from ai_quota.models import ProviderQuota, QuotaWindow
from ai_quota.providers.claude import fetch_claude_quota, parse_claude_usage
from ai_quota.providers.common import HttpRequestError
from ai_quota.providers.gemini import _parse_gemini_cred_blob, parse_agy_usage_output, parse_gemini_usage
from ai_quota.providers.gpt import extract_account_id_from_jwt, parse_gpt_usage


def _make_jwt(payload_dict: dict) -> str:
    header = base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b"=").decode("ascii")
    payload = base64.urlsafe_b64encode(json.dumps(payload_dict).encode("utf-8")).rstrip(b"=").decode("ascii")
    return f"{header}.{payload}.sig"


class TestClaudeParserAndCache(unittest.TestCase):
    def test_parse_claude_usage_normal_and_clamping(self) -> None:
        raw = {
            "five_hour": {"utilization": 37.0, "resets_at": "2026-12-05T10:00:00+00:00"},
            "seven_day": {"utilization": 120.5, "resets_at": "2026-12-10T05:00:00+00:00"},
            "seven_day_opus": None,
            "seven_day_sonnet": {"utilization": -5.0, "resets_at": "2026-12-10T05:00:00+00:00"},
        }
        q = parse_claude_usage(raw, auth_source="test", plan_hint="Max", lang="zh-TW")
        self.assertEqual(q.provider, "claude")
        self.assertEqual(q.plan, "Max")
        self.assertIsNotNone(q.five_hour)
        self.assertEqual(q.five_hour.remaining_percent, 63.0)
        self.assertEqual(q.five_hour.used_percent, 37.0)
        self.assertEqual(q.weekly.remaining_percent, 0.0)
        self.assertEqual(len(q.extra_windows), 1)
        self.assertEqual(q.extra_windows[0].label, "一週 (Sonnet)")
        self.assertEqual(q.extra_windows[0].remaining_percent, 100.0)

    def test_cache_save_load_and_429_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / "cache.json"
            seeded = ProviderQuota(
                provider="claude",
                display_name="Claude",
                status="ok",
                fetched_at="2026-12-05T04:00:00+00:00",
                plan="Pro",
                five_hour=QuotaWindow(
                    label="5小時",
                    remaining_percent=55.0,
                    used_percent=45.0,
                    reset_at="2026-12-05T09:00:00+00:00",
                    window_seconds=18000,
                ),
            )
            save_provider_cache("claude", seeded, cache_path=cache_file)

            loaded_fresh = get_cached_provider("claude", max_age_seconds=3600, cache_path=cache_file)
            self.assertIsNotNone(loaded_fresh)
            self.assertEqual(loaded_fresh.five_hour.remaining_percent, 55.0)

            with mock.patch(
                "ai_quota.providers.claude.discover_claude_credentials",
                return_value=("tok-123", "env:TEST", "Pro"),
            ), mock.patch(
                "ai_quota.providers.claude.http_json_request",
                side_effect=HttpRequestError("HTTP 429: Too Many Requests", status_code=429),
            ):
                res = fetch_claude_quota(config={"timeout_seconds": 5}, cache_path=cache_file)
                self.assertEqual(res.status, "cached")
                self.assertEqual(res.five_hour.remaining_percent, 55.0)
                self.assertIn("429", res.error or "")


class TestGptParserAndJwt(unittest.TestCase):
    def test_extract_account_id_from_jwt(self) -> None:
        token = _make_jwt({"https://api.openai.com/auth": {"chatgpt_account_id": "acct_abc123"}})
        self.assertEqual(extract_account_id_from_jwt(token), "acct_abc123")
        self.assertIsNone(extract_account_id_from_jwt("not-a-jwt"))

    def test_parse_gpt_usage_standard_and_swapped_windows(self) -> None:
        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        raw = {
            "plan_type": "plus",
            "rate_limit": {
                # Swapped: primary is 7 days, secondary is 5 hours
                "primary_window": {
                    "used_percent": 40,
                    "limit_window_seconds": 604800,
                    "reset_after_seconds": 86400,
                },
                "secondary_window": {
                    "used_percent": 15,
                    "limit_window_seconds": 18000,
                    "reset_at": int((now + timedelta(hours=3)).timestamp()),
                },
            },
        }
        q = parse_gpt_usage(raw, now=now, auth_source="test", lang="zh-TW")
        self.assertEqual(q.plan, "Plus")
        self.assertEqual(q.five_hour.label, "5小時")
        self.assertEqual(q.five_hour.remaining_percent, 85.0)
        self.assertEqual(q.weekly.label, "一週")
        self.assertEqual(q.weekly.remaining_percent, 60.0)
        self.assertIn("2026-12-06T05:00:00", q.weekly.reset_at)
        self.assertIn("2026-12-05T08:00:00", q.five_hour.reset_at)


class TestGeminiParser(unittest.TestCase):
    def test_parse_gemini_pro_vs_flash_and_weekly_classification(self) -> None:
        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        raw = {
            "buckets": [
                {
                    "modelId": "gemini-2.5-flash",
                    "remainingFraction": 0.95,
                    "resetTime": (now + timedelta(hours=4)).isoformat(),
                    "tokenType": "REQUESTS",
                },
                {
                    "modelId": "gemini-2.5-pro",
                    "remainingFraction": 0.72,
                    "resetTime": (now + timedelta(hours=3)).isoformat(),
                    "tokenType": "REQUESTS",
                },
                {
                    "modelId": "gemini-2.5-pro",
                    "remainingFraction": 0.64,
                    "resetTime": (now + timedelta(days=4)).isoformat(),
                    "tokenType": "TOKENS",
                },
            ]
        }
        q = parse_gemini_usage(raw, now=now, plan="AI Pro", auth_source="test", lang="zh-TW")
        self.assertEqual(q.plan, "AI Pro")
        self.assertIsNotNone(q.five_hour)
        self.assertEqual(q.five_hour.label, "5小時")
        self.assertEqual(q.five_hour.remaining_percent, 72.0)
        self.assertIsNotNone(q.weekly)
        self.assertEqual(q.weekly.label, "一週")
        self.assertEqual(q.weekly.remaining_percent, 64.0)
        self.assertEqual(len(q.extra_windows), 2)

    def test_parse_gemini_missing_weekly_returns_none(self) -> None:
        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        raw = {
            "buckets": [
                {
                    "modelId": "gemini-2.5-pro",
                    "remainingFraction": 0.50,
                    "resetTime": (now + timedelta(hours=18)).isoformat(),
                    "tokenType": "REQUESTS",
                }
            ]
        }
        q = parse_gemini_usage(raw, now=now, lang="zh-TW")
        self.assertIsNotNone(q.five_hour)
        self.assertEqual(q.five_hour.label, "24小時")
        self.assertEqual(q.five_hour.remaining_percent, 50.0)
        self.assertIsNone(q.weekly)

    def test_parse_gemini_cred_blob_flat_and_nested(self) -> None:
        flat = json.dumps(
            {
                "access_token": "ya29.flat",
                "refresh_token": "1//flat",
                "client_id": "cid-1",
                "client_secret": "csec-1",
                "project_id": "proj-1",
                "expiry_date": 1790000000000,
            }
        )
        tok, ref, cid, csec, proj, exp = _parse_gemini_cred_blob(flat)
        self.assertEqual(tok, "ya29.flat")
        self.assertEqual(ref, "1//flat")
        self.assertEqual(cid, "cid-1")
        self.assertEqual(csec, "csec-1")
        self.assertEqual(proj, "proj-1")
        self.assertEqual(exp, 1790000000000)

        nested = json.dumps(
            {
                "serverName": "main-account",
                "token": {
                    "accessToken": "ya29.nested",
                    "refreshToken": "1//nested",
                    "expiresAt": 1790000123456,
                },
            }
        )
        tok2, ref2, _, _, _, exp2 = _parse_gemini_cred_blob(nested)
        self.assertEqual(tok2, "ya29.nested")
        self.assertEqual(ref2, "1//nested")
        self.assertEqual(exp2, 1790000123456)

    def test_parse_gemini_empty_buckets_sets_informative_error(self) -> None:
        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        q = parse_gemini_usage({"buckets": []}, now=now)
        self.assertEqual(q.status, "ok")
        self.assertIsNone(q.five_hour)
        self.assertIsNone(q.weekly)
        self.assertIn("buckets", q.error or "")

    def test_parse_agy_structured_quotas_prefers_gemini_pool(self) -> None:
        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        payload = {
            "plan": "Google AI Pro",
            "quotas": [
                {
                    "model_group": "Gemini Primary",
                    "window": "5-hour",
                    "remaining_percentage": 68.5,
                    "resets_at": "2026-12-05T09:12:00Z",
                },
                {
                    "model_group": "Gemini Weekly Pool",
                    "window": "weekly",
                    "remaining_percentage": 52.0,
                    "resets_at": "2026-12-10T23:00:00Z",
                },
                {
                    "model_group": "Claude / GPT Shared Pool",
                    "window": "weekly",
                    "remaining_percentage": 90.0,
                    "resets_at": "2026-12-10T08:30:00Z",
                },
            ],
        }
        q = parse_agy_usage_output(json.dumps(payload), now=now)
        self.assertEqual(q.status, "ok")
        self.assertEqual(q.plan, "Google AI Pro")
        self.assertEqual(q.five_hour.remaining_percent, 68.5)
        self.assertEqual(q.weekly.remaining_percent, 52.0)
        self.assertEqual(len(q.extra_windows), 3)

    def test_parse_agy_envelope_embedded_json_and_text_fallback(self) -> None:
        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        embedded_envelope = {
            "status": "SUCCESS",
            "response": "```json\n"
            + json.dumps(
                {
                    "plan": "Google AI Ultra",
                    "quotas": [
                        {
                            "model_group": "Gemini Pro",
                            "window": "5-hour",
                            "consumed_percentage": 25.0,
                            "reset_countdown": "4h 12m",
                        }
                    ],
                }
            )
            + "\n```",
        }
        q1 = parse_agy_usage_output(json.dumps(embedded_envelope), now=now)
        self.assertEqual(q1.status, "ok")
        self.assertEqual(q1.plan, "Google AI Ultra")
        self.assertEqual(q1.five_hour.remaining_percent, 75.0)
        self.assertIn("2026-12-05T09:12:00", q1.five_hour.reset_at)

        text_envelope = {
            "status": "SUCCESS",
            "response": "Plan: Google AI Pro\n5-hour: 68% remaining (resets in 4h 12m)\nWeekly: 52% remaining (resets in 5d 18h)",
        }
        q2 = parse_agy_usage_output(json.dumps(text_envelope), now=now)
        self.assertEqual(q2.status, "ok")
        self.assertEqual(q2.plan, "Google AI Pro")
        self.assertEqual(q2.five_hour.remaining_percent, 68.0)
        self.assertEqual(q2.weekly.remaining_percent, 52.0)
        self.assertIn("2026-12-05T09:12:00", q2.five_hour.reset_at)
        self.assertIn("2026-12-10T23:00:00", q2.weekly.reset_at)

    def test_parse_agy_error_envelope(self) -> None:
        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        err_env = {"status": "ERROR", "error": "Not authenticated"}
        q = parse_agy_usage_output(json.dumps(err_env), now=now)
        self.assertEqual(q.status, "error")
        self.assertIn("Not authenticated", q.error or "")

    def test_parse_agy_command_data_groups_real_format(self) -> None:
        now = datetime(2026, 12, 5, 5, 30, 0, tzinfo=timezone.utc)
        real_envelope = {
            "status": "SUCCESS",
            "response": (
                "Gemini Models\tWeekly Limit Remaining\t45%\t2026-12-11T05:02:34Z\n"
                "Gemini Models\tFive Hour Limit Remaining\t54%\t2026-12-05T07:29:47Z\n"
            ),
            "command": {
                "name": "usage",
                "data": {
                    "groups": [
                        {
                            "name": "Gemini Models",
                            "buckets": [
                                {
                                    "id": "gemini-weekly",
                                    "name": "Weekly Limit Remaining",
                                    "window": "weekly",
                                    "remaining_fraction": 0.45249173045158386,
                                    "reset_time": "2026-12-11T05:02:34Z",
                                },
                                {
                                    "id": "gemini-5h",
                                    "name": "Five Hour Limit Remaining",
                                    "window": "5h",
                                    "remaining_fraction": 0.5382421612739563,
                                    "reset_time": "2026-12-05T07:29:47Z",
                                },
                            ],
                        },
                        {
                            "name": "Claude and GPT models",
                            "buckets": [
                                {
                                    "id": "3p-weekly",
                                    "name": "Weekly Limit Remaining",
                                    "window": "weekly",
                                    "remaining_fraction": 0.5,
                                    "reset_time": "2026-12-11T13:36:23Z",
                                },
                                {
                                    "id": "3p-5h",
                                    "name": "Five Hour Limit Remaining",
                                    "window": "5h",
                                    "remaining_fraction": 1,
                                    "reset_time": "1970-01-01T00:00:00Z",
                                },
                            ],
                        },
                    ]
                },
            },
        }
        q = parse_agy_usage_output(json.dumps(real_envelope), now=now, lang="zh-TW")
        self.assertEqual(q.status, "ok")
        self.assertEqual(q.five_hour.remaining_percent, 53.8)
        self.assertEqual(q.five_hour.reset_at, "2026-12-05T07:29:47+00:00")
        self.assertEqual(q.weekly.remaining_percent, 45.2)
        self.assertEqual(q.weekly.reset_at, "2026-12-11T05:02:34+00:00")
        self.assertEqual(len(q.extra_windows), 2)
        extra_5h = [w for w in q.extra_windows if "5小時" in w.label][0]
        self.assertEqual(extra_5h.remaining_percent, 100.0)
        self.assertIsNone(extra_5h.reset_at)

        q_text = parse_agy_usage_output(real_envelope["response"], now=now)
        self.assertEqual(q_text.status, "ok")
        self.assertEqual(q_text.five_hour.remaining_percent, 54.0)
        self.assertEqual(q_text.five_hour.reset_at, "2026-12-05T07:29:47+00:00")
        self.assertEqual(q_text.weekly.remaining_percent, 45.0)


class TestFormattingAndCli(unittest.TestCase):
    def test_cjk_width_and_countdown(self) -> None:
        self.assertEqual(display_width("5小時"), 5)
        self.assertEqual(display_width("一週"), 4)
        padded = pad_display("一週", 8)
        self.assertEqual(display_width(padded), 8)

        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(format_countdown((now + timedelta(hours=2, minutes=15)).isoformat(), now, lang="zh-TW"), "2小時15分後")
        self.assertEqual(format_countdown((now + timedelta(days=3, hours=4)).isoformat(), now, lang="zh-TW"), "3天4小時後")
        self.assertEqual(format_countdown((now + timedelta(seconds=30)).isoformat(), now, lang="zh-TW"), "即將重置")

        self.assertEqual(format_countdown((now + timedelta(hours=2, minutes=15)).isoformat(), now, lang="en"), "2h 15m")
        self.assertEqual(format_countdown((now + timedelta(days=3, hours=4)).isoformat(), now, lang="zh-CN"), "3天4小时后")
        self.assertEqual(format_countdown((now + timedelta(hours=2, minutes=15)).isoformat(), now, lang="ja"), "2時間15分後")

    def test_i18n_normalization_resolution_and_cli_languages(self) -> None:
        self.assertEqual(normalize_lang("en_US.UTF-8"), "en")
        self.assertEqual(normalize_lang("zh_TW"), "zh-TW")
        self.assertEqual(normalize_lang("zh-Hant-HK"), "zh-TW")
        self.assertEqual(normalize_lang("zh_CN"), "zh-CN")
        self.assertEqual(normalize_lang("ja_JP.UTF-8"), "ja")
        self.assertIsNone(normalize_lang("auto"))

        with mock.patch.dict(os.environ, {"AI_QUOTA_LANG": "ja"}, clear=False):
            self.assertEqual(resolve_lang(None, {"language": "en"}), "ja")
            self.assertEqual(resolve_lang("zh-CN", {"language": "en"}), "zh-CN")

        self.assertEqual(localize_window_label("5小時", "en"), "5-Hour")
        self.assertEqual(localize_window_label("一週", "zh-CN"), "一周")
        self.assertEqual(localize_window_label("一週 (Sonnet)", "ja"), "週間 (Sonnet)")

        now = datetime(2026, 12, 5, 5, 0, 0, tzinfo=timezone.utc)
        tomorrow_str = format_local_reset((now + timedelta(days=1)).isoformat(), now=now, lang="en")
        self.assertTrue(tomorrow_str.startswith("Tomorrow ") or ":" in tomorrow_str)

        for lang_code, expected in (
            ("en", "AI Subscription Quota"),
            ("zh-TW", "AI 訂閱用量監控"),
            ("zh-CN", "AI 订阅用量监控"),
            ("ja", "AI サブスク残量モニター"),
        ):
            buf_lang = io.StringIO()
            with redirect_stdout(buf_lang):
                rc_lang = cli_main(["--demo", "--lang", lang_code, "--no-color"])
            self.assertEqual(rc_lang, 0)
            self.assertIn(expected, buf_lang.getvalue())

        buf_json_en = io.StringIO()
        with redirect_stdout(buf_json_en):
            rc_je = cli_main(["--demo", "--json", "--lang", "en"])
        self.assertEqual(rc_je, 0)
        parsed = json.loads(buf_json_en.getvalue())
        self.assertEqual(parsed["language"], "en")
        self.assertEqual(parsed["providers"][0]["five_hour"]["label"], "5-Hour")

    def test_cli_demo_json_oneline_doctor(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["--demo", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["providers"]), 3)
        self.assertEqual([p["provider"] for p in data["providers"]], ["claude", "gpt", "gemini"])

        buf_one = io.StringIO()
        with redirect_stdout(buf_one):
            rc_one = cli_main(["--demo", "--oneline", "--no-color"])
        self.assertEqual(rc_one, 0)
        self.assertIn("Claude:", buf_one.getvalue())
        self.assertIn("GPT:", buf_one.getvalue())
        self.assertIn("Gemini:", buf_one.getvalue())

        buf_doc = io.StringIO()
        with redirect_stdout(buf_doc):
            rc_doc = cli_main(["--doctor", "--no-color"])
        self.assertEqual(rc_doc, 0)
        self.assertIn("Claude", buf_doc.getvalue())
        self.assertIn("GPT", buf_doc.getvalue())
        self.assertIn("Gemini", buf_doc.getvalue())


if __name__ == "__main__":
    unittest.main()
