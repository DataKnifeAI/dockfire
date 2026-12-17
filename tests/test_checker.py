"""Unit tests for DockFire checker helpers (no network)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checker"))

import checker  # noqa: E402


class RankTests(unittest.TestCase):
    def test_worst_picks_bad_over_warn(self) -> None:
        self.assertEqual(checker._worst(["ok", "warn", "bad"]), "bad")

    def test_worst_empty_is_unknown(self) -> None:
        self.assertEqual(checker._worst([]), "unknown")

    def test_rank_unknown_for_unrecognized(self) -> None:
        self.assertEqual(checker._rank("mystery"), 1)


class FormatTests(unittest.TestCase):
    def test_fmt_kw_none_is_em_dash(self) -> None:
        self.assertEqual(checker._fmt_kw(None), "—")

    def test_fmt_kw_divides_watts(self) -> None:
        self.assertEqual(checker._fmt_kw(2500), "2.50 kW")


class EnphaseParseTests(unittest.TestCase):
    def test_prefers_inverters_wNow(self) -> None:
        data = {
            "production": [
                {"type": "eim", "wNow": 10},
                {"type": "inverters", "wNow": 42},
            ]
        }
        self.assertEqual(checker._parse_enphase_local_watts(data), 42)

    def test_falls_back_to_wattsNow(self) -> None:
        self.assertEqual(checker._parse_enphase_local_watts({"wattsNow": 7}), 7)


class CookieTests(unittest.TestCase):
    def test_parse_auth_cookie(self) -> None:
        raw = "AuthCookie=abc123; Path=/; HttpOnly"
        self.assertEqual(checker._parse_auth_cookie(raw), "abc123")

    def test_parse_auth_cookie_missing(self) -> None:
        self.assertIsNone(checker._parse_auth_cookie("session=nope"))


class EnvFileTests(unittest.TestCase):
    def test_load_env_file_does_not_override(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "energy.env"
            path.write_text("TESLA_HOST=from-file\n# comment\nEMPTY=\n")
            with patch.dict("os.environ", {"TESLA_HOST": "already"}, clear=False):
                checker._load_env_file(path)
                self.assertEqual(checker._env("TESLA_HOST"), "already")


class ServicesOverlayTests(unittest.TestCase):
    def test_local_overlay_replaces_and_appends(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "services.json"
            local = Path(tmp) / "services.local.json"
            base.write_text(
                json.dumps(
                    {
                        "services": [
                            {"name": "Plex", "check": {"host": "public", "port": 443}},
                            {"name": "Keep", "check": {"host": "keep", "port": 80}},
                        ]
                    }
                )
            )
            local.write_text(
                json.dumps(
                    {
                        "services": [
                            {"name": "Plex", "check": {"host": "lan", "port": 32400}},
                            {"name": "Printer", "check": {"host": "printer", "port": 80}},
                        ]
                    }
                )
            )
            with patch.object(checker, "SERVICES_PATH", base), patch.object(
                checker, "SERVICES_LOCAL_PATH", local
            ):
                loaded = checker.load_services()
            names = [s["name"] for s in loaded]
            self.assertEqual(names, ["Plex", "Keep", "Printer"])
            plex = next(s for s in loaded if s["name"] == "Plex")
            self.assertEqual(plex["check"]["host"], "lan")


class CatalogJsonTests(unittest.TestCase):
    def test_site_json_parses_and_services_have_checks(self) -> None:
        site = ROOT / "site"
        catalog = json.loads((site / "catalog.json").read_text())
        services = json.loads((site / "services.json").read_text())
        self.assertTrue(catalog["sections"])
        self.assertTrue(services["services"])
        for svc in services["services"]:
            self.assertTrue(svc["name"])
            self.assertIn("host", svc["check"])
            self.assertIn("port", svc["check"])


if __name__ == "__main__":
    unittest.main()
