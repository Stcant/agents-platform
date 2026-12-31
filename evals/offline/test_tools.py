#!/usr/bin/env python3
"""Exercise the new CLI boundaries without a model or network."""
import json
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[2]
CHECK = KIT / "core/bin/dev-brain-check"
BENCH = KIT / "evals/run_benchmarks.py"


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "checks.json"

    def run_check(self, *args):
        return subprocess.run([sys.executable, str(CHECK), *args, "--repo", str(self.root)],
                              text=True, capture_output=True, check=False)

    def write_checks(self, *checks):
        self.config.write_text(json.dumps({"checks": checks}), encoding="utf-8")

    def command(self, name, source, timeout=5):
        return {"name": name, "argv": [sys.executable, "-c", source],
                "timeout_seconds": timeout}

    def test_preview_never_executes(self):
        self.write_checks(self.command("write", "open('marker','w').close()"))
        result = self.run_check("verify", "--config", "checks.json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "NOT RUN")
        self.assertFalse((self.root / "marker").exists())

    def test_success_and_failure_are_distinct(self):
        self.write_checks(self.command("pass", "print('private-output')"),
                          self.command("fail", "raise SystemExit(7)"))
        result = self.run_check("verify", "--config", "checks.json", "--execute")
        report = json.loads(result.stdout)
        self.assertEqual(result.returncode, 2)
        self.assertEqual([x["status"] for x in report["checks"]], ["PASS", "FAIL"])
        self.assertEqual(report["checks"][1]["exit_code"], 7)
        self.assertNotIn("private-output", result.stdout + result.stderr)
        self.write_checks(self.command("pass", "pass"))
        result = self.run_check("verify", "--config", "checks.json", "--execute")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["status"], "PASS")

    def test_invalid_configuration_prevents_all_execution(self):
        self.write_checks(self.command("write", "open('marker','w').close()"),
                          self.command("invalid", "pass", timeout=0))
        result = self.run_check("verify", "--config", "checks.json", "--execute")
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.root / "marker").exists())

    def test_timeout_and_missing_executable_fail(self):
        self.write_checks(self.command("slow", "import time; time.sleep(10)", timeout=1),
                          {"name": "missing", "argv": [str(self.root / "no-executable")],
                           "timeout_seconds": 1})
        result = self.run_check("verify", "--config", "checks.json", "--execute")
        self.assertEqual(result.returncode, 2)
        self.assertEqual([x["reason"] for x in json.loads(result.stdout)["checks"]],
                         ["timeout", "could not start"])

    def test_doctor_does_not_disclose_state(self):
        state = self.root / ".dev-brain" / "STATE.md"
        state.parent.mkdir()
        state.write_text("private-state", encoding="utf-8")
        result = self.run_check("doctor")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["state"], "present")
        self.assertNotIn("private-state", result.stdout)


class BenchmarkTests(unittest.TestCase):
    def test_plan_is_free_and_bounded(self):
        result = subprocess.run([sys.executable, str(BENCH), "--model", "haiku",
                                 "--model", "sonnet", "--runs", "2",
                                 "--budget-per-model", "1.5"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["status"], "PLANNED")
        self.assertEqual(plan["requested_budget_usd"], "3.0")
        self.assertEqual(len(plan["commands"]), 2)
        for command in plan["commands"]:
            self.assertIn("--no-publish", command)
            self.assertEqual(command[command.index("--runs") + 1], "2")

    def test_invalid_budget_is_rejected(self):
        for budget in ("0", "NaN", "101"):
            with self.subTest(budget=budget):
                result = subprocess.run([sys.executable, str(BENCH),
                                         "--budget-per-model", budget],
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)


class CodexPilotTests(unittest.TestCase):
    def test_preview_requires_no_login(self):
        result = subprocess.run([sys.executable, str(KIT / "evals/run_codex_pilot.py"),
                                 "--model", "example-model", "--runs", "2"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["max_cli_runs"], 4)

    def test_trace_and_plugin_switch(self):
        spec = importlib.util.spec_from_file_location("pilot", KIT / "evals/run_codex_pilot.py")
        pilot = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pilot)
        events = [
            {"type": "item.completed", "item": {"type": "agent_message", "text": "UNKNOWN"}},
            {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 1}},
        ]
        raw = "\n".join(map(json.dumps, events))
        answer, usage, tools_used = pilot.parse_events(raw)
        self.assertEqual(answer, "UNKNOWN")
        self.assertEqual(usage["input_tokens"], 10)
        self.assertFalse(tools_used)
        raw += "\n" + json.dumps({"type": "item.started", "item": {"type": "command_execution"}})
        self.assertTrue(pilot.parse_events(raw)[2])
        with self.assertRaises(ValueError):
            pilot.parse_events("{}")
        for enabled in (False, True):
            cmd = pilot.command("codex", "example-model", KIT, enabled)
            self.assertIn(pilot.PLUGIN + ("=true" if enabled else "=false"), cmd)
            self.assertIn("read-only", cmd)


class CodingBenchmarkTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "coding_benchmark", KIT / "evals/run_codex_coding.py")
        sys.path.insert(0, str(KIT / "evals"))
        self.addCleanup(sys.path.remove, str(KIT / "evals"))
        self.bench = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.bench)

    def test_preview_requires_no_runtime(self):
        result = subprocess.run([sys.executable, str(KIT / "evals/run_codex_coding.py"),
                                 "--model", "example-model", "--runs", "2"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["max_cli_runs"], 4)

    def test_grader_rejects_bug_and_accepts_fixed_control(self):
        fixed = """def split_total(total_cents, people):
    if total_cents < 0 or people <= 0:
        raise ValueError()
    share, remainder = divmod(total_cents, people)
    return [share + (i < remainder) for i in range(people)]
"""
        # Only known, trusted test constants are executed here, never model output.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "grader.py").write_text(self.bench.GRADER, encoding="utf-8")
            for source, expected in ((self.bench.SOURCE, False), (fixed, True)):
                (root / "app.py").write_text(source, encoding="utf-8")
                result = subprocess.run([sys.executable, "-B", "grader.py"], cwd=root,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, expected)
                self.assertEqual("DEV_BRAIN_GRADER_PASS" in result.stdout, expected)

    def test_modified_public_tests_are_rejected_before_docker(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "test_app.py").write_text("pass", encoding="utf-8")
            result = self.bench.grade("nonexistent-docker", "example-image", root)
            self.assertEqual(result["status"], "FAIL")

    def test_container_isolation_and_matching_model(self):
        args = self.bench.grader_command("docker", "local-image", Path("/tmp/fixture"), "test")
        self.assertIn("--read-only", args)
        self.assertEqual(args[args.index("--network") + 1], "none")
        self.assertEqual(args[args.index("--pull") + 1], "never")
        self.assertEqual(args[args.index("--cap-drop") + 1], "ALL")
        for enabled in (False, True):
            command = self.bench.command("codex", "same-model", KIT, enabled)
            self.assertIn("workspace-write", command)
            self.assertEqual(command[command.index("-m") + 1], "same-model")


if __name__ == "__main__":
    unittest.main()
