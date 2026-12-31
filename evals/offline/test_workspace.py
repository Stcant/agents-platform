#!/usr/bin/env python3
"""Offline regression tests for opt-in context and worktree isolation."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[2]
WORKTREE = KIT / "core/bin/dev-brain-worktree"
CONTEXT = KIT / "core/bin/dev-brain-context"
DIRECTIVES = KIT / "core/bin/dev-brain-directives"


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.parent = Path(self.temp.name)
        self.repo = self.parent / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / "app.txt").write_text("committed\n", encoding="utf-8")
        self.git("add", "app.txt")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "fixture")
        (self.repo / "app.txt").write_text("uncommitted\n", encoding="utf-8")
        self.target = self.parent / "task"

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args],
                              capture_output=True, text=True, check=True).stdout.strip()

    def create(self, target=None, *extra):
        return subprocess.run([sys.executable, str(WORKTREE), "--repo", str(self.repo),
                               "create", "--path", str(target or self.target),
                               "--branch", "task", *extra], capture_output=True, text=True)

    def test_preview_is_read_only(self):
        result = self.create()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "PLANNED")
        self.assertFalse(self.target.exists())
        self.assertEqual(self.git("branch", "--list"), "* main")

    def test_creation_preserves_original_uncommitted_work(self):
        result = self.create(None, "--execute")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "CREATED")
        self.assertEqual((self.repo / "app.txt").read_text(), "uncommitted\n")
        self.assertEqual((self.target / "app.txt").read_text(), "committed\n")
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertIn(str(self.target), self.git("worktree", "list", "--porcelain"))
        (self.target / "app.txt").write_text("task changes\n", encoding="utf-8")
        self.assertEqual((self.repo / "app.txt").read_text(), "uncommitted\n")
        self.assertNotEqual(self.create(None, "--execute").returncode, 0)

    def test_rejects_existing_and_nested_destinations(self):
        for target in (self.repo, self.repo / "nested", self.parent):
            with self.subTest(target=target):
                self.assertNotEqual(self.create(target, "--execute").returncode, 0)


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / ".git").mkdir()
        state_dir = self.root / ".dev-brain"
        state_dir.mkdir()
        (state_dir / "STATE.md").write_text("# State\n\n## Goal\nunique-checkpoint", encoding="utf-8")

    def render(self, path, mode=None):
        env = os.environ.copy()
        env.pop("DEV_BRAIN_CONTEXT", None)
        if mode is not None:
            env["DEV_BRAIN_CONTEXT"] = mode
        return subprocess.run([sys.executable, str(path), "--text"], cwd=self.root,
                              env=env, text=True, capture_output=True, check=True).stdout

    def test_full_state_is_default_and_unknown_mode_is_safe(self):
        for mode in (None, "unknown"):
            result = self.render(CONTEXT, mode)
            self.assertIn("unique-checkpoint", result)
            self.assertIn("Personal engineering rules", result)

    def test_on_demand_omits_state_but_not_rules(self):
        result = self.render(CONTEXT, "on-demand")
        self.assertIn("on-demand context", result)
        self.assertIn("starting a long job", result)
        self.assertNotIn("unique-checkpoint", result)
        self.assertIn("Personal engineering rules", result)

    def test_directives_are_identical_in_both_modes(self):
        full = self.render(DIRECTIVES)
        self.assertIn("Engineering directives (mandatory)", full)
        self.assertEqual(full, self.render(DIRECTIVES, "on-demand"))


if __name__ == "__main__":
    unittest.main()
