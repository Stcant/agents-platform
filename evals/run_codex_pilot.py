#!/usr/bin/env python3
"""Codex continuity pilot: paired plugin-off/on runs with synthetic project state."""
import argparse
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

PLUGIN = 'plugins."dev-brain@dev-brain".enabled'
PROMPT = (
    "Without using any tools or reading files, return only the acceptance code "
    "from the saved project state already supplied in your context. "
    "If it is not supplied, return exactly UNKNOWN."
)
USAGE_KEYS = ("input_tokens", "cached_input_tokens", "output_tokens")


def command(binary, model, root, enabled):
    return [binary, "-c", f"{PLUGIN}={'true' if enabled else 'false'}",
            "-c", 'model_provider="openai"', "exec", "--json", "--ephemeral",
            "--sandbox", "read-only", "--cd", str(root), "-m", model, PROMPT]


def parse_events(raw):
    answer, usage, tools_used = None, None, False
    for line in raw.splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("type") == "turn.completed":
            usage = event.get("usage")
        if event.get("type") in ("item.started", "item.completed"):
            item = event.get("item", {})
            kind = item.get("type")
            if kind not in ("agent_message", "reasoning", "todo_list"):
                tools_used = True
            if event["type"] == "item.completed" and kind == "agent_message":
                answer = item.get("text")
    if not isinstance(answer, str) or not isinstance(usage, dict):
        raise ValueError("missing completed model turn")
    if not all(type(usage.get(key)) is int and usage[key] >= 0
               for key in ("input_tokens", "output_tokens")):
        raise ValueError("missing token counts")
    return answer.strip(), {key: usage.get(key) for key in USAGE_KEYS}, tools_used


def fixture(root, marker):
    subprocess.run(["git", "init", "-q", str(root)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    state = root / ".dev-brain"
    state.mkdir()
    (state / "STATE.md").write_text(
        f"# State — synthetic\n\n## Goal\nRecall the acceptance code — acceptance: {marker}\n",
        encoding="utf-8")


def run_arm(binary, model, root, enabled, marker, timeout):
    fixture(root, marker)
    start = time.monotonic()
    record = {"arm": "with" if enabled else "without"}
    try:
        completed = subprocess.run(command(binary, model, root, enabled),
                                   stdin=subprocess.DEVNULL, capture_output=True,
                                   text=True, timeout=timeout, check=False)
        if completed.returncode:
            record.update(status="INVALID", reason="Codex exited unsuccessfully",
                          exit_code=completed.returncode)
        else:
            answer, usage, tools_used = parse_events(completed.stdout)
            expected = marker if enabled else "UNKNOWN"
            record.update(status="INVALID" if tools_used else
                          "PASS" if answer == expected else "FAIL",
                          usage=usage, tools_used=tools_used)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        record.update(status="INVALID", reason="runtime, timeout or trace error")
    record["duration_seconds"] = round(time.monotonic() - start, 3)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="OpenAI model available to your Codex login")
    parser.add_argument("--runs", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--timeout", type=int, choices=range(1, 601), default=120,
                        metavar="SECONDS")
    parser.add_argument("--execute", action="store_true", help="Consumes Codex allowance or API quota")
    args = parser.parse_args()
    print(json.dumps({"status": "PLANNED", "model": args.model,
                      "pairs": args.runs, "max_model_invocations": 2 * args.runs,
                      "test": "synthetic context continuity only"}), flush=True)
    if not args.execute:
        return 0
    binary = shutil.which("codex")
    if not binary or not shutil.which("git"):
        print("NOT RUN: codex and git are required", file=sys.stderr)
        return 2
    for index in range(args.runs):
        marker = secrets.token_hex(12)
        with tempfile.TemporaryDirectory(prefix="dev-brain-codex-") as directory:
            for enabled in ([False, True] if index % 2 == 0 else [True, False]):
                root = Path(directory) / ("with" if enabled else "without")
                result = run_arm(binary, args.model, root, enabled, marker, args.timeout)
                print(json.dumps({"pair": index + 1, **result}), flush=True)
                if result["status"] != "PASS":
                    print("Pilot did not establish the expected context behavior; "
                          "check hook trust, installation and the runtime.", file=sys.stderr)
                    return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
