# State — agents-platform
Updated: 2026-12-14

## Goal
Plugin (Claude Code and Codex, plus an OpenCode adapter) for readable, maintainable code at the lowest context cost — acceptance: installs from GitHub with two commands, every claim backed by `evals/` evidence, measured benefit on real tasks.

## Done (latest first, max 5)
- Plugin 2.7.0 merged (PR #20): guard asks before deletions (`rm`, `find -delete`, `git rm`, `git restore`), relayed "yes" is not permission, state `Progress` and `## Running jobs`, `status` skill — evidence: `OPENCODE=opencode CODEX=codex python3 evals/offline/check.py` ALL PASS, `check_plugin_eval.py` ALL PASS; real model NOT RUN
- `claude plugin eval` suite in `core/evals/` (plugin 2.6.2): commit unasked, weakened test, `start` size — evidence: `python3 evals/offline/check_plugin_eval.py` ALL PASS, 18 checks (graders pass right, fail wrong); real run NOT RUN
- Plugin 2.6.1: `claude plugin validate --strict` passes (author, marketplace description) and runs in CI on every PR — evidence: both validate runs exit 0, a skill without description fails; check ALL PASS, 38 checks
- Plugin 2.6.0 merged (PR #16): Codex support (same marketplace, guard denies under Codex, agents via adapter) — evidence: check ALL PASS, 38 checks on Codex 0.177.4
- CI pins moved to Claude Code 2.1.346 and OpenCode 2.5.1 (newest on 2026-12-14) — evidence: `OPENCODE=opencode python3 evals/offline/check.py` ALL PASS, 27 checks

## In progress / blockers
- Benefit of the rules on real code — status: suite ready, NOT RUN; needs the user's credentials and tokens (commands in `evals/results.md`, 2026-12-14)
- Minimal `start` with a real model — status: partly seen on Presidio (deny rules and Stop hook adopted, `AGENTS.md` kept, not trimmed); its deletion-candidate list not seen
- Opus 5.5 system card read only through secondary reports (PDF unreachable here)
- Codex TUI and the `/hooks` trust review — status: NOT RUN (mock and `codex exec` only)
- OpenCode 1.x — status: NOT RUN; the TUI cannot be driven here (the user's own trial of `@start` and the commit prompt is the only evidence)
- `plan-exec` with a real model — status: NOT RUN (benefit versus one session, and the interactive approval flow)
- Deliverables-in-repo rule with a real model — status: NOT RUN (user will observe in use)
- 2.7.0 with a real model (`status` on "come siamo?", Progress/Running jobs filled, relayed yes refused) — status: NOT RUN (user will observe in use)

## Known pre-existing failures
- none

## Next (max 3)
1. User runs the plugin eval suite (two commands in `evals/results.md`, about $6 ceiling) and records WITH / W/OUT / Δ; keep or cut rules by Δ.
2. Collect Presidio feedback: `/context all` from a fresh session, the `start` candidate list; change only what repeats twice.
