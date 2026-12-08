"""Picks that would not install here are left out: too new for this Hermes, or built for another system."""

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import catalog  # noqa: E402
import compat  # noqa: E402
import conflicts  # noqa: E402
import sanitize  # noqa: E402


def _entry(**kw):
    base = {"name": "demo", "description": "A demo.", "sha": "a" * 40}
    base.update(kw)
    return sanitize.catalog_entry(base)


class Versions(unittest.TestCase):
    def test_reads_release_and_canary_versions(self):
        self.assertEqual(compat.version_tuple("0.23.6"), (0, 23, 6))
        self.assertEqual(compat.version_tuple("v0.23.6+canary.20261204T064749Z"), (0, 23, 6))
        self.assertEqual(compat.version_tuple("0.24"), (0, 24, 0))
        self.assertIsNone(compat.version_tuple("canary"))

    def test_reads_only_minimum_requirements(self):
        self.assertEqual(compat.minimum(">=0.23.4"), (0, 23, 4))
        self.assertEqual(compat.minimum(">=0.21"), (0, 21, 0))
        self.assertIsNone(compat.minimum("<0.30"))      # not a minimum: never filter on it
        self.assertIsNone(compat.minimum(">=0.2; rm"))  # odd text: never filter on it

    def test_needs_newer(self):
        e = _entry(requires_hermes=">=0.24.0")
        self.assertEqual(compat.needs_newer(e, (0, 23, 6)), "0.24.0")
        self.assertIsNone(compat.needs_newer(e, (0, 24, 0)))
        self.assertIsNone(compat.needs_newer(e, None))  # version unknown: keep it


class Platforms(unittest.TestCase):
    def test_catalog_keeps_clean_platform_names(self):
        e = _entry(platforms=["macOS", "linux", "linux", "bad name", 7, "x" * 40])
        self.assertEqual(e["platforms"], ["macos", "linux"])
        self.assertEqual(_entry(platforms="linux")["platforms"], [])

    def test_unfit_drops_other_systems_and_newer_hermes(self):
        entries = [_entry(name="mac-only", platforms=["macos"]), _entry(name="anywhere"),
                   _entry(name="needs-new", requires_hermes=">=0.30.0"),
                   _entry(name="linux-ok", platforms=["linux", "windows"])]
        self.assertEqual(compat.unfit(entries, (0, 23, 6), "linux"), {"mac-only", "needs-new"})
        self.assertEqual(compat.unfit(entries), set())  # nothing known: nothing dropped

    def test_this_os_names_match_the_catalog(self):
        self.assertIn(compat.this_os(), {"linux", "macos", "windows", None})


class UpdateWaitsOnHermes(unittest.TestCase):
    def test_update_that_needs_newer_hermes_says_so(self):
        entry = catalog.validate({"entries": [{"name": "guard", "sha": "b" * 40, "version": "2.0.0",
                                               "requires_hermes": ">=0.24.0", "description": "A guard."}]})
        idx = catalog.index(entry)
        plugin = {"name": "guard", "catalog_name": "guard", "enabled": True, "version": "1.0.0",
                  "installed_sha": "a" * 40}
        found = [f for f in conflicts.check([plugin], idx, hermes_version=(0, 23, 6)) if f["kind"] == "update"]
        self.assertIn("waits on Hermes 0.24.0", found[0]["title"])
        self.assertIn("Update Hermes: hermes update", found[0]["todo"])
        plain = [f for f in conflicts.check([plugin], idx, hermes_version=(0, 24, 1)) if f["kind"] == "update"]
        self.assertIn("Update available", plain[0]["title"])
        ahead = dict(plugin, version="3.0.0")
        mine = [f for f in conflicts.check([ahead], idx, hermes_version=(0, 23, 6)) if f["kind"] == "update"]
        self.assertIn("newer than the catalog", mine[0]["title"])


if __name__ == "__main__":
    unittest.main()
