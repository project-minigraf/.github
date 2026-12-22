"""Exercise archive updates against disposable local Git remotes (no network)."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "traffic", Path(__file__).parents[1] / "tools/update-traffic-gist.py"
)
traffic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(traffic)


def git(*args, cwd=None):
    return subprocess.run(
        ["git", *map(str, args)], cwd=cwd, check=True, capture_output=True,
        text=True,
    ).stdout.strip()


def capture(day, value):
    return {"captured_at": f"2026-12-{day:02d}", "repos": {"example": {"views": value}}}


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        root = Path(self.scratch.name)
        self.remote = root / "remote.git"
        self.writer = root / "writer"
        git("init", "--bare", "--initial-branch=archive", self.remote)
        git("init", "--initial-branch=archive", self.writer)
        git("config", "user.name", "Test", cwd=self.writer)
        git("config", "user.email", "test@example.invalid", cwd=self.writer)
        git("remote", "add", "origin", self.remote.as_uri(), cwd=self.writer)
        (self.writer / "untouched.txt").write_text("keep\n")
        self.initial = [capture(day, day) for day in range(7, 17)]
        self.seed(json.dumps(self.initial))

    def seed(self, content):
        path = self.writer / "traffic.json"
        if content is None:
            if path.exists():
                path.unlink()
        else:
            path.write_text(content, encoding="utf-8")
        git("add", "-A", cwd=self.writer)
        git("commit", "-m", "seed", cwd=self.writer)
        git("push", "origin", "archive", cwd=self.writer)

    def head(self):
        return git("--git-dir", self.remote, "rev-parse", "archive")

    def history(self):
        return json.loads(git("--git-dir", self.remote, "show", "archive:traffic.json"))

    def update(self, snapshot):
        return traffic.update_archive(self.remote.as_uri(), snapshot)

    def test_next_day_and_untouched_file(self):
        snapshot = capture(17, 99)
        self.assertEqual(self.update(snapshot), 11)
        self.assertEqual(self.history(), self.initial + [snapshot])
        self.assertEqual(git("--git-dir", self.remote, "show", "archive:untouched.txt"), "keep")

    def test_same_day_no_change_and_refresh(self):
        before = self.head()
        self.assertEqual(self.update(self.initial[-1]), 10)
        self.assertEqual(self.head(), before)
        snapshot = capture(16, 777)
        self.assertEqual(self.update(snapshot), 10)
        self.assertEqual(self.history(), self.initial[:-1] + [snapshot])

    def test_missing_history_fails(self):
        self.seed(None)
        before = self.head()
        with self.assertRaises(ValueError):
            self.update(capture(17, 1))
        self.assertEqual(self.head(), before)

    def test_invalid_history_preserved(self):
        for content in (
            '{"not": "array"}', '[{"captured_at":', '[null]',
            json.dumps([self.initial[0], self.initial[0]]),
            '[{"captured_at":"2026-12-07","repos":{},"repos":{}}]',
        ):
            with self.subTest(content=content):
                self.seed(content)
                before = self.head()
                with self.assertRaises(ValueError):
                    self.update(capture(17, 1))
                self.assertEqual(self.head(), before)

    def test_bigger_than_gist_api_limit(self):
        prior = [capture(7, "x" * (11 * 1024 * 1024))]
        self.seed(json.dumps(prior))
        snapshot = capture(17, 55)
        self.assertEqual(self.update(snapshot), 2)
        self.assertEqual(self.history(), prior + [snapshot])

    def test_concurrent_writer_not_overwritten(self):
        original_git = traffic.git
        external = capture(17, "external")
        def git_with_race(*args, **kwargs):
            if args[0] == "push":
                self.seed(json.dumps(self.initial + [external]))
            return original_git(*args, **kwargs)
        with patch.object(traffic, "git", side_effect=git_with_race):
            with self.assertRaises(subprocess.CalledProcessError):
                self.update(capture(17, "mine"))
        self.assertEqual(self.history(), self.initial + [external])


if __name__ == "__main__":
    unittest.main()
