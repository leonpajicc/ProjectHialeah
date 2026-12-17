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


def full_sha(value):
    return isinstance(value, str) and FULL_SHA.fullmatch(value) is not None


def parse_pin(contents, expected=None):
    data = json.loads(contents)
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("Expected VICE lock schema version 1")
    if data.get("repository") != ENGINE_ORIGIN:
        raise ValueError(f"Expected VICE origin {ENGINE_ORIGIN}")
    revision = data.get("revision")
    if not full_sha(revision):
        raise ValueError("VICE revision must be an exact lowercase 40-character commit SHA")
    if expected is not None:
        if not full_sha(expected):
            raise ValueError("Expected VICE anchor must be an exact lowercase 40-character commit SHA")
        if revision != expected:
            raise ValueError(f"VICE lock drift: locked {revision}, expected {expected}")
    return data


def read_pin(expected=None):
    return parse_pin((ROOT / "vice.lock.json").read_text(encoding="utf-8"), expected)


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect", metavar="SHA", help="Exact externally approved VICE anchor")
    parser.add_argument("--source", type=Path, help="Verify a clean checkout after bootstrap")
    args = parser.parse_args()
    try:
        pin = read_pin(args.expect)
        result = {name: pin[name] for name in ("repository", "revision")}
        if args.source is not None:
            result["source_tree"] = verify_source(args.source, pin)
        print(json.dumps(result, sort_keys=True))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
