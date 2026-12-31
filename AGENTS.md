# Maintaining dev-brain

This repository is a plugin marketplace with one plugin, `dev-brain`, in `core/`, built for Claude Code and installable in Codex, with an adapter for OpenCode in `adapters/opencode/`. It is not an application.
Its primary goal is readable, maintainable code across languages and frameworks. Workflows and saved state support that goal.

## What belongs where

- `core/AGENTS.md` — the global rules, injected into every session by the `SessionStart` hook. Keep it short: only instructions that change default behavior.
- `core/ENGINEERING.md` — the user's mandatory engineering directives (SOLID, clean code, testing, security, workflow, anti-patterns, expected output), injected into every main session by its own `SessionStart` hook, `core/bin/dev-brain-directives`. They are the user's standard, not a measured rule: do not trim them without the user. They are a separate hook because Claude Code shows only a 2 KB preview of a hook context above about 10,000 characters. `review` and `plan-exec` pass them verbatim to the subagents, which do not get session hooks.
- `core/skills/` — Agent Skills. User-invoked workflows (`start`, `resume`, `handoff`, `review`, `plan-exec`) set `disable-model-invocation: true`, so they cost no context until invoked; `status` is loaded by the model when relevant.
- `core/agents/` — `reviewer` and `planner` are read-only and `executor` edits but never commits; each file's `tools` line is the enforcement and its `model` line the cost choice (planner Sonnet, executor Haiku). Each agent's description is paid in every session: keep it one sentence.
- `core/hooks/hooks.json` + `core/bin/dev-brain-context` — inject rules and the project state (3000-character budget).
- `core/bin/dev-brain-worktree` — user-invoked preview/create/list helper for isolated Git worktrees; never automatically remove or force a worktree. The context hook supports the explicit `DEV_BRAIN_CONTEXT=on-demand` mode for saved state only; directives stay mandatory.
- `core/bin/dev-brain-guard` — `PreToolUse` hook that answers "ask" for git commands changing history, branches or the remote and for commands deleting files ("deny" on Codex, which cannot ask); keep its list in sync with the Authorization rules in `core/AGENTS.md`. When the host names the running agent it also denies shell commands and edits outside that agent's `tools` line: this is the only per-agent enforcement Codex has.
- `adapters/opencode/index.ts` — OpenCode has no plugin marketplace, so this one file runs `dev-brain-context`, `dev-brain-directives` and `dev-brain-guard`, registers `core/skills` and builds every agent in `core/agents/*.md` (prompt and `tools`; `model` and `maxTurns` have no OpenCode equivalent). It holds no rule of its own: change the rule in `core/`, not here. Its one extra line of policy is the denial of redirections for agents whose shell is limited to named commands (the reviewer), which OpenCode's shell matcher does not parse.
- Codex reads the same marketplace, hooks and skills. `core/skills/*/agents/openai.yaml` is Codex's form of `disable-model-invocation: true`: keep one next to every workflow. `adapters/codex/install-agents` writes `core/agents/*.md` as Codex custom agents, since a Codex plugin cannot bring agents.
- `core/.claude-plugin/plugin.json` — bump `version` on every change so installed copies refresh. `.claude-plugin/marketplace.json` at the root lists the plugin.
- `evals/` — scenarios, measured results, and `offline/check.py` with `offline/mock_model.py`, a zero-token check against the real Claude Code, OpenCode and Codex binaries. The OpenCode TUI cannot run here; only the maintainer's own trial covers it.
- `core/evals/` — the `claude plugin eval` suite (with and without the plugin, real model, costs tokens). It must sit below the plugin folder, so it ships with the plugin; it costs no context. `evals/offline/check_plugin_eval.py` proves at zero tokens that each grader passes on the right behavior and fails on the wrong one: run it after changing a case.

## Changing the harness

1. Run the relevant scenarios in `evals/scenarios/` against the current version and record the baseline.
2. Make the smallest change that addresses an observed failure.
3. Re-run the same scenarios, and `python3 evals/offline/check.py`.
4. Keep the change only if it improves a scenario or removes a real cost. Delete instructions that do not change behavior.
5. Record the result in `evals/results.md`: date, change, evidence, limits. Keep it a log of decisions, not of sessions.

Never add rules by intuition alone. A rule that the model already follows is pure context cost.

## Constraints

- All kit content, every Markdown file and all documentation are in English, with no Italian anywhere (the user's mandatory rule). `README.md` is the only user manual: keep it slim and do not add a second one.
- Runtime dependencies: Claude Code, Codex or OpenCode, `python3`, `git`.
- Skills and rules stay in standard formats (`AGENTS.md`, `SKILL.md`) with no absolute paths, so another agent is supported with an adapter instead of a rewrite. Host-specific code stays limited to `adapters/`, except what a host must find inside the plugin (`core/skills/*/agents/openai.yaml` for Codex).
- Do not duplicate a rule or template across files: `core/` holds each once.
- Do not copy project facts (stack, commands, state) from a destination repository into this source repository.
