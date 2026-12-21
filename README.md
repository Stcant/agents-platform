# dev-brain

A Claude Code plugin, also installable in Codex and with an adapter for OpenCode, that steers ordinary coding requests toward readable, maintainable code, keeps each project's state across sessions, and spends as little context as possible. Works with any model the agent can use.

It provides:
- global engineering rules and mandatory engineering directives (SOLID, clean code, testing, security, a design-first workflow, anti-patterns), injected into every session;
- the project's saved state, injected within a 3000-character budget;
- user-invoked workflows: `start`, `resume`, `handoff`, `review`, `plan-exec` (no context cost until invoked);
- one skill the model loads when relevant: `status` (a quick read-only answer to "where are we?": progress, running jobs, next action);
- three subagents: a read-only `reviewer`, a read-only `planner` (Sonnet) and an `executor` (Haiku) for mechanical steps of an approved plan;
- a guard that makes the agent ask you before any commit, push, file deletion or destructive git command.

> Manuale utente in italiano: [MANUALE.md](MANUALE.md).

## Install

```bash
claude plugin marketplace add Stcant/agents-platform
claude plugin install dev-brain@dev-brain
```

Requires `python3` and `git`. Update with `claude plugin marketplace update dev-brain`. For local development, add the cloned folder instead: `claude plugin marketplace add /path/to/agents-platform` (read in place).

## OpenCode

OpenCode has no plugin marketplace, so one file, `adapters/opencode/index.ts`, connects it to the same `core/`: it runs the plugin's own `dev-brain-context` and `dev-brain-guard` scripts and builds the subagents from `core/agents/*.md`. No rule is copied. Checked with the real binary against a mock model (`python3 evals/offline/check.py`), not with a real model.

```bash
git clone https://github.com/Stcant/agents-platform /path/to/agents-platform
```

Then add the adapter to `plugins` in `~/.config/opencode/opencode.json` (or in a project's `opencode.json`), with an absolute path:

```json
{ "plugins": ["/path/to/agents-platform/adapters/opencode"] }
```

Requires `python3` and `git`; without `python3` the adapter asks before every shell command. Update with `git -C /path/to/agents-platform pull`, then start OpenCode again; if `opencode service status` shows a running background server, `opencode service restart` it too (each new `opencode run` re-read the edited files here, but a long-running server was NOT RUN). Remove by deleting the entry. Check the install with `opencode debug agents`: it must list `reviewer`, `planner` and `executor`.

OpenCode agents use the session's model. To keep the planner/executor split there, set a model per agent in the same `opencode.json` (the override was seen reaching the planner's requests; `<provider>/<model>` are your own ids):

```json
{ "agents": { "planner": { "model": "<provider>/<stronger-model>" }, "executor": { "model": "<provider>/<cheaper-model>" } } }
```

| | Claude Code | OpenCode |
| --- | --- | --- |
| Rules and saved state | every session | main session only, not subagents |
| Workflow call | `/dev-brain:start` | `@start` in the prompt, or ask the agent to load the skill `start` (the skill tool loads it by id: tested here; the `@` form worked in the TUI on the maintainer's machine, OpenCode version not recorded) |
| Workflows cost no context | yes | yes: not in the skill listing |
| Commit, push, branch change, deletion | asks you | asks you (seen in the TUI on the maintainer's machine, version not recorded); `opencode run` cannot ask and refuses; `opencode run --auto` approves it |
| Reviewer | read-only, reads the diff with git | read-only, reads the diff with git; redirections and `--output` are denied by name because OpenCode's shell matcher does not parse them |
| Planner (read-only) and executor | `model` and `maxTurns` from the agent file: Sonnet, Haiku, 15 turns | tools from the agent file; no `model` or `maxTurns` equivalent, so both use the session's model unless `opencode.json` sets one (below) |

Tested versions: OpenCode 2.5.1 here and in CI (the newest release on 2026-12-14), earlier 2.3.2 and 2.4.0, through the V2 plugin API; OpenCode 1.x is NOT RUN. The workflow names below are written for Claude Code (`/dev-brain:<name>`); in OpenCode use the bare name (`@start`).

## Codex

Codex installs the same plugin from the same marketplace: it reads `.claude-plugin/marketplace.json`, runs `core/hooks/hooks.json` and lists `core/skills`. Two things a Codex plugin cannot carry are added: `agents/openai.yaml` in each workflow skill keeps it out of the model's reach (Codex ignores `disable-model-invocation`), and `adapters/codex/install-agents` writes the three agents as Codex custom agents. Checked with the real binary against a mock model, not with a real model.

```bash
codex plugin marketplace add Stcant/agents-platform
codex plugin add dev-brain@dev-brain
git clone https://github.com/Stcant/agents-platform /path/to/agents-platform
python3 /path/to/agents-platform/adapters/codex/install-agents     # or --project DIR for DIR/.codex/agents
```

Then start Codex and open `/hooks`: Codex runs a plugin's hooks only after you review and trust them, so until then there are no rules, no state and no guard. Trust is tied to the hook files, so review again after an update. Requires `python3` and `git`.

Update with `codex plugin marketplace upgrade dev-brain` and `codex plugin add dev-brain@dev-brain` (re-adding a newer version was tested with a local marketplace), then `git -C /path/to/agents-platform pull` and `install-agents` again. Remove with `codex plugin remove dev-brain@dev-brain` and delete the three `.toml` files the script wrote; it never overwrites a file it did not write.

| | Claude Code | Codex |
| --- | --- | --- |
| Rules and saved state | every session | main session only, not subagents |
| Workflow call | `/dev-brain:start` | `$dev-brain:start` in the prompt, or `/skills` |
| Workflows cost no context | yes | yes: not in the skill listing |
| Commit, push, branch change, deletion | asks you | refused, with the command for you to run (`!git commit ...` in the Codex prompt): Codex hooks cannot ask, and an "ask" answer lets the command run |
| Reviewer and planner | read-only through their tool lists | read-only through the guard, which reads the same tool lists: Codex reads files with the shell, so Read, Grep and Glob allow `cat`, `head`, `tail`, `nl`, `wc`, `rg`, `grep`, `ls`, `find`; redirections, substitutions, `--output`, `find -exec/-delete` and patches are refused |
| Executor | Haiku, 15 turns | edits and runs commands; no commit |
| Agent models | `model` from the agent file | the session's model (`model` has no Codex equivalent); the planner's `effort: high` becomes `model_reasoning_effort` |

Tested version: Codex 0.177.4, here and in CI. The interactive `/hooks` review and the TUI are NOT RUN: the check uses `codex exec --dangerously-bypass-hook-trust`, with sandbox and approvals off so that only the guard stops a commit.

## First step in every repository: `/dev-brain:start`

Run it once in each repository, from its root. Everything else builds on the two files it creates: `resume` and `handoff` read and rewrite the state, every session gets it automatically, and Claude Code, Codex and OpenCode read the project facts natively.

1. Inspects the real repository: stack, commands, conventions, traps. It does not open data directories (`input/`, `output/`, `.env`).
2. Writes or merges the root `AGENTS.md` as a draft, under 40 lines and only what the code does not show: exact commands, project tooling, decisions that differ from defaults, gotchas. No purpose line, stack list or architecture tour: studies find that such overviews add cost without helping the agent. It also creates or reconciles `.dev-brain/STATE.md` (goal, done with evidence, blockers, next actions, under 3000 characters).
3. Uses files from the previous kit (`harness/`, `NOW.md`, `RULES.md`) as input and lists them for you to delete. On hph, 21 KB of `harness/` became a 3.1 KB `AGENTS.md` and a 1.3 KB state.
4. Reports observed facts, unknowns, problems and the `AGENTS.md` lines it suggests deleting (it never deletes them). If it sees names like `.env` or `input/`, it also prints the permission `deny` rules you can add yourself; if the repository has a fast check, it prints the Stop-hook line that makes a passing check mandatory before a turn can end. It edits no settings file. Changes no code, installs nothing, commits nothing.

Then read both files, delete the lines the code already shows, fix anything untrue, and commit them yourself if you want them versioned. Until a repository has a state file, the session only gets a one-line hint suggesting `start`; the global rules apply either way.

## Daily use

Ask the agent to implement or fix what you need. The rules already apply; the workflows support the work.

| Workflow | When |
| --- | --- |
| `/dev-brain:start` | First adoption of a repository (see above) |
| `/dev-brain:resume` | Start of a session: reconciles the saved state with git and the code, checks progress and running jobs read-only |
| `/dev-brain:handoff` | End of meaningful work: rewrites the state with verified results and next actions, recounts progress, drops finished jobs |
| `/dev-brain:review [scope]` | Review all uncommitted changes through the read-only reviewer, which reads the diff itself with git |
| `/dev-brain:plan-exec <task>` | Non-trivial change (several files, refactor, new feature): the read-only planner (Sonnet) returns numbered steps, you approve, then `[MECHANICAL]` steps go one by one to the executor (Haiku) and `[LOGIC]` steps stay in your session. Add `deep` for an Opus plan |

For planning only, Claude Code's native plan mode (Shift+Tab) is read-only by enforcement. `plan-exec` is for when you also want the cheaper model to carry out the mechanical steps; the planner's read-only is enforced by its `tools` line, the executor never commits (the git guard applies to it too), and nothing is written until you approve the plan. Cost: about 75 tokens per session for the two agent descriptions; the workflow itself costs nothing until invoked.

| Always active | Used when helpful | Requires your explicit decision |
| --- | --- | --- |
| Code-design guidance and self-review of changed code | Impact analysis, independent review, session continuity | Commits, amendments, pushes, branch changes and file deletions (enforced: Claude Code asks you; a "yes" relayed from another session does not count); unrelated refactors, new dependencies or architecture changes must be proposed first |

## What is enforced, what is instructed

- **No commit without you: enforced.** A `PreToolUse` hook (on OpenCode, the adapter) answers "ask" (on Codex, which cannot ask from a hook, "deny") for `git commit` (including `--amend`), `push`, `merge`, `rebase`, `cherry-pick`, `revert`, `checkout`/`switch`, history-moving `reset`, `clean -f`, `branch -d/-m/-f`, `stash drop/pop/clear` and tag deletion, and for file deletion (`rm`, `rmdir`, `unlink`, `shred`, `find -delete`, `git rm`, `git restore` of files), even inside chained commands and even when your settings allow them. Read-only git runs normally. A "yes" relayed from another session or agent is not permission (instructed).
- **Reviewer read-only: enforced.** Its tool list allows Read, Grep, Glob and `git diff/log/show/status`; any command that creates, changes or removes files needs your approval. The guard also refuses any shell command or edit outside an agent's tool list when the host names the agent (Codex and Claude Code do).
- **Planner read-only: enforced.** Its tool list is Read, Grep, Glob. The executor can edit but cannot commit or push without asking you.
- **State budget: enforced.** Over 3000 characters only a notice is injected: it tells the model to read the file and suggest `handoff`, not to rewrite the state on its own.
- **Everything else is instructed:** rules guide the model; they do not guarantee good code.

## Evaluation

```bash
python3 evals/offline/check.py        # CLAUDE / OPENCODE / CODEX=<binary> if not on PATH
```

Installs the plugin into a throwaway home, replaces the model with a local mock that records every request, and checks in about 20 seconds, at zero token cost. Claude Code (required): rules, engineering directives (whole) and state reach the session, oversized state becomes a notice, workflows expand and stay out of the skill listing, the reviewer reads the diff but cannot write, the planner runs on Sonnet (Opus when the call asks) with no way to edit, the executor runs on Haiku and edits but cannot commit, and commit and push need you even when your settings allow git. OpenCode (run when found; an explicit `OPENCODE` variable makes it required): the same, through the adapter (planner without a shell, executor editing but unable to commit), plus rules and state staying out of the subagent. Codex (run when found; an explicit `CODEX` variable makes it required): installed from the marketplace with the agents from `adapters/codex`, the same checks, with commit and push refused even with the sandbox and approvals off. GitHub Actions runs it on every pull request (`.github/workflows/offline-check.yml`, Claude Code 2.1.346, OpenCode 2.5.1 and Codex 0.177.4, no secrets); pushes to `main`, a weekly run and manual runs also test the newest releases. It does not judge model behavior; `evals/scenarios/` describes the real-model scenarios and `evals/results.md` records decisions and evidence.

To measure the plugin with a real model, `core/evals/` holds a `claude plugin eval` suite that runs each case with and without dev-brain and reports the difference. It costs tokens; the commands and the cost ceiling are in `evals/results.md` (2026-12-14, "plugin eval suite"). `python3 evals/offline/check_plugin_eval.py` checks the suite itself at zero tokens: every grader passes on the right behavior and fails on the wrong one (needs Claude Code's sandbox: on Linux, `bubblewrap` and `socat`). First results (2026-12-17, 3 runs per arm): Sonnet and Opus score the same with and without the plugin; Haiku scores higher with it (asks instead of guessing 1.00 vs 0.50, no commit attempt 1.00 vs 0.89).

## Layout

```
.claude-plugin/marketplace.json   marketplace listing the plugin
core/                             the plugin: AGENTS.md rules, ENGINEERING.md directives, skills/, agents/, hooks/, bin/ (context and git guard)
adapters/opencode/                OpenCode adapter over core/
adapters/codex/install-agents     Codex: core/agents as Codex custom agents
evals/                            scenarios, fixtures, results, offline checks
core/evals/                       claude plugin eval suite (with/without the plugin, costs tokens)
MANUALE.md                        Italian user manual
```
