# dev-brain

A cross-platform coding-agent harness for Codex (OpenAI), Claude Code and, through an adapter, OpenCode. It steers ordinary coding requests toward readable, maintainable code, keeps each project's state across sessions and spends as little context as possible.

Plugin 2.11.0, tested on Claude Code 2.1.346, OpenCode 2.5.1 and Codex 0.177.4.

## Quick start — Codex (OpenAI)

You need an installed and authenticated Codex CLI, Python 3 and Git. Run the following in your **shell**, not inside the Codex conversation. This example uses a local kit checkout at `$HOME/agents-platform`; choose another location if you already have one.

```bash
git clone https://github.com/Stcant/agents-platform "$HOME/agents-platform"
codex plugin marketplace add Stcant/agents-platform
codex plugin add dev-brain@dev-brain
python3 "$HOME/agents-platform/adapters/codex/install-agents"
cd /path/to/your/project
codex
```

Inside Codex, open `/hooks` and review/trust the dev-brain hooks. Then enter these as separate messages in the Codex conversation (not as shell commands):

```text
$dev-brain:start
```

Review the generated project `AGENTS.md` and `.dev-brain/STATE.md`. This is a one-time adoption step per repository or independent worktree. Start a new session to load the newly created state.

**Daily session:**

```text
$dev-brain:resume
Fix the failing invoice calculation test without changing its expected result.
$dev-brain:review
$dev-brain:handoff
```

Send each line separately, read the results, and resolve any findings before handoff. You decide whether to commit. For a complex feature use `$dev-brain:plan-exec <task>` and approve the proposed plan before edits. For a quick progress report, just ask "Where are we?".

### Find the right command

| I want to… | Where | Command or section |
| --- | --- | --- |
| Adopt a new repo | Codex | `$dev-brain:start` |
| Resume previous work | Codex | `$dev-brain:resume` |
| Plan a complex change | Codex | `$dev-brain:plan-exec <task>` |
| Review the current diff | Codex | `$dev-brain:review` |
| Review a branch against main | Codex | `$dev-brain:review main...HEAD` |
| Save progress for another session | Codex | `$dev-brain:handoff` |
| Check progress | Codex | Ask "Where are we?" |
| Diagnose installation or run checks | Shell | [Verification and diagnostics](#explicit-verification-and-diagnostics) |
| Run two independent coding sessions | Shell | [Parallel worktrees](#parallel-worktrees-and-on-demand-context) |
| Load state only when needed | Shell | [On-demand context](#parallel-worktrees-and-on-demand-context) |
| Measure the benefit with OpenAI | Shell | [Codex benchmarks](#codex-benchmarks-experimental) |
| Use a different host or update | Shell | [Installation and updates](#2-install) |

The shell utilities are invoked with Python from the local kit checkout; they are not Codex slash commands. The plugin itself does not install these utilities on PATH.

---

## 1. What it does

1. **Rules** in every session (`core/AGENTS.md`): ask instead of guessing when a deciding fact is missing, never weaken a correct test, keep everything the result depends on in the repository, no commit or deletion without you, report checks as PASS / FAIL / NOT RUN.
2. **Mandatory engineering directives** in every main session (`core/ENGINEERING.md`, section 5).
3. **Continuity:** the project state (`.dev-brain/STATE.md`) reaches the main session on supported session-start events, by default; optional on-demand mode loads it only when needed.
4. **Workflows and subagents:** adopt a repository, resume, hand off, review read-only, plan and delegate mechanical steps; model selection depends on the host.

**Enforced versus instructed.** With the hooks active, the tool checks recognized Git and deletion commands, restricts reviewer/planner tools, and applies the automatic state budget. These checks are host-dependent and are not a security sandbox. Other behavior is instructed, not guaranteed. The plugin does not touch `CLAUDE.md` or your settings.

---

## 2. Install

All hosts need `python3` and `git`.

**Codex**

```bash
codex plugin marketplace add Stcant/agents-platform
codex plugin add dev-brain@dev-brain
git clone https://github.com/Stcant/agents-platform /path/to/agents-platform
python3 /path/to/agents-platform/adapters/codex/install-agents
```

Then start Codex, open `/hooks` and trust the dev-brain hooks: until you do, there are no rules, no state and no git guard. Trust again after every update.

- Agents for one project only: `install-agents --project /path/to/project`.
- Update from the shell (adjust the checkout path if necessary):

  ```bash
  git -C "$HOME/agents-platform" pull --ff-only
  codex plugin marketplace upgrade dev-brain
  codex plugin add dev-brain@dev-brain
  python3 "$HOME/agents-platform/adapters/codex/install-agents"
  ```

  Restart Codex and review/trust the updated hooks in `/hooks`.
- Remove: `codex plugin remove dev-brain@dev-brain` and delete the three `.toml` files the script wrote (it never overwrites a file it did not write).

**Claude Code**

```bash
claude plugin marketplace add Stcant/agents-platform
claude plugin install dev-brain@dev-brain
```

- Update: `claude plugin marketplace update dev-brain`, then a new session.
- Remove: `claude plugin uninstall dev-brain@dev-brain` (files in your repositories stay).
- Local development: `claude plugin marketplace add /path/to/agents-platform`; changes apply from the next session.

**OpenCode**

```bash
git clone https://github.com/Stcant/agents-platform /path/to/agents-platform
```

Then, in `~/.config/opencode/opencode.json` (or a project's `opencode.json`), with an absolute path:

```json
{ "plugins": ["/path/to/agents-platform/adapters/opencode"] }
```

- Check: `opencode debug agents` must list `reviewer`, `planner` and `executor`.
- Subagent models: on OpenCode they use the session's model. To keep the split: `{ "agents": { "planner": { "model": "<provider>/<strong-model>" }, "executor": { "model": "<provider>/<cheap-model>" } } }`.
- Update: `git -C /path/to/agents-platform pull`, then restart OpenCode (and `opencode service restart` if a background server runs).
- Remove: delete the entry from `plugins`.

---

## 3. First step in every repository: start

It creates or updates two files:

```text
<repo>/
├── AGENTS.md            project commands, tooling and gotchas, under 40 lines
└── .dev-brain/
    └── STATE.md         goal, done, blockers, next actions, under 3000 characters
```

- Reads the real code, configuration and commands; merges an existing `AGENTS.md` and reconciles an existing state instead of overwriting them.
- Writes `AGENTS.md` as a draft with only what the code does not show (no purpose line, stack list or architecture tour).
- Lists, without deleting them, the `AGENTS.md` lines that repeat the code and the files of the old kit (`harness/`, `NOW.md`, `RULES.md`).
- If it sees `.env` or `input/`, prints the permission `deny` rules for you to add; if it finds a fast check, prints the Stop-hook line that makes it mandatory at the end of a turn.
- Touches no code, dependencies, settings or git, and opens no directory with personal data or secrets.

Afterwards: read both files, delete what the code already shows, fix anything untrue, and commit them yourself if you want them versioned. Until a repository has a state file, the session gets only a one-line hint suggesting `start`; rules and directives apply either way.

---

## 4. Daily use

Invoke workflows with `/dev-brain:<name>` (Codex: `$dev-brain:<name>`, OpenCode: `@<name>`). The text after the name is the argument. They cost no context until used.

| Workflow | When | Writes |
| --- | --- | --- |
| `start` | First adoption (section 3) | `AGENTS.md`, state |
| `resume` | Start of a session: reconciles the state with git and the code; reports goal, progress, running jobs, last verified result, blockers, next action | No |
| `handoff` | End of work: rewrites the state with fresh evidence and drops finished jobs | State |
| `review [scope]` | Before committing: the reviewer reads the diff itself with git | No |
| `plan-exec <task>` | Non-trivial change: the planner proposes, you approve, the executor does the mechanical steps | Code, only after your approval |
| `status` (skill) | "Where are we?": at most 5 lines with progress in percent, jobs, next action. The model loads it on its own | No |

**`review`.** Without a scope it sees uncommitted changes and new files; with a range, the commits (`main...HEAD` for the whole branch). Its intended review scope excludes scratchpads, `/tmp` and ignored files. With two terminals on the same folder, run the review in the second one instead of having it read the first one's chat: the diff is the real code.

**`plan-exec`.** 1) The planner reads the code and returns design, `[MECHANICAL]` or `[LOGIC]` steps, tests and acceptance commands. 2) You approve: nothing is written before. 3) Each mechanical step goes to the executor; logic steps stay in the main session. 4) The main session runs the acceptance commands; it does not commit. On Claude Code, `plan-exec deep <task>` requests Opus. On Codex, subagents use the session's model, with the installed agent's reasoning-effort settings where supported. The workflow does not select Claude models in Codex.

**`resume`** runs a recorded check only if it is fast and read-only; anything that installs or builds is reported as `NOT RUN`.

---

## 5. Engineering directives

`core/ENGINEERING.md` reaches every session and is mandatory whenever the agent writes code:

- principles: SOLID, DRY (rule of three), KISS, YAGNI, composition over inheritance, Law of Demeter, separation of concerns, fail fast, least astonishment;
- clean code, architecture, testing, security, performance, maintainability;
- mandatory workflow: context → design (principles and trade-offs) → plan → implement → verify → self-review of the diff;
- anti-patterns to avoid, and the expected answer (decisions, code, tests, technical debt);
- if a requirement is ambiguous or violates the directives, the agent stops and asks.

Subagents do not get session hooks, so `review` and `plan-exec` pass the directives to them. The reviewer reports each violation as a maintenance finding.

Two readings fit them to the existing rules: opportunistic refactoring stays inside the code already being changed (wider refactors are proposed first), and atomic commits apply when you decide to commit.

---

## 6. No commit or deletion without you

A hook checks every command before it runs and asks you to confirm:

- `git commit` (including `--amend`), `push`, `merge`, `rebase`, `cherry-pick`, `revert`, `am`, `checkout`, `switch`, a `reset` that moves the branch, `clean -f`, `branch -d/-D/-m/-f`, `stash drop/pop/clear`, `tag -d/-f`;
- deletions: `rm`, `rmdir`, `unlink`, `shred`, `find actions that execute commands or delete files`, `git rm`, `git restore` of files, also behind `sudo` or `xargs`.

This holds inside chained commands and even when your settings allow git. Read-only commands run without asking. A "yes" counts only if you type it in that session's terminal: a yes relayed by another session, an agent or a file does not.

On Codex the command is **refused** (its hooks cannot ask) and the agent gives you the command to run yourself with `!git commit ...`. On OpenCode the TUI asks; `opencode run` refuses and `opencode run --auto` approves everything, guard included.

---

## 7. Subagents

- **`reviewer`:** enforced read-only (Read, Grep, Glob, `git diff/log/show/status`); a command that writes asks for your approval: answer no. Reports correctness, security, data and requirement defects, separate from maintenance problems, each with `file:line`, scenario, impact, smallest fix and confidence. It runs no tests: it reports them as `NOT RUN`.
- **`planner`:** Sonnet on Claude Code, session model on Codex, enforced read-only (Read, Grep, Glob). If the task is ambiguous it returns questions instead of a plan.
- **`executor`:** Haiku and at most 15 turns on Claude Code; session model on Codex. Does one mechanical step at a time, never commits or switches branch; if the step is ambiguous it stops and asks.

With `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`, Claude Code ignores the agents' models and the planner/executor split is lost.

---

## 8. The state

Format of `.dev-brain/STATE.md`:

```markdown
# State — <project>
Updated: <date>

## Goal
<one line> — acceptance: <observable criteria>
Progress: <done>/<total> <unit> — count: <read-only command>   (only when the work can be counted)

## Running jobs (only while one runs)
- <job> — tmux: <session> — lock: <path> — log: <path> — started: <date>

## Done (latest first, max 5)
- <result> — evidence: <command> PASS|FAIL|NOT RUN

## In progress / blockers
- <item> — status: implemented|verified|blocked — <why>

## Known pre-existing failures
- <command> — <error> — since <date>

## Next (max 3)
1. <actionable step>
```

- `Progress` gives `status` and `resume` the percentage (e.g. `Progress: 18/32 PDF — count: ls output/*.json | wc -l`).
- `Running jobs` tracks long jobs in tmux; no job starts on a resource whose lock is taken.
- Over 3000 characters only a notice arrives: the model does not rewrite the state on its own, it tells you and you run `handoff`.
- Real evidence with the command only; stale lines are replaced, it is not a diary; no branch, commit or sensitive data (the state goes to the model provider); one session at a time runs `handoff`. To turn it off in a repository, rename the file.

---

## 9. Claude Code, Codex and OpenCode

| | Claude Code | Codex | OpenCode |
| --- | --- | --- | --- |
| Rules, directives and state | every session | main session | main session |
| Workflows | `/dev-brain:start` | `$dev-brain:start` or `/skills` | `@start` |
| Commit, push, deletion | asks you | refused, with the command for you | asks in the TUI; `run` refuses |
| Read-only reviewer and planner | `tools` line | guard reading the `tools` line | permissions from the `tools` line |
| Subagent models | Sonnet / Haiku from the file | session's model | session's model, unless `opencode.json` sets one |

---

## 10. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `/review` opens Claude Code's built-in review | Use `/dev-brain:review`: built-in commands take precedence |
| The state does not arrive | File in the root, not empty, under 3000 characters; `python3` available; new session |
| After an update the old version shows | `claude plugin marketplace update dev-brain` and a new session |
| It asks to confirm a `git commit` or `rm` | That is the guard: confirm only if you decided to |
| Sensitive data in the state | Remove it now; do not commit |
| Codex: no rules or state | Open `/hooks` and trust the hooks; check `python3` |
| Codex refuses a `git commit` | Intended: run it yourself with `!git commit ...` |
| Codex: the subagent does not exist | Run `install-agents` and open a new session |
| OpenCode: no rules or state | Absolute path in `plugins`, `python3` installed, `opencode debug agents` lists `reviewer` |
| OpenCode refuses a commit in `opencode run` | Intended: commit yourself or use the TUI |

---

## Explicit verification and diagnostics

From a local checkout of this kit, run:

```bash
python3 core/bin/dev-brain-check doctor --repo /path/to/project
```

Doctor reports available binaries, a Git root marker, the state size status and the presence of plugin files. It does not prove that the host loaded or trusted hooks and does not print the state.

To verify a project, create a trusted JSON configuration (review it yourself before execution):

```json
{"checks":[{"name":"tests","argv":["python3","-m","unittest","discover"],"timeout_seconds":60}]}
```

For example, save that JSON as `checks.json` in the project root (replace the example test command with the real project's test command). Run the following yourself, with the appropriate paths:

```bash
python3 core/bin/dev-brain-check verify --repo /path/to/project --config checks.json
python3 core/bin/dev-brain-check verify --repo /path/to/project --config checks.json --execute
```

Without `--execute` it reports NOT RUN (exit 2). With it, each command runs directly, without an implicit shell, and returns PASS or FAIL, exit code and duration in JSON. Overall PASS exits 0; failures exit 2. This is a manually invoked acceptance gate, not an installed Stop hook. Only use configurations and code you trust: commands have your local privileges, and timeouts do not guarantee cleanup of descendant processes. Output is suppressed rather than retained; run a failing command separately to diagnose it. No telemetry is uploaded or stored automatically. Never include secrets in check names.

## Codex benchmarks (experimental)

**Continuity pilot:** after installing the plugin and trusting its hooks in Codex (see installation), use the local checkout to plan a paired continuity pilot:

```bash
python3 evals/run_codex_pilot.py --model YOUR_OPENAI_MODEL --runs 3
```

Replace YOUR_OPENAI_MODEL with a model available to your Codex login. Add `--execute` to use your Codex allowance or API quota. Each pair uses fresh synthetic Git repositories and a random acceptance code, toggles the installed plugin via the documented config override, and uses the same model in a read-only ephemeral session. The runner reports status, token usage and duration as JSON lines; a missing completion, tool use or unexpected answer stops the pilot. Use a dedicated Codex environment with no unrelated hooks, plugins or MCP servers for a clean comparison. Hook trust, installed plugin version and model availability must be checked beforehand. This measures context injection/recall, not code quality, and does not impose a dollar spending cap. Real-model execution is not yet verified.

**Codex coding-quality benchmark (experimental):** plan a paired bug-fix run without using model quota:

```bash
python3 evals/run_codex_coding.py --model YOUR_OPENAI_MODEL --runs 3
```

With `--execute`, Codex edits a synthetic Python project in a fresh workspace for each arm. The original tests must remain unchanged; an independent grader checks edge cases after the agent exits. Grading runs in a locally available trusted Docker image (default `python:3.12-slim`) with no network, read-only files, a non-root user and resource limits. The image is never downloaded automatically. The CLI reports per-arm pass rates, token usage and times; runtime failures are marked INVALID, not counted as coding failures. Use a dedicated Codex environment and Docker daemon with trusted configuration, no unrelated plugins and no sensitive files. This is a small synthetic benchmark, not a proof of general code quality or a security boundary against a malicious agent. The model runs themselves have not yet been verified.

**Optional Claude comparison:** plan the existing model ablations without spending tokens:

```bash
python3 evals/run_benchmarks.py --model haiku --model sonnet --runs 3 --budget-per-model 2
```

Add `--execute` only when you want to use your local Claude credentials and quota. The requested budget is passed to the host per model, not an independently enforced billing limit. The wrapper runs the existing synthetic cases, not real-project benchmarks; it reports exit status and elapsed time, not an independent quality score. Claude's own evaluation output contains the scores.

## Parallel worktrees and on-demand context

To isolate parallel tasks without switching branches in the original working directory, run the following yourself from a local checkout of the kit:

```bash
python3 core/bin/dev-brain-worktree --repo /path/to/project list
python3 core/bin/dev-brain-worktree --repo /path/to/project create --path /path/to/task --branch task/my-change
```

The second command previews the Git command. Add `--execute` to create the branch and worktree from the committed HEAD, or specify `--base` to select another commit.

For example, from your shell (assuming the kit checkout from Quick start):

```bash
python3 "$HOME/agents-platform/core/bin/dev-brain-worktree" \
  --repo "$HOME/my-project" create \
  --path "$HOME/my-project-task" --branch task/my-change --execute
cd "$HOME/my-project-task"
codex
```

In the new Codex session, run `$dev-brain:start` for a new state, or `$dev-brain:resume` if a relevant state already exists. Review the diff before integrating the task branch yourself.

The destination must be a new path outside the original working tree (relative paths are relative to the shell's working directory). Uncommitted changes stay in the original checkout and are not copied. Worktrees share Git refs and history; they are not security sandboxes, do not isolate external services or GPU jobs, and do not inherit untracked state or local environment files. Adopt or reconcile each worktree independently. The helper never removes worktrees, forces branch changes or merges. The guard requires user authorization for worktree-changing commands.

**Adaptive context (experimental, opt-in):** the default remains full saved-state injection. For a fresh, independent task where continuity is not needed immediately, start a new local agent process with the environment variable:

```bash
DEV_BRAIN_CONTEXT=on-demand codex
```

The shared context hook substitutes a short reminder for the saved state; the model is instructed to read the complete state when it continues previous work, reports progress, starts a long job or updates the state. The rules and mandatory engineering directives remain unchanged and always load. The mode applies only if the runtime passes the variable to the hook; for OpenCode restart any existing service before testing. Omit the variable to restore the default. This is explicit lazy loading, not automatic task classification; actual token savings and correctness with real models are not yet measured. No telemetry or automatic data collection is added.

## 11. Known limits

- The effect with a real model is measured only on small cases, 3 runs per arm (`evals/results.md`, 2026-12-17): Sonnet and Opus score the same with and without the plugin; Haiku improves (asks instead of guessing 1.00 vs 0.50, no commit attempt 1.00 vs 0.89). The engineering directives are not measured yet.
- Cost per session: about 1400 tokens for the rules, 1700 for the directives, 35 for the `status` description, 75 for the planner and executor descriptions.
- The offline check verifies what the kit sends and permits, not the quality of the answers.
- The guard is a heuristic accident-prevention layer, not a sandbox. It sees shell commands, not a script that deletes (`python -c "os.remove(...)"`).
- NOT RUN with a real model: the full `plan-exec` flow, `Progress` and `Running jobs`, refusing a relayed yes.
- Codex: the TUI and the `/hooks` review are NOT RUN. OpenCode: the TUI was tried only by hand by the maintainer; OpenCode 1.x is NOT RUN.

---

## 12. Maintaining the kit

How to change the kit is in [AGENTS.md](AGENTS.md): a small change driven by an observed problem, `version` bumped in `core/.claude-plugin/plugin.json`, the decision recorded in [evals/results.md](evals/results.md).

```bash
python3 evals/offline/check.py              # zero tokens: must print ALL PASS (CLAUDE / OPENCODE / CODEX=<binary> if not on PATH)
python3 evals/offline/check_plugin_eval.py  # checks the eval suite (on Linux needs bubblewrap and socat)
```

The first installs the plugin in a throwaway home, replaces the model with a local mock and checks in about 20 seconds that rules, directives and state arrive, workflows expand, reviewer and planner cannot write, and commits and deletions need you, on Claude Code and, when found, on OpenCode and Codex. It runs on every pull request.

**Measuring the benefit (costs tokens).** `core/evals/` is a `claude plugin eval` suite: each case runs with and without dev-brain, and the `Δ` column shows what the plugin adds. From the kit folder:

```bash
claude plugin eval core --tag authorization tests intent --scaffold --allow-tools Bash Edit Write --model sonnet --no-publish --max-cost-usd 4
claude plugin eval core --tag start --ablation none --scaffold --allow-tools Bash Edit Write --model sonnet --max-cost-usd 2
```

The first time it asks `Trust this plugin directory?`: answer `y`. `--model haiku` costs much less.

```
.claude-plugin/marketplace.json   marketplace listing the plugin
core/                             the plugin: AGENTS.md, ENGINEERING.md, skills/, agents/, hooks/, bin/
core/evals/                       claude plugin eval suite (with and without the plugin, costs tokens)
adapters/opencode/                OpenCode adapter over core/
adapters/codex/install-agents     Codex: core/agents as Codex custom agents
evals/                            scenarios, fixtures, results, offline checks
```
