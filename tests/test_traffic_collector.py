"""Exercise the production collector without GitHub or gist access."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

COLLECTOR = Path(__file__).resolve().parents[1] / "tools/capture-traffic.sh"
FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["CALL_LOG"], "a") as log:
    log.write(json.dumps(args) + "\\n")
if args[:3] == ["repo", "list", "project-minigraf"]:
    repos = [
        ("public-active", "public", False),
        ("private-active", "private", False),
        ("internal-active", "internal", False),
        ("public-archived", "public", True),
    ]
    visibility = args[args.index("--visibility") + 1] if "--visibility" in args else None
    for name, kind, archived in repos:
        if (visibility is None or kind == visibility) and not (
            archived and "--no-archived" in args
        ):
            print(name)
elif args[:1] == ["api"] and len(args) == 2:
    endpoint = args[1].split("/traffic/")[1]
    if endpoint in ("popular/referrers", "popular/paths"):
        print("[]")
    elif endpoint in ("views", "clones"):
        print(json.dumps({"count": 3, "uniques": 2, endpoint: []}))
    else:
        sys.exit("unexpected endpoint")
else:
    sys.exit("unexpected gh invocation")
"""
FAKE_WRITER = """import os, pathlib, sys
pathlib.Path(os.environ["WRITER_INPUT"]).write_text(sys.stdin.read())
"""


class CollectorTests(unittest.TestCase):
    def test_only_active_public_repos_reach_queries_logs_and_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            gh = bin_dir / "gh"
            gh.write_text(FAKE_GH)
            gh.chmod(0o755)
            (root / "tools").mkdir()
            (root / "tools/update-traffic-gist.py").write_text(FAKE_WRITER)
            env = os.environ.copy()
            env.update(
                PATH=f"{bin_dir}{os.pathsep}{env['PATH']}",
                CALL_LOG=str(root / "calls.jsonl"),
                WRITER_INPUT=str(root / "snapshot.json"),
                GH_TOKEN="fake-token",
                GIST_ID="fake-gist",
            )
            proc = subprocess.run(
                ["bash", str(COLLECTOR)], cwd=root, env=env,
                capture_output=True, text=True, timeout=30, check=True,
            )
            calls = [json.loads(line) for line in (root / "calls.jsonl").read_text().splitlines()]
            self.assertEqual(calls[1:], [
                ["api", f"repos/project-minigraf/public-active/traffic/{endpoint}"]
                for endpoint in ("popular/referrers", "views", "clones", "popular/paths")
            ])
            self.assertEqual(calls[0], [
                "repo", "list", "project-minigraf", "--visibility", "public",
                "--no-archived", "--json", "name", "--limit", "100", "--jq", ".[].name",
            ])
            output = proc.stdout + proc.stderr
            self.assertIn("public-active", output)
            for name in ("private-active", "internal-active", "public-archived"):
                self.assertNotIn(name, output)
            snapshot = json.loads((root / "snapshot.json").read_text())
            self.assertEqual(snapshot["repos"], {
                "public-active": {
                    "referrers": [], "paths": [],
                    "views": {"count": 3, "uniques": 2, "views": []},
                    "clones": {"count": 3, "uniques": 2, "clones": []},
                }
            })


if __name__ == "__main__":
    unittest.main()
