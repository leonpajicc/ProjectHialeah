#!/usr/bin/env python3
"""Keep an unreleased game on the latest VICE main SHA, and a released game on the validated pin.

Default mode is read-only and is used by CI. --apply is an explicit, local
lockfile update command. It never builds the game or claims native compatibility.
"""

import argparse
import json
from pathlib import Path
import re
import sys
import subprocess
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "vice.lock.json"
ENGINE_URL = "https://github.com/Pajic-LLC/VICE.git"
CHANNEL_URL = "https://raw.githubusercontent.com/Pajic-LLC/VICE/main/release/validated-engine.json"
MAIN_REF = "refs/heads/main"
FULL_SHA = re.compile(r"[0-9a-f]{40}")
SEMVER = re.compile(r"(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)")
UNRELEASED_CHANNEL = "main"
RELEASED_CHANNEL = "validated"


class PinError(ValueError):
    """Invalid or stale VICE pin/channel."""


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PinError(f"cannot read {path.name}: {error}") from error


def fetch_channel():
    request = Request(
        CHANNEL_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Pajic-Game-Engine-Pin-Guard",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read(256_000).decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise PinError(f"cannot read the canonical VICE validated release channel: {error}") from error


def fetch_main_revision():
    try:
        result = subprocess.run(
            ["git", "ls-remote", ENGINE_URL, MAIN_REF],
            check=True, capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise PinError(f"cannot read canonical VICE main: {error}") from error
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if len(lines) != 1:
        raise PinError("canonical VICE main did not resolve to a single commit")
    revision = lines[0].split()[0]
    if FULL_SHA.fullmatch(revision) is None:
        raise PinError("canonical VICE main is not a full 40-character SHA")
    return revision


def validate_channel(channel):
    if not isinstance(channel, dict):
        raise PinError("VICE validated channel must be a JSON object")
    schema = channel.get("version")
    if type(schema) is not int or schema not in (1, 2):
        raise PinError("unsupported VICE validated channel schema")
    expected = {"version", "revision", "engine_run_id", "consumers"}
    if schema == 2:
        expected.add("engine_version")
    if set(channel) != expected:
        raise PinError("VICE validated channel has an unexpected schema")
    revision = channel["revision"]
    if revision is None:
        if channel["engine_run_id"] is not None or channel["consumers"] != {}:
            raise PinError("unpublished VICE channel contains release evidence")
        if schema == 2 and channel["engine_version"] is not None:
            raise PinError("unpublished VICE channel contains an engine version")
        return None, None
    if not isinstance(revision, str) or FULL_SHA.fullmatch(revision) is None:
        raise PinError("published VICE revision must be a full 40-character SHA")
    if type(channel["engine_run_id"]) is not int or channel["engine_run_id"] <= 0:
        raise PinError("published VICE channel is missing its upstream CI run ID")
    if not isinstance(channel["consumers"], dict) or not channel["consumers"]:
        raise PinError("published VICE channel is missing consumer receipts")
    engine_version = channel.get("engine_version")
    if schema == 2 and (
        not isinstance(engine_version, str) or SEMVER.fullmatch(engine_version) is None
    ):
        raise PinError("published VICE v2 channel requires a canonical X.Y.Z engine version")
    return revision, engine_version


def validate_lock(lock):
    if not isinstance(lock, dict) or type(lock.get("version")) is not int or lock["version"] != 1:
        raise PinError("expected VICE lock schema version 1")
    if lock.get("repository") != ENGINE_URL:
        raise PinError(f"expected the canonical engine repository {ENGINE_URL}")
    revision = lock.get("revision")
    if not isinstance(revision, str) or FULL_SHA.fullmatch(revision) is None:
        raise PinError("game lock must contain a full 40-character VICE SHA")
    if "engine_version" in lock:
        version = lock["engine_version"]
        if not isinstance(version, str) or SEMVER.fullmatch(version) is None:
            raise PinError("locked engine_version must be canonical X.Y.Z")
    return revision


def lock_channel(lock):
    channel = lock.get("channel")
    if channel is None or channel == RELEASED_CHANNEL:
        return RELEASED_CHANNEL
    if channel == UNRELEASED_CHANNEL:
        return UNRELEASED_CHANNEL
    raise PinError(
        'game lock channel must be "main" while the game is unreleased '
        'or omitted/"validated" after release'
    )


def check_main_lock(lock, main_revision):
    current = validate_lock(lock)
    if current != main_revision:
        raise PinError(
            f"unreleased game lock is {current}, but VICE main is {main_revision}; "
            "bump vice.lock.json to that exact SHA in a dedicated branch, "
            "review the lock diff, then run the native consumer checks"
        )
    return "tracking-main"


def check_lock(lock, target_revision, target_version):
    current = validate_lock(lock)
    if target_revision is None:
        return "unpublished"
    if current != target_revision:
        raise PinError(
            f"game lock is {current}, but validated VICE is {target_revision}; "
            "run 'python tools/vice_release_guard.py --apply' in a dedicated branch, "
            "review the lock diff, then run the native consumer checks"
        )
    if lock.get("engine_version") != target_version:
        raise PinError(
            f"engine version drift: lock has {lock.get('engine_version')!r}, "
            f"validated VICE requires {target_version!r}; "
            "run 'python tools/vice_release_guard.py --apply' in a dedicated branch"
        )
    return "aligned"


def updated_lock(lock, target_revision, target_version):
    result = dict(lock)
    result["revision"] = target_revision
    if target_version is None:
        result.pop("engine_version", None)
    else:
        result["engine_version"] = target_version
    return result


def write_lock(path, lock):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + chr(10), encoding="utf-8")
    temporary.replace(path)


def ensure_safe_worktree():
    """Never rewrite a pin on main or over uncommitted user work."""
    try:
        branch = subprocess.run(
            ["git", "-C", str(ROOT), "branch", "--show-current"],
            check=True, capture_output=True, text=True, timeout=10
        ).stdout.strip()
        status = subprocess.run(
            ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=normal"],
            check=True, capture_output=True, text=True, timeout=10
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise PinError(f"cannot verify a clean Git worktree before applying the pin: {error}") from error
    if not branch or branch in {"main", "master"}:
        raise PinError("refusing to apply a VICE pin on the default branch; create a dedicated review branch/worktree")
    if status:
        raise PinError("refusing to overwrite a dirty worktree; commit or preserve existing edits and use a clean dedicated worktree")


def apply_revision(lock, target_revision, target_version, label):
    replacement = updated_lock(lock, target_revision, target_version)
    if replacement != lock:
        ensure_safe_worktree()
        write_lock(LOCK_PATH, replacement)
        print(f"Updated vice.lock.json to {label} ({target_revision}).")
        print("This is a pin update only. Run the full native build, cook, smoke/replay and presentation gates before accepting it.")
    else:
        print(f"vice.lock.json already matches {label} ({target_revision}).")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="check the lock without changing files (default)")
    mode.add_argument("--apply", action="store_true", help="update only the exact VICE revision/version in vice.lock.json")
    args = parser.parse_args(argv)
    try:
        lock = read_json(LOCK_PATH)
        current_revision = validate_lock(lock)
        channel = lock_channel(lock)
        if channel == UNRELEASED_CHANNEL:
            main_revision = fetch_main_revision()
            if args.apply:
                apply_revision(lock, main_revision, None, "VICE main")
                return 0
            check_main_lock(lock, main_revision)
            print(f"Unreleased game pin tracks VICE main ({main_revision}).")
            return 0
        validated = fetch_channel()
        target_revision, target_version = validate_channel(validated)
        if target_revision is None:
            if args.apply:
                raise PinError("VICE has not published a validated release yet; no lock was changed")
            print(f"VICE validated release is not published; preserving pinned revision {current_revision}.")
            return 0
        if args.apply:
            apply_revision(lock, target_revision, target_version, f"validated VICE {target_version or 'legacy'}")
            return 0
        check_lock(lock, target_revision, target_version)
        print(f"VICE pin aligned with validated release {target_version or 'legacy'} ({target_revision}).")
        return 0
    except (PinError, OSError) as error:
        print(f"VICE release pin check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
