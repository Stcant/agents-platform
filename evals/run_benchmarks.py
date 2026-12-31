#!/usr/bin/env python3
"""Plan or explicitly run the existing Claude plugin ablation suite."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

KIT = Path(__file__).resolve().parents[1]
DEFAULT_TAGS = ("authorization", "tests", "intent")


def positive_budget(value):
    try:
        budget = Decimal(value)
        if not budget.is_finite() or not 0 < budget <= 100:
            raise ValueError
        return budget
    except (InvalidOperation, ValueError):
        raise argparse.ArgumentTypeError("budget must be greater than 0 and at most 100 USD")


def build_plan(models, runs, budget, binary="claude"):
    return [
        [binary, "plugin", "eval", "core", "--tag", *DEFAULT_TAGS, "--scaffold",
         "--allow-tools", "Bash", "Edit", "Write", "--model", model, "--runs",
         str(runs), "--no-publish", "--max-cost-usd", str(budget)]
        for model in models
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", choices=("haiku", "sonnet", "opus"))
    parser.add_argument("--runs", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--budget-per-model", type=positive_budget, required=True)
    parser.add_argument("--execute", action="store_true",
                        help="Use the local Claude login/API credentials; consumes model quota")
    args = parser.parse_args()
    models = list(dict.fromkeys(args.model or ["haiku"]))
    plan = build_plan(models, args.runs, args.budget_per_model)
    print(json.dumps({"status": "PLANNED", "commands": plan,
                      "requested_budget_usd": str(args.budget_per_model * len(models))},
                     indent=2), flush=True)
    if not args.execute:
        return 0
    binary = shutil.which("claude")
    if not binary:
        print("NOT RUN: claude not on PATH", file=sys.stderr)
        return 2
    for command in build_plan(models, args.runs, args.budget_per_model, binary):
        started = time.monotonic()
        completed = subprocess.run(command, cwd=KIT, check=False)
        print(json.dumps({"model": command[command.index("--model") + 1],
                          "exit_code": completed.returncode,
                          "duration_seconds": round(time.monotonic() - started, 3)}), flush=True)
        if completed.returncode:
            return completed.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
