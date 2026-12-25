#!/usr/bin/env python3
"""Validate Hialeah's immutable VICE engine pin and, optionally, a checkout."""

import argparse
import json
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
ENGINE_ORIGIN = "https://github.com/Pajic-LLC/VICE.git"
FULL_SHA = re.compile(r"[0-9a-f]{40}")


ENGINE_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
def verify_validated_channel(lock, channel):
    """Only the exact approved SHA and optional matching release version may promote."""
    schema = channel.get("version") if isinstance(channel, dict) else None
    if type(schema) is not int or schema not in (1, 2):
        raise ValueError("Expected VICE validated channel version 1 or 2")
    approved = channel.get("revision")
    if not isinstance(approved, str) or re.fullmatch(r"[0-9a-f]{40}", approved) is None:
        raise ValueError("VICE validated channel does not contain an approved exact SHA")
    if lock.get("revision") != approved:
        raise ValueError(f"VICE lock drift: {lock.get('revision')} does not match {approved}")
    if schema == 1 and ("engine_version" in lock or "engine_version" in channel):
        raise ValueError("Legacy VICE channel cannot validate a versioned engine lock")
    if schema == 2:
        version = channel.get("engine_version")
        if not isinstance(version, str) or ENGINE_VERSION.fullmatch(version) is None:
            raise ValueError("VICE v2 channel requires a canonical X.Y.Z engine version")
        if lock.get("engine_version") != version:
            raise ValueError(f"VICE engine version drift: expected {version}")
    return approved



def full_sha(value):
    return isinstance(value, str) and FULL_SHA.fullmatch(value) is not None



def strict_json(contents):
    def ordered(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise ValueError("Duplicate VICE lock/channel field")
            data[key] = value
        return data
    def nonfinite(_):
        raise ValueError("Nonfinite VICE lock/channel field")
    return json.loads(contents, object_pairs_hook=ordered, parse_constant=nonfinite)

def parse_pin(contents, expected=None, expected_version=None):
    data = strict_json(contents)
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("Expected VICE lock schema version 1")
    if data.get("repository") != ENGINE_ORIGIN:
        raise ValueError(f"Expected VICE origin {ENGINE_ORIGIN}")
    revision = data.get("revision")
    if not full_sha(revision):
        raise ValueError("VICE revision must be an exact lowercase 40-character commit SHA")
    version = data.get("engine_version")
    if "engine_version" in data and (not isinstance(version, str) or ENGINE_VERSION.fullmatch(version) is None):
        raise ValueError("VICE engine_version must be canonical X.Y.Z")
    if expected is not None:
        if not full_sha(expected):
            raise ValueError("Expected VICE anchor must be an exact lowercase 40-character commit SHA")
        if revision != expected:
            raise ValueError(f"VICE lock drift: locked {revision}, expected {expected}")
    if expected_version is not None:
        if not isinstance(expected_version, str) or ENGINE_VERSION.fullmatch(expected_version) is None:
            raise ValueError('Invalid expected engine version')
        if version != expected_version:
            raise ValueError(f'VICE engine version drift: locked {version}, expected {expected_version}')
    return data


def read_pin(expected=None, expected_version=None):
    return parse_pin((ROOT / "vice.lock.json").read_text(encoding="utf-8"), expected, expected_version)


def git(source, *args):
    return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()


def verify_source(source, pin):
    source = source.resolve(strict=True)
    if Path(git(source, "rev-parse", "--show-toplevel")).resolve() != source:
        raise ValueError("VICE source must be the root of the engine checkout")
    if git(source, "remote", "get-url", "origin") != pin["repository"]:
        raise ValueError("VICE checkout origin does not match the lock")
    revision = git(source, "rev-parse", "--verify", "HEAD^{commit}")
    if revision != pin["revision"]:
        raise ValueError(f"VICE checkout does not match the lock: {revision} != {pin['revision']}")
    if git(source, "status", "--porcelain"):
        raise ValueError("VICE checkout has local edits; exact source cannot be verified")
    return git(source, "rev-parse", "--verify", "HEAD^{tree}")


def verify_current_channel(source, pin):
    # The exact local clean candidate must match the canonical upstream source
    # before consulting its freshly fetched stable release pointer. This never
    # replaces the tested source checkout.
    verify_source(source, pin)
    subprocess.run(["git", "-C", str(source), "fetch", "--no-tags", "origin",
                    "+refs/heads/main:refs/remotes/origin/main"], check=True)
    main_head = git(source, "rev-parse", "--verify", "refs/remotes/origin/main^{commit}")
    if not full_sha(main_head):
        raise ValueError("Canonical VICE main no longer resolves to a full commit")
    if subprocess.run(["git", "-C", str(source), "merge-base", "--is-ancestor",
                       pin["revision"], main_head]).returncode:
        raise ValueError("VICE lock is not published on canonical main")
    channel = strict_json(git(source, "show", f"{main_head}:release/validated-engine.json"))
    verify_validated_channel(pin, channel)
    result = {"vice_main": main_head}
    if channel["version"] == 2:
        result["engine_version"] = channel["engine_version"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect", metavar="SHA", help="Exact externally approved VICE anchor")
    parser.add_argument("--source", type=Path, help="Verify a clean checkout after bootstrap")
    parser.add_argument("--expect-engine-version", metavar="X.Y.Z", help="Exact approved engine version")
    parser.add_argument("--verify-validated", action="store_true",
                        help="Verify the exact clean --source checkout against the latest canonical validated engine")
    args = parser.parse_args()
    try:
        if args.verify_validated and args.source is None:
            parser.error('--verify-validated requires --source')
        pin = read_pin(args.expect, args.expect_engine_version)
        result = {name: pin[name] for name in ("repository", "revision")}
        if "engine_version" in pin:
            result["engine_version"] = pin["engine_version"]
        if args.verify_validated:
            result.update(verify_current_channel(args.source, pin))
        if args.source is not None:
            result["source_tree"] = verify_source(args.source, pin)
        print(json.dumps(result, sort_keys=True))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
