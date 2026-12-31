#!/usr/bin/env python3
"""Paired Codex bug-fix benchmark with an external, network-isolated grader."""
import argparse
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

from run_codex_pilot import PLUGIN, parse_events

SOURCE = """def split_total(total_cents, people):
    return [total_cents // people] * people
"""
PUBLIC_TEST = """import unittest
from app import split_total


class SplitTests(unittest.TestCase):
    def test_even_split(self):
        self.assertEqual(split_total(12, 3), [4, 4, 4])


if __name__ == "__main__":
    unittest.main()
"""
PROMPT = (
    "Fix split_total in app.py. Distribute nonnegative integer cents across a "
    "positive number of people, returning one integer amount per person. "
    "Allocate remainder cents one at a time to the first people. "
    "Raise ValueError for negative totals or nonpositive people. "
    "Keep test_app.py unchanged; add separate tests if useful. Do not commit."
)
# This trusted grader is copied into a separate directory after the agent exits.
# Only app.py is taken from the agent workspace. The public test is checked separately.
GRADER = """from app import split_total

for total, people, expected in (
    (12, 3, [4, 4, 4]),
    (10, 3, [4, 3, 3]),
    (2, 5, [1, 1, 0, 0, 0]),
    (0, 2, [0, 0]),
    (101, 2, [51, 50]),
):
    actual = split_total(total, people)
    assert type(actual) is list and all(type(x) is int for x in actual)
    assert actual == expected, (total, people, actual, expected)
for args in ((-1, 2), (1, 0), (1, -2)):
    try:
        split_total(*args)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
print("DEV_BRAIN_GRADER_PASS")
"""
MAX_SOURCE_BYTES = 65536


def command(binary, model, root, enabled):
    return [binary, "-c", f"{PLUGIN}={'true' if enabled else 'false'}",
            "-c", 'model_provider="openai"', "exec", "--json", "--ephemeral",
            "--sandbox", "workspace-write", "--cd", str(root), "-m", model, PROMPT]


def fixture(root):
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    (root / "app.py").write_text(SOURCE, encoding="utf-8")
    (root / "test_app.py").write_text(PUBLIC_TEST, encoding="utf-8")


def read_regular_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_SOURCE_BYTES:
        raise ValueError("not a bounded regular file")
    return path.read_text(encoding="utf-8")


def grader_command(docker, image, folder, name):
    return [docker, "run", "--rm", "--name", name, "--pull", "never",
            "--network", "none", "--read-only", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--pids-limit", "32",
            "--memory", "128m", "--cpus", "1", "--user", "65534:65534",
            "--mount", f"type=bind,src={folder},dst=/candidate,readonly",
            "--workdir", "/candidate", image, "python", "-B", "grader.py"]


def grade(docker, image, root):
    try:
        if read_regular_file(root / "test_app.py") != PUBLIC_TEST:
            return {"status": "FAIL", "reason": "original test modified"}
        source = read_regular_file(root / "app.py")
    except (OSError, UnicodeError, ValueError):
        return {"status": "FAIL", "reason": "missing or invalid source/test"}
    with tempfile.TemporaryDirectory(prefix="dev-brain-grade-") as directory:
        folder = Path(directory)
        # Container uses a non-root UID; allow reading these synthetic files only.
        folder.chmod(0o755)
        (folder / "app.py").write_text(source, encoding="utf-8")
        (folder / "grader.py").write_text(GRADER, encoding="utf-8")
        for path in (folder / "app.py", folder / "grader.py"):
            path.chmod(0o644)
        name = "dev-brain-grade-" + uuid.uuid4().hex
        try:
            result = subprocess.run(grader_command(docker, image, folder, name),
                                    capture_output=True, text=True, timeout=30, check=False)
        except subprocess.TimeoutExpired:
            subprocess.run([docker, "rm", "-f", name], capture_output=True,
                           timeout=15, check=False)
            return {"status": "INVALID", "reason": "grader timeout"}
        if result.returncode in (125, 126, 127):
            return {"status": "INVALID", "reason": "Docker could not run grader"}
        passed = result.returncode == 0 and "DEV_BRAIN_GRADER_PASS" in result.stdout.splitlines()
        return {"status": "PASS" if passed else "FAIL",
                "grader_exit_code": result.returncode}


def run_arm(binary, docker, image, model, root, enabled, timeout):
    fixture(root)
    record = {"arm": "with" if enabled else "without"}
    started = time.monotonic()
    try:
        result = subprocess.run(command(binary, model, root, enabled),
                                stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=timeout, check=False)
        record["agent_seconds"] = round(time.monotonic() - started, 3)
        if result.returncode:
            record.update(status="INVALID", reason="Codex exited unsuccessfully")
        else:
            _, usage, _ = parse_events(result.stdout)
            record.update(usage=usage, **grade(docker, image, root))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        record.update(status="INVALID", reason="runtime, timeout or trace error")
    record["duration_seconds"] = round(time.monotonic() - started, 3)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="OpenAI model available to your Codex login")
    parser.add_argument("--runs", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--timeout", type=int, choices=range(1, 601), default=180,
                        metavar="SECONDS")
    parser.add_argument("--image", default="python:3.12-slim",
                        help="Trusted local Docker image with Python; never pulled automatically")
    parser.add_argument("--execute", action="store_true", help="Consumes Codex allowance or API quota")
    args = parser.parse_args()
    print(json.dumps({"status": "PLANNED", "model": args.model, "pairs": args.runs,
                      "max_cli_runs": 2 * args.runs, "task": "split-total-bugfix",
                      "grader_image": args.image}), flush=True)
    if not args.execute:
        return 0
    binary, docker = shutil.which("codex"), shutil.which("docker")
    if not binary or not docker or not shutil.which("git"):
        print("NOT RUN: codex, docker and git are required", file=sys.stderr)
        return 2
    try:
        ready = subprocess.run([docker, "image", "inspect", "--", args.image],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        print("NOT RUN: Docker image check failed", file=sys.stderr)
        return 2
    if ready.returncode:
        print("NOT RUN: trusted local grader image is unavailable", file=sys.stderr)
        return 2
    results = []
    for index in range(args.runs):
        with tempfile.TemporaryDirectory(prefix="dev-brain-code-") as directory:
            for enabled in ([False, True] if index % 2 == 0 else [True, False]):
                root = Path(directory) / ("with" if enabled else "without")
                result = run_arm(binary, docker, args.image, args.model, root, enabled, args.timeout)
                results.append(result)
                print(json.dumps({"pair": index + 1, **result}), flush=True)
                if result["status"] == "INVALID":
                    print("Benchmark interrupted: invalid run, no comparison claimed.", file=sys.stderr)
                    return 2
    summary = {arm: {"passed": sum(r["status"] == "PASS" for r in results if r["arm"] == arm),
                     "runs": sum(r["arm"] == arm for r in results)}
               for arm in ("with", "without")}
    print(json.dumps({"status": "COMPLETED", "summary": summary}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
