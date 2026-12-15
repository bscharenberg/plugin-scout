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
        self.assertIsNone(compat.minimum("<0.30"))      # no floor in it
        self.assertIsNone(compat.minimum(">=0.2; rm"))  # odd text: never filter on it

    def test_needs_newer(self):
        e = _entry(requires_hermes=">=0.24.0")
        self.assertEqual(compat.needs_newer(e, (0, 23, 6)), "0.24.0")
        self.assertIsNone(compat.needs_newer(e, (0, 24, 0)))
        self.assertIsNone(compat.needs_newer(e, None))  # version unknown: keep it


class Ranges(unittest.TestCase):
    """Since Hermes 1.0, catalog ranges often carry a ceiling too. Read them the way Hermes does."""

    def test_reads_every_clause(self):
        self.assertEqual(compat.clauses(">=0.23.0,<0.24.0"), [(">=", (0, 23, 0)), ("<", (0, 24, 0))])
        self.assertEqual(compat.clauses("0.22"), [(">=", (0, 22, 0))])  # a bare version is a floor
        self.assertIsNone(compat.clauses(">=0.2; rm"))
        self.assertIsNone(compat.clauses(""))

    def test_satisfies_matches_hermes(self):
        v1 = (1, 0, 4)
        self.assertTrue(compat.satisfies(">=0.23.0", v1))
        self.assertTrue(compat.satisfies(">=0.21,<2.0", v1))
        self.assertTrue(compat.satisfies("<1.1.0", v1))
        self.assertFalse(compat.satisfies(">=0.23.0,<0.24.0", v1))
        self.assertFalse(compat.satisfies(">=0.21.6,<=1.0.0", v1))
        self.assertTrue(compat.satisfies(">=0.21.6,<=1.0.0", (1, 0, 0)))
        self.assertTrue(compat.satisfies("odd text", v1))   # odd text: never filter on it
        self.assertTrue(compat.satisfies("<0.24", None))    # version unknown: keep it

    def test_unfit_drops_plugins_past_their_ceiling(self):
        entries = [_entry(name="old-only", requires_hermes=">=0.23.0,<0.24.0"),
                   _entry(name="fine", requires_hermes=">=0.21,<2.0"),
                   _entry(name="needs-1", requires_hermes=">=1.0.0")]
        self.assertEqual(compat.unfit(entries, (1, 0, 4), "linux"), {"old-only"})
        self.assertEqual(compat.unfit(entries, (0, 23, 6), "linux"), {"needs-1"})

    def test_too_new_and_needs_newer_do_not_overlap(self):
        e = _entry(requires_hermes=">=0.23.0,<0.24.0")
        self.assertEqual(compat.too_new(e, (1, 0, 4)), ">=0.23.0,<0.24.0")
        self.assertIsNone(compat.needs_newer(e, (1, 0, 4)))
        self.assertEqual(compat.needs_newer(e, (0, 22, 0)), "0.23.0")
        self.assertIsNone(compat.too_new(e, (0, 22, 0)))
        self.assertIsNone(compat.too_new(e, (0, 23, 6)))


class WontLoad(unittest.TestCase):
    def _check(self, installed_range, catalog_range, catalog_sha="b" * 40):
        cat = catalog.validate({"entries": [{"name": "guard", "sha": catalog_sha, "version": "2.0.0",
                                             "requires_hermes": catalog_range, "description": "A guard."}]})
        plugin = {"name": "guard", "catalog_name": "guard", "enabled": True, "version": "1.0.0",
                  "installed_sha": "a" * 40, "requires_hermes": installed_range}
        return [f for f in conflicts.check([plugin], catalog.index(cat), hermes_version=(1, 0, 4))
                if f["kind"] == "hermes"]

    def test_plugin_past_its_ceiling_is_flagged_with_the_update(self):
        found = self._check(">=0.23.0,<0.24.0", ">=0.23.0,<2.0")
        self.assertEqual(len(found), 1)
        self.assertIn("does not load on Hermes 1.0.4", found[0]["title"])
        self.assertIn("hermes plugins update guard", found[0]["todo"][0])
        self.assertGreaterEqual(found[0]["severity"], 2)

    def test_no_fix_in_catalog_suggests_turning_it_off(self):
        found = self._check(">=0.23.0,<0.24.0", ">=0.23.0,<0.24.0", catalog_sha="a" * 40)
        self.assertTrue(any("hermes plugins disable guard" in t for t in found[0]["todo"]))

    def test_plugin_in_range_is_quiet(self):
        self.assertEqual(self._check(">=0.23.0", ">=0.23.0"), [])
        self.assertEqual(self._check("", ">=0.23.0"), [])

    def test_installed_manifest_range_is_read(self):
        import tempfile
        import installed
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "plugin.yaml").write_text('name: guard\nversion: "1.0.0"\nrequires_hermes: ">=0.23.0,<0.24.0"\n')
            self.assertEqual(installed.read_manifest(Path(d))["requires_hermes"], ">=0.23.0,<0.24.0")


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
