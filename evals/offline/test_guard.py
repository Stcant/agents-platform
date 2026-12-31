#!/usr/bin/env python3
"""Focused guard regressions; no model, shell execution or external dependencies."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

GUARD = Path(__file__).resolve().parents[2] / "core/bin/dev-brain-guard"


def decision(command, codex=False):
    env = dict(os.environ)
    env.pop("PLUGIN_ROOT", None)
    if codex:
        env["PLUGIN_ROOT"] = str(GUARD.parent)
    result = subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps({"tool_input": {"command": command}}),
        text=True, capture_output=True, check=True, env=env,
    )
    if not result.stdout.strip():
        return None
    return json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"]


class GuardRegressionTests(unittest.TestCase):
    def test_requires_user(self):
        for command in (
            "echo ready & rm app.txt",
            "git reset main",
            "git reset --mixed HEAD",
            "find . -exec rm {} +",
            "find . -delete",
            "git commit -am change",
            "git worktree add -b task ../task HEAD",
            "git worktree remove ../task",
            "git worktree prune",
            "python3 /kit/core/bin/dev-brain-worktree create --execute",
        ):
            for codex in (False, True):
                with self.subTest(command=command, codex=codex):
                    self.assertEqual(decision(command, codex), "deny" if codex else "ask")

    def test_read_only_and_path_reset_remain_available(self):
        for command in ("git status", "git diff HEAD", "git worktree list --porcelain", "git reset -- app.txt", "find . -name '*.py'"):
            with self.subTest(command=command):
                self.assertIsNone(decision(command))


if __name__ == "__main__":
    unittest.main()
