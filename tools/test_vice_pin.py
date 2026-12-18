"""Reject moving pins and incompatible VICE source without contacting GitHub."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from vice_pin import ENGINE_ORIGIN, parse_pin, verify_source


SHA = "a" * 40
TREE = "b" * 40
PIN = {"version": 1, "repository": ENGINE_ORIGIN, "revision": SHA}


class ExactPinTests(unittest.TestCase):
    def test_accepted_lock_and_matching_release(self):
        self.assertEqual(parse_pin(json.dumps(PIN), SHA), PIN)

    def test_version_and_repository_are_canonical(self):
        for field, value in (("version", 2), ("version", True),
                             ("repository", "https://github.com/fork/VICE.git")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                parse_pin(json.dumps({**PIN, field: value}))

    def test_rejects_floating_refs_and_abbreviated_shas(self):
        for value in ("main", "release/verified", SHA[:8], SHA.upper(), SHA + "\n", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_pin(json.dumps({**PIN, "revision": value}))

    def test_expected_anchor_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "lock drift"):
            parse_pin(json.dumps(PIN), "c" * 40)
        with self.assertRaisesRegex(ValueError, "anchor"):
            parse_pin(json.dumps(PIN), "main")

    def test_the_checkout_must_be_the_exact_clean_source(self):
        source = Path.cwd().resolve()
        with patch("vice_pin.git", side_effect=[str(source), ENGINE_ORIGIN, SHA, "", TREE]):
            self.assertEqual(verify_source(source, PIN), TREE)
        for root, origin, head, edits, reason in (
            (str(source / "other"), ENGINE_ORIGIN, SHA, "", "root"),
            (str(source), "https://github.com/fork/VICE.git", SHA, "", "origin"),
            (str(source), ENGINE_ORIGIN, "c" * 40, "", "lock"),
            (str(source), ENGINE_ORIGIN, SHA, " M cmake/ViceCompiler.cmake", "edits"),
        ):
            with self.subTest(reason=reason), patch("vice_pin.git", side_effect=[root, origin, head, edits]):
                with self.assertRaisesRegex(ValueError, reason):
                    verify_source(source, PIN)


if __name__ == "__main__":
    unittest.main()
