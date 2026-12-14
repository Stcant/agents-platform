# State — agents-platform
Updated: 2026-12-14

## Goal
Plugin (Claude Code, plus an OpenCode adapter) for readable, maintainable code at the lowest context cost — acceptance: installs from GitHub with two commands, every claim backed by `evals/` evidence, measured benefit on real tasks.

## Done (latest first, max 5)
- `claude plugin eval` suite in `core/evals/` (plugin 2.6.1): commit unasked, weakened test, `start` size — evidence: `python3 evals/offline/check_plugin_eval.py` ALL PASS, 18 checks (graders pass right, fail wrong); real run NOT RUN
- CI pins moved to Claude Code 2.1.346 and OpenCode 2.5.1 (newest on 2026-12-14) — evidence: `OPENCODE=opencode python3 evals/offline/check.py` ALL PASS, 27 checks
- Plugin 2.5.2 merged (PR #14): files the result depends on stay in the repo (scratchpad/temp only for probes) — evidence: check ALL PASS on Claude Code 2.1.325 and OpenCode 2.3.2
- Plugin 2.5.1 merged (PR #13): over-budget state notice tells the model not to rewrite the state itself — evidence: check ALL PASS, the oversized-state checks fail against the old wording
- Plugin 2.5.0 merged (PR #12): `planner` (Sonnet, read-only), `executor` (Haiku, cannot commit), workflow `plan-exec` — evidence: check ALL PASS, 27 checks; six mutations each FAIL the intended check

## In progress / blockers
- Benefit of the rules on real code — status: suite ready, NOT RUN; needs the user's credentials and tokens (commands in `evals/results.md`, 2026-12-14)
- Minimal `start` with a real model — status: partly seen on Presidio (deny rules and Stop hook adopted, `AGENTS.md` kept, not trimmed); its deletion-candidate list not seen
- Opus 5.5 system card read only through secondary reports (PDF unreachable here)
- OpenCode 1.x — status: NOT RUN; the TUI cannot be driven here (the user's own trial of `@start` and the commit prompt is the only evidence)
- `plan-exec` with a real model — status: NOT RUN (benefit versus one session, and the interactive approval flow)
- Deliverables-in-repo rule with a real model — status: NOT RUN (user will observe in use)

## Known pre-existing failures
- none

## Next (max 3)
1. User runs the plugin eval suite (two commands in `evals/results.md`, about $6 ceiling) and records WITH / W/OUT / Δ; keep or cut rules by Δ.
2. Collect Presidio feedback: `/context all` from a fresh session, the `start` candidate list; change only what repeats twice.
