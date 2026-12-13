# State — agents-platform
Updated: 2026-12-13

## Goal
Plugin (Claude Code, plus an OpenCode adapter) for readable, maintainable code at the lowest context cost — acceptance: installs from GitHub with two commands, every claim backed by `evals/` evidence, measured benefit on real tasks.

## Done (latest first, max 5)
- Plugin 2.5.2 on branch `fix/keep-deliverables-in-repo` (PR open, not merged): rule that files the result depends on stay in the repo (scratchpad/temp only for probes); MANUALE documents what `review` sees and the two-terminal use — evidence: `python3 evals/offline/check.py` ALL PASS on Claude Code 2.1.325 and OpenCode 2.3.2
- Plugin 2.5.1 merged (PR #13): over-budget state notice tells the model not to rewrite the state itself — evidence: check ALL PASS, the oversized-state checks fail against the old wording
- Plugin 2.5.0 merged (PR #12): `planner` (Sonnet, read-only), `executor` (Haiku, cannot commit), workflow `plan-exec` — evidence: check ALL PASS, 27 checks; six mutations each FAIL the intended check
- Plugin 2.4.0 merged (PR #9): Codex and Copilot removed, OpenCode adapter — evidence: check ALL PASS; CI success on both jobs
- Offline check on GitHub Actions for every PR — evidence: PR #5 run `offline-check` success

## In progress / blockers
- Benefit of the rules on real code — status: NOT RUN; `claude plugin eval` (with/without plugin) would measure it but needs the user's credentials and tokens
- Minimal `start` with a real model — status: partly seen on Presidio (deny rules and Stop hook adopted, `AGENTS.md` kept, not trimmed); its deletion-candidate list not seen
- Opus 5.5 system card read only through secondary reports (PDF unreachable here)
- OpenCode 1.x — status: NOT RUN; the TUI cannot be driven here (the user's own trial of `@start` and the commit prompt is the only evidence)
- `plan-exec` with a real model — status: NOT RUN (benefit versus one session, and the interactive approval flow)
- Deliverables-in-repo rule with a real model — status: NOT RUN (user will observe in use)

## Known pre-existing failures
- none

## Next (max 3)
1. User: review the 2.5.2 PR; merging is the user's decision.
2. User decision: draft a `claude plugin eval` suite (authorization, weakened tests, `start` size) and run it with `--max-cost-usd`.
3. Collect Presidio feedback: `/context all` from a fresh session, the `start` candidate list; change only what repeats twice.
