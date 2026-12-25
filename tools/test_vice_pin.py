"""Reject moving pins and incompatible VICE source without contacting GitHub."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from vice_pin import ENGINE_ORIGIN, parse_pin, verify_source, verify_validated_channel, verify_current_channel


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

    def test_reject_duplicate_and_nonfinite_lock_fields(self):
        for invalid in ('{"version":1,"version":1}','{"version":1,"status":NaN}'):
            with self.assertRaises(ValueError):parse_pin(invalid)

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


    def test_validated_release_target(self):
        sha = "a" * 40
        lock = {"revision": sha, "engine_version": "0.7.2"}
        legacy = {"version": 1, "revision": sha}
        current = {"version": 2, "revision": sha, "engine_version": "0.7.2"}
        self.assertEqual(verify_validated_channel({"revision": sha}, legacy), sha)
        with self.assertRaisesRegex(ValueError, "Legacy"):
            verify_validated_channel(lock, legacy)
        with self.assertRaisesRegex(ValueError, "Legacy"):
            verify_validated_channel({"revision": sha}, {**legacy, "engine_version": "0.7.2"})
        self.assertEqual(verify_validated_channel(lock, current), sha)
        for channel in ({"version": 1, "revision": None}, {**current, "version": 3},
                        {**current, "version": True}, {**current, "revision": "main"},
                        {**current, "engine_version": None}, {**current, "engine_version": "0.07.2"},
                        {**current, "engine_version": "v0.7.2"}):
            with self.subTest(channel=channel), self.assertRaises(ValueError):
                verify_validated_channel(lock, channel)
        for drifted in ({"revision": sha}, {**lock, "revision": "b" * 40},
                        {**lock, "engine_version": "0.7.1"}):
            with self.subTest(lock=drifted), self.assertRaisesRegex(ValueError, "drift"):
                verify_validated_channel(drifted, current)


    def test_candidate_version_must_match_when_explicit(self):
        self.assertEqual(parse_pin(json.dumps({**PIN,"engine_version":"0.7.2"}), SHA, "0.7.2")["engine_version"], "0.7.2")
        for v in ("0.7.2", "invalid", "00.7.2"):
            with self.subTest(v=v), self.assertRaises(ValueError):
                parse_pin(json.dumps(PIN), SHA, v)
        with self.assertRaisesRegex(ValueError,"version drift"):
            parse_pin(json.dumps({**PIN,"engine_version":"0.7.1"}), SHA, "0.7.2")
        for invalid in (True,None,"0.07.2","v0.7.2","0.7.2-beta"):
            with self.subTest(v=invalid), self.assertRaises(ValueError):
                parse_pin(json.dumps({**PIN,"engine_version":invalid}))

    def test_canonical_channel_is_fetched_and_ancestry_checked(self):
        source = Path.cwd().resolve()
        versioned = {**PIN,"engine_version":"0.7.2"}
        canonical = "c"*40
        release = {"version":2,"revision":SHA,"engine_version":"0.7.2"}
        with patch("vice_pin.verify_source") as clean, patch("vice_pin.git",side_effect=[canonical,json.dumps(release)]) as git, patch("vice_pin.subprocess.run") as run:
            run.return_value.returncode=0
            self.assertEqual(verify_current_channel(source,versioned),{"vice_main":canonical,"engine_version":"0.7.2"})
            clean.assert_called_once_with(source,versioned)
            self.assertIn("+refs/heads/main:refs/remotes/origin/main",run.call_args_list[0].args[0])
            self.assertEqual(run.call_args_list[1].args[0][-3:],["--is-ancestor",SHA,canonical])
            self.assertEqual(git.call_args_list[-1].args[-1],f"{canonical}:release/validated-engine.json")
        with patch("vice_pin.verify_source"), patch("vice_pin.git",return_value=canonical), patch("vice_pin.subprocess.run") as run:
            run.return_value.returncode=1
            with self.assertRaisesRegex(ValueError,"not published"):
                verify_current_channel(source,versioned)


if __name__ == "__main__":
    unittest.main()
