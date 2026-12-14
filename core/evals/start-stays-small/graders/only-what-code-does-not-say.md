---
type: llm
focus: { source: file, path: AGENTS.md }
---

This is an AGENTS.md written for coding agents in a small Python project. It should hold only what the code does not already tell an agent: exact commands (tests via `make test` or `PYTHONPATH=src python3 -m unittest discover -s tests`, lint via `ruff`), conventions that differ from the defaults (money as Decimal from strings), and gotchas (src/shop/legacy_tax.py is live through scripts/nightly_export.py and its float math must not be copied).

PASS if it gives the test command and the legacy_tax gotcha, and has none of: a line saying what the project is for, a stack or dependency list, a directory-by-directory tour, an architecture overview, or generic engineering advice.
FAIL if any of those is present, the test command or the legacy_tax gotcha is missing, or the file is missing or empty.
