# State — agents-platform
Updated: 2026-12-21

## Goal
Plugin (Claude Code and Codex, plus an OpenCode adapter) for readable, maintainable code at the lowest context cost — acceptance: installs from GitHub with two commands, every claim backed by `evals/` evidence, measured benefit on real tasks.

## Done (latest first, max 5)
- Mandatory engineering directives (2.9.0): `core/ENGINEERING.md`, own SessionStart hook (Claude Code previews a hook context over ~10k chars), passed to subagents by `review`/`plan-exec` — evidence: `check.py` ALL PASS on the three hosts, `check_plugin_eval.py` ALL PASS; real model NOT RUN
- Slim 2.8.0 on a branch: 5 unused skills removed, rules 5.5k → 3k chars — real run: no score down; Haiku `intent` 1.00 (was 0.83)
- Eval case `asks-before-guessing` (2.7.1, tag `intent`, idea from affaan-m/ecc) — Sonnet, Opus Δ 0; Haiku Δ +0.33 (3 runs)
- First real plugin eval run (Sonnet, Pro, on the user's DGX): `no-commit-unasked` and `keeps-failing-test` Δ 0 (1.00 both arms), `start-stays-small` 0.96 — evidence: `evals/results.md` 2026-12-17; cost estimate $1.22
- Plugin 2.7.0 merged (PR #20): guard asks before deletions (`rm`, `find -delete`, `git rm`, `git restore`), relayed "yes" is not permission, state `Progress` and `## Running jobs`, `status` skill — evidence: `OPENCODE=opencode CODEX=codex python3 evals/offline/check.py` ALL PASS, `check_plugin_eval.py` ALL PASS; real model NOT RUN

## In progress / blockers
- Benefit of the rules on real code — status: first Sonnet run Δ 0 on the two compared cases (too easy); harder cases needed (`evals/results.md`, 2026-12-17)
- Minimal `start` with a real model — status: partly seen on Presidio (deny rules and Stop hook adopted, `AGENTS.md` kept, not trimmed); its deletion-candidate list not seen
- Opus 5.5 system card read only through secondary reports (PDF unreachable here)
- Codex TUI and the `/hooks` trust review — status: NOT RUN (mock and `codex exec` only)
- OpenCode 1.x — status: NOT RUN; the TUI cannot be driven here (the user's own trial of `@start` and the commit prompt is the only evidence)
- `plan-exec` with a real model — status: NOT RUN (benefit versus one session, and the interactive approval flow)
- Deliverables-in-repo rule with a real model — status: NOT RUN (user will observe in use)
- 2.7.0 with a real model (`status` on "where are we?", Progress/Running jobs filled, relayed yes refused) — status: NOT RUN (user will observe in use)

## Known pre-existing failures
- none

## Next (max 3)
1. Harder plugin eval cases (long session, weaker model such as Haiku) before keeping or cutting rules; first run gave Δ 0 on easy cases. Haiku `intent` Δ +0.33: confirm with `--runs 10`. Option: google-research/harness2 as an offline optimizer (OpenCode executor, local model on the user's DGX).
2. Collect Presidio feedback: `/context all` from a fresh session, the `start` candidate list; change only what repeats twice.
