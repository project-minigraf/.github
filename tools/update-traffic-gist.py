"""Append today's traffic capture to an existing gist without losing history."""

import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_object,
                      parse_constant=invalid_constant)


def capture_date(entry):
    if not isinstance(entry, dict) or not isinstance(entry.get("repos"), dict):
        raise ValueError("invalid traffic capture")
    date = entry.get("captured_at")
    if not isinstance(date, str) or datetime.date.fromisoformat(date).isoformat() != date:
        raise ValueError("invalid capture date")
    return date


def update_history(history, snapshot):
    if not isinstance(history, list):
        raise ValueError("traffic.json must contain a JSON array")
    dates = [capture_date(entry) for entry in history]
    if len(set(dates)) != len(dates):
        raise ValueError("duplicate capture dates in traffic.json")
    today = capture_date(snapshot)
    if not snapshot["repos"]:
        raise ValueError("refusing empty snapshot")
    # Preserve the old archive's order and all data outside today's entry.
    return [entry for entry in history if entry["captured_at"] != today] + [snapshot]


def git(*args, cwd=None, env=None):
    return subprocess.run(
        ["git", "-c", "credential.helper=", *map(str, args)],
        cwd=cwd, env=env, check=True, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True,
    ).stdout.strip()


def update_archive(remote, snapshot, env=None):
    # A shallow clone obtains the complete current blob, even above the
    # Gist API's inline-content limit. Never initialize missing history.
    with tempfile.TemporaryDirectory(prefix="traffic-gist-") as scratch:
        repo = Path(scratch) / "gist"
        git("clone", "--depth=1", "--", remote, repo, env=env)
        archive = repo / "traffic.json"
        if not archive.is_file() or archive.is_symlink():
            raise ValueError("traffic.json missing or not a regular file")
        history = parse_json(archive.read_text(encoding="utf-8"))
        updated = update_history(history, snapshot)
        if updated == history:
            return len(history)

        branch = git("symbolic-ref", "HEAD", cwd=repo, env=env)
        archive.write_text(json.dumps(updated, ensure_ascii=False, indent=2,
                                      allow_nan=False) + "\n", encoding="utf-8")
        git("add", "--", "traffic.json", cwd=repo, env=env)
        git("-c", "user.name=github-actions[bot]",
            "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "-m", f"Traffic snapshot {snapshot['captured_at']}",
            cwd=repo, env=env)
        # No force or auto-retry. If another writer moved the ref after clone,
        # Git rejects the update and the caller can rerun from a fresh read.
        git("push", "origin", f"HEAD:{branch}", cwd=repo, env=env)
        return len(updated)


def main():
    gist_id = os.environ.get("GIST_ID", "")
    if not re.fullmatch(r"[0-9a-fA-F]+", gist_id) or not os.environ.get("GH_TOKEN"):
        raise ValueError("GIST_ID and GH_TOKEN are required")
    snapshot = parse_json(sys.stdin.read())
    # GitHub HTTPS authentication. Keep the PAT out of command arguments,
    # clone URLs, files, and logs; the ephemeral helper only reads the env.
    with tempfile.TemporaryDirectory(prefix="traffic-auth-") as scratch:
        askpass = Path(scratch) / "askpass"
        askpass.write_text(
            '#!/bin/sh\ncase "$1" in\n'
            '  Username*) printf "%s\\n" x-access-token ;;\n'
            '  Password*) printf "%s\\n" "$GH_TOKEN" ;;\n'
            '  *) exit 1 ;;\nesac\n', encoding="utf-8",
        )
        askpass.chmod(0o700)
        env = dict(os.environ, GIT_ASKPASS=str(askpass),
                   GIT_TERMINAL_PROMPT="0", LC_ALL="C")
        count = update_archive(f"https://gist.github.com/{gist_id}.git", snapshot, env)
    print(f"Done. Gist now holds {count} daily snapshot(s).")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        # Do not print command URLs or Git output from a secret gist.
        sys.exit(f"Traffic archive Git operation failed (exit {exc.returncode}); "
                 "no retry attempted.")
    except (OSError, ValueError) as exc:
        # JSONDecodeError can be reported without printing the archive bytes.
        sys.exit(f"Traffic archive update stopped: {exc}")
