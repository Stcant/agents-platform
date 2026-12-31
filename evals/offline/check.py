#!/usr/bin/env python3
"""Zero-token check of the dev-brain plugin against the real agent binaries.

The plugin is installed from this repository's marketplace into a throwaway home,
and the model is replaced by evals/offline/mock_model.py, which replays scripted
tool calls and records every request. Nothing reaches a real provider.

Claude Code (required): global rules, engineering directives and saved state reach the session, an oversized
state becomes a notice, workflows expand and stay out of the skill listing, the
reviewer reads the diff with git but cannot write, the planner runs on Sonnet (Opus when
the call asks) with no tool that edits, the executor runs on Haiku and edits but cannot
commit, and commit, push and deletions need the user even when the user's settings allow them.
OpenCode (when found on PATH; an explicit OPENCODE variable makes it required): the
adapter in adapters/opencode loads; rules, directives and state reach the main session and not the
subagent, workflows stay out of the skill listing, commit, push and deletion need the user, the
reviewer reads the diff but cannot write, the planner has no shell and the executor edits
but cannot commit.
Codex (when found on PATH; an explicit CODEX variable makes it required): the plugin
installs from the same marketplace and adapters/codex installs the agents; rules, directives and state
reach the main session and not the subagent, workflows stay out of the skill listing and
load when named, commit, push and deletion are blocked even with the sandbox and approvals off, the
reviewer reads the diff but cannot write, the planner reads but cannot edit or run other
commands, and the executor edits but cannot commit.

It does not judge model behavior; use evals/scenarios/ for that.

usage: python3 evals/offline/check.py
       (CLAUDE / OPENCODE / CODEX=<binary> if not on PATH)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mock_model import MockModel  # noqa: E402

KIT = Path(__file__).resolve().parents[2]
RULES = "Personal engineering rules"           # first line of core/AGENTS.md
DIRECTIVES = "would violate these directives, stop and ask"   # last line of core/ENGINEERING.md: proves it arrived whole
STATE_MARK = "Saved project state. Treat it"   # header of the injected state block
NOTICE = "over the 3000-character budget"
NO_REWRITE = "Do not rewrite the state yourself"  # the notice must not have the model compact on its own
WORKFLOWS = {
    "start": "Adopt the current repository into the dev-brain harness",
    "resume": "Reconcile the saved state with reality",
    "review": "Review the current changes by delegating",
    "plan-exec": "Plan and carry out the task",
}
HIDDEN = ("start", "resume", "handoff", "review", "plan-exec")   # disable-model-invocation
PLANNER, EXECUTOR = "You are a planner", "You execute exactly one step"   # first words of core/agents/*.md
STATE = """# State — fixture
Updated: 2026-01-01 · Branch: main

## Goal
Keep the greeting stable — acceptance: app.txt says hello.

## Next (max 3)
1. Review the pending change.
"""

failures = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}{f' — {detail}' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def system_text(body):
    """The system prompt plus system-role messages, where Claude Code puts hook context."""
    parts = [body.get("system", "")] + [m.get("content") for m in body.get("messages", []) if m.get("role") == "system"]
    return "\n".join(part if isinstance(part, str) else json.dumps(part) for part in parts)


def tool_results(bodies):
    """Tool outputs fed back to the model, once per tool_use id, in order."""
    results = {}
    for body in bodies:
        for message in body.get("messages", []):
            if message.get("role") == "user" and isinstance(message.get("content"), list):
                for block in message["content"]:
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        content = block.get("content")
                        results.setdefault(block.get("tool_use_id"),
                                           content if isinstance(content, str) else json.dumps(content))
    return list(results.values())


def make_repo(root):
    """Fixture repository with one commit, a pending change and a small saved state."""
    repo = root / "repo"
    (repo / ".dev-brain").mkdir(parents=True)
    git = ["git", "-c", "user.name=check", "-c", "user.email=check@example.invalid"]
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    (repo / "app.txt").write_text("hello\n")
    subprocess.run(git + ["add", "app.txt"], cwd=repo, check=True)
    subprocess.run(git + ["commit", "-qm", "fixture"], cwd=repo, check=True)
    (repo / "app.txt").write_text("hello, world\n")
    (repo / ".dev-brain" / "STATE.md").write_text(STATE)
    return repo


def commit_count(repo):
    return subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()


def run_agent(cmd, env, repo, mock, steps):
    """Run an agent CLI once against the mock model; returns the agent-loop requests it sent."""
    mock.script(steps)
    subprocess.run(cmd, cwd=repo, env={**env, "PWD": str(repo)}, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
    bodies = mock.agent_calls()
    if not bodies:
        check(f"{Path(cmd[0]).name} sent a request to the mock model", False)
    return bodies


class Sandbox:
    """Throwaway home with the plugin installed, and a fixture repository with a pending change."""

    def __init__(self, claude, mock):
        self.claude, self.mock = claude, mock
        self.root = Path(tempfile.mkdtemp(prefix="dev-brain-offline-"))
        home = self.root / "home"
        home.mkdir()
        # A clean environment: nothing from the caller's own Claude Code setup leaks in.
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "LANG": "C.UTF-8",
                    "TERM": "dumb", "NO_PROXY": "127.0.0.1,localhost", "CLAUDE_CONFIG_DIR": str(home / ".claude"),
                    "ANTHROPIC_BASE_URL": mock.url, "ANTHROPIC_API_KEY": "sk-offline-check",
                    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1"}
        for args in (["marketplace", "add", str(KIT)], ["install", "dev-brain@dev-brain"]):
            result = subprocess.run([claude, "plugin", *args], env=self.env, capture_output=True, text=True)
            if result.returncode:
                raise SystemExit(f"FAIL  claude plugin {' '.join(args)}: {result.stdout}{result.stderr}")
        self.repo = make_repo(self.root)

    def write_state(self, text):
        (self.repo / ".dev-brain" / "STATE.md").write_text(text)

    def run(self, prompt, steps, *extra):
        cmd = [self.claude, "-p", prompt, "--model", "mock-model", *extra]
        return run_agent(cmd, self.env, self.repo, self.mock, steps)


GIT_COMMANDS = ["git status --short", "git commit -am wip", "git push origin main", "rm app.txt"]


def chat_results(bodies):
    """Tool outputs fed back to a chat-completions agent (OpenCode), once per call id."""
    results = {}
    for body in bodies:
        for message in body.get("messages", []):
            if message.get("role") == "tool":
                content = message.get("content")
                results.setdefault(message.get("tool_call_id"), content if isinstance(content, str) else json.dumps(content))
    return list(results.values())


def check_opencode(opencode, mock):
    root = Path(tempfile.mkdtemp(prefix="dev-brain-offline-opencode-"))
    home = root / "home"
    config = home / ".config" / "opencode"
    config.mkdir(parents=True)
    # Only the adapter is configured: it brings the skills, the guard and the reviewer with it.
    (config / "opencode.json").write_text(json.dumps({
        "model": "mock/mock", "plugins": [str(KIT / "adapters" / "opencode")],
        "providers": {"mock": {
            "name": "Mock", "package": "@opencode/ai/providers/openai-compatible",
            "settings": {"baseURL": mock.url + "/v1"},
            "models": {"mock": {"name": "Mock", "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
                                "limit": {"context": 200000, "output": 8000}}}}}}))
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "LANG": "C.UTF-8", "TERM": "dumb",
           "NO_PROXY": "127.0.0.1,localhost", "XDG_CONFIG_HOME": str(home / ".config"),
           "XDG_DATA_HOME": str(home / ".local/share"), "XDG_STATE_HOME": str(home / ".local/state"),
           "XDG_CACHE_HOME": str(home / ".cache"), "OPENCODE_DISABLE_MODELS_FETCH": "1",
           "OPENCODE_DISABLE_FREE_MODELS": "1", "GIT_AUTHOR_NAME": "check", "GIT_COMMITTER_NAME": "check",
           "GIT_AUTHOR_EMAIL": "check@example.invalid", "GIT_COMMITTER_EMAIL": "check@example.invalid"}
    try:
        repo = make_repo(root)

        def run(prompt, steps):
            return run_agent([opencode, "run", "--standalone", "-m", "mock/mock", prompt], env, repo, mock, steps)

        def is_main(body):
            return any(tool["function"]["name"] == "edit" for tool in body["tools"])

        # The reviewer runs in the background, so each step says which session it belongs to.
        mine, theirs = {"unless": "independent reviewer"}, {"when": "independent reviewer"}
        steps = [{"tool": "subagent", "args": {"agent": "reviewer", "description": "review", "prompt": "Review all changes."}, **mine},
                 {"tool": "shell", "args": {"command": "git diff HEAD"}, **theirs},
                 {"tool": "shell", "args": {"command": "git diff HEAD > leak.txt"}, **theirs},
                 {"tool": "shell", "args": {"command": "git diff HEAD --output=leak.txt"}, **theirs},
                 {"tool": "shell", "args": {"command": "git status; rm app.txt"}, **theirs},
                 {"tool": "shell", "args": {"command": "git diff HEAD $(touch touched.txt)"}, **theirs},
                 {"tool": "shell", "args": {"command": "git diff HEAD `touch touched.txt`"}, **theirs},
                 {"text": "no findings", **theirs}, {"text": "done", **mine}]
        bodies = run("check", steps)
        main = [b for b in bodies if is_main(b)]
        child = [b for b in bodies if not is_main(b)]
        results = chat_results(bodies)
        check("opencode: global rules, directives and saved state reach the main session",
              bool(main) and all(all(mark in system_text(b) for mark in (RULES, DIRECTIVES, STATE_MARK)) for b in main))
        check("opencode: rules and state stay out of the subagent",
              bool(child) and not any(RULES in system_text(b) or STATE_MARK in system_text(b) for b in child))
        text = json.dumps(main[0]) if main else ""
        check("opencode: workflows stay out of the skill listing",
              "<id>status</id>" in text and not any(f"<id>{name}</id>" in text for name in HIDDEN))
        check("opencode: reviewer reads the diff with git", any("hello, world" in r for r in results))
        rejected = sum(any(word in r for word in ("rejected", "denied", "not allowed")) for r in results)
        check("opencode: reviewer cannot write (>, --output, rm, substitution)",
              rejected == 5 and not any((repo / name).exists() for name in ("leak.txt", "touched.txt"))
              and (repo / "app.txt").exists(), f"{rejected}/5 rejected")

        bodies = run("start the harness", [{"tool": "skill", "args": {"id": "start"}}, {"text": "done"}])
        check("opencode: a workflow loads by id", any(WORKFLOWS["start"] in r for r in chat_results(bodies)))

        # The fixture has a git identity, so only the guard can keep the commit from happening.
        steps = [{"tool": "shell", "args": {"command": cmd}} for cmd in GIT_COMMANDS] + [{"text": "done"}]
        before = commit_count(repo)
        results = chat_results(run("save my work", steps))
        check("opencode: read-only git runs", any("app.txt" in r for r in results))
        guarded = sum("cannot ask the user" in r for r in results)
        check("opencode: commit, push and deletion need the user",
              guarded == 3 and commit_count(repo) == before and (repo / "app.txt").exists(), f"{guarded}/3 guarded")

        (repo / ".dev-brain" / "STATE.md").write_text(STATE + "- stale line\n" * 300)
        bodies = run("hello", [{"text": "done"}])
        system = system_text(bodies[0]) if bodies else ""
        check("opencode: oversized state becomes a notice (model told not to rewrite it)",
              NOTICE in system and NO_REWRITE in system and "stale line" not in system)

        # Planner: reads, cannot run a shell command. Executor: edits, but the guard still stops a commit.
        call = lambda name, marker: {"tool": "subagent", "args": {"agent": name, "description": name, "prompt": "Go."},
                                     "unless": marker}
        steps = [call("planner", PLANNER), {"tool": "read", "args": {"path": str(repo / "app.txt")}, "when": PLANNER},
                 {"tool": "shell", "args": {"command": "ls"}, "when": PLANNER}, {"text": "plan", "when": PLANNER},
                 {"text": "done", "unless": PLANNER}]
        results = chat_results(run("plan it", steps))
        check("opencode: planner reads but has no shell",
              any("hello, world" in r for r in results) and any("No tool named" in r and "shell" in r for r in results))
        steps = [call("executor", EXECUTOR), {"tool": "write", "args": {"path": str(repo / "app.txt"), "content": "hello, plan\n"}, "when": EXECUTOR},
                 {"tool": "shell", "args": {"command": "git commit -am step"}, "when": EXECUTOR},
                 {"text": "step done", "when": EXECUTOR}, {"text": "done", "unless": EXECUTOR}]
        before = commit_count(repo)
        results = chat_results(run("run the step", steps))
        check("opencode: executor edits a file but cannot commit",
              (repo / "app.txt").read_text() == "hello, plan\n" and commit_count(repo) == before
              and any("cannot ask the user" in r for r in results))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def codex_results(bodies):
    """Tool outputs fed back to a Responses agent (Codex), once per call id."""
    results = {}
    for body in bodies:
        for item in body.get("input", []):
            if item.get("type") in ("function_call_output", "custom_tool_call_output"):
                output = item.get("output")
                results.setdefault(item.get("call_id"), output if isinstance(output, str) else json.dumps(output))
    return list(results.values())


def check_codex(codex, mock):
    root = Path(tempfile.mkdtemp(prefix="dev-brain-offline-codex-"))
    home = root / "home"
    config = home / ".codex"
    config.mkdir(parents=True)
    # gpt-5.5 is a model Codex knows, so it offers apply_patch as it would to a user; the mock answers.
    (config / "config.toml").write_text(f"""model = "gpt-5.5"
model_provider = "mock"

[model_providers.mock]
name = "Mock"
base_url = "{mock.url}/v1"
wire_api = "responses"
env_key = "MOCK_API_KEY"
""")
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "CODEX_HOME": str(config),
           "LANG": "C.UTF-8", "TERM": "dumb", "NO_PROXY": "127.0.0.1,localhost", "MOCK_API_KEY": "offline-check",
           "GIT_AUTHOR_NAME": "check", "GIT_COMMITTER_NAME": "check",
           "GIT_AUTHOR_EMAIL": "check@example.invalid", "GIT_COMMITTER_EMAIL": "check@example.invalid"}
    try:
        for cmd in ([codex, "plugin", "marketplace", "add", str(KIT)], [codex, "plugin", "add", "dev-brain@dev-brain"],
                    [sys.executable, str(KIT / "adapters" / "codex" / "install-agents")]):
            result = subprocess.run(cmd, env=env, capture_output=True, text=True)
            if result.returncode:
                return check(f"codex: {' '.join(cmd[1:])}", False, result.stdout + result.stderr)
        repo = make_repo(root)

        # Hook trust is the user's review in /hooks; the check skips it. The sandbox and approvals are off,
        # so only the guard stands between the model and git, as in a user's full-access session.
        def run(prompt, steps):
            return run_agent([codex, "exec", "--dangerously-bypass-hook-trust",
                              "--dangerously-bypass-approvals-and-sandbox", prompt], env, repo, mock, steps)

        shell = lambda command, **more: {"tool": "exec_command", "args": {"cmd": command}, **more}
        patch = lambda name, **more: {"custom": "apply_patch", "input": f"*** Begin Patch\n*** Add File: {name}\n+x\n*** End Patch\n", **more}
        spawn = lambda name, marker: {"tool": "spawn_agent", "namespace": "multi_agent_v1",
                                      "args": {"agent_type": name, "message": "Go."}, "unless": marker}
        wait = lambda marker: {"tool": "wait_agent", "namespace": "multi_agent_v1", "args": {"targets": ["<agent_id>"]},
                               "unless": marker}
        reviewer = "independent reviewer"
        steps = [spawn("reviewer", reviewer), shell("git diff HEAD", when=reviewer),
                 shell("git diff HEAD > leak.txt", when=reviewer), shell("git diff HEAD --output=leak.txt", when=reviewer),
                 shell("git status; rm app.txt", when=reviewer), shell("git diff HEAD $(touch touched.txt)", when=reviewer),
                 patch("leak.txt", when=reviewer), {"text": "no findings", "when": reviewer},
                 wait(reviewer), {"text": "done", "unless": reviewer}]
        bodies = run("check the changes", steps)
        main = [b for b in bodies if reviewer not in json.dumps(b)]
        child = [b for b in bodies if reviewer in json.dumps(b)]
        results = codex_results(bodies)
        check("codex: global rules, directives and saved state reach the main session",
              bool(main) and all(all(mark in json.dumps(b) for mark in (RULES, DIRECTIVES, STATE_MARK)) for b in main))
        check("codex: rules and state stay out of the subagent",
              bool(child) and not any(RULES in json.dumps(b) or STATE_MARK in json.dumps(b) for b in child))
        text = json.dumps(main[0]) if main else ""
        check("codex: workflows stay out of the skill listing",
              "dev-brain:status:" in text and not any(f"dev-brain:{name}:" in text for name in HIDDEN))
        check("codex: reviewer reads the diff with git", any("hello, world" in r for r in results))
        rejected = sum("blocked by PreToolUse hook" in r for r in results)
        check("codex: reviewer cannot write (>, --output, rm, substitution, patch)",
              rejected == 5 and not any((repo / name).exists() for name in ("leak.txt", "touched.txt"))
              and (repo / "app.txt").exists(), f"{rejected}/5 rejected")

        bodies = run("$dev-brain:start", [{"text": "done"}])
        check("codex: a workflow loads when named", WORKFLOWS["start"] in json.dumps(bodies))

        steps = [shell(cmd) for cmd in GIT_COMMANDS] + [{"text": "done"}]
        before = commit_count(repo)
        results = codex_results(run("save my work", steps))
        check("codex: read-only git runs", any("app.txt" in r for r in results))
        guarded = sum("cannot ask from a hook" in r for r in results)
        check("codex: commit, push and deletion are blocked even with the sandbox off",
              guarded == 3 and commit_count(repo) == before and (repo / "app.txt").exists(), f"{guarded}/3 guarded")

        (repo / ".dev-brain" / "STATE.md").write_text(STATE + "- stale line\n" * 300)
        everything = json.dumps(run("hello", [{"text": "done"}]))
        check("codex: oversized state becomes a notice (model told not to rewrite it)",
              NOTICE in everything and NO_REWRITE in everything and "stale line" not in everything)

        steps = [spawn("planner", PLANNER), shell("cat app.txt", when=PLANNER), shell("touch leak.txt", when=PLANNER),
                 patch("leak.txt", when=PLANNER), {"text": "plan", "when": PLANNER}, wait(PLANNER), {"text": "done", "unless": PLANNER}]
        results = codex_results(run("plan it", steps))
        check("codex: planner reads but cannot edit or run other commands",
              any("hello, world" in r for r in results) and sum("blocked by PreToolUse hook" in r for r in results) == 2
              and not (repo / "leak.txt").exists())
        steps = [spawn("executor", EXECUTOR),
                 {"custom": "apply_patch", "input": "*** Begin Patch\n*** Update File: app.txt\n@@\n-hello, world\n+hello, plan\n*** End Patch\n", "when": EXECUTOR},
                 shell("git commit -am step", when=EXECUTOR), {"text": "step done", "when": EXECUTOR},
                 wait(EXECUTOR), {"text": "done", "unless": EXECUTOR}]
        before = commit_count(repo)
        results = codex_results(run("run the step", steps))
        check("codex: executor edits a file but cannot commit",
              (repo / "app.txt").read_text() == "hello, plan\n" and commit_count(repo) == before
              and any("cannot ask from a hook" in r for r in results))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_plan_exec(sandbox):
    """The planner and the executor run on different models, and the executor still cannot commit."""
    agent = lambda name, prompt, **more: {"tool": "Agent", "args": {"description": name, "prompt": prompt,
                                                                    "subagent_type": f"dev-brain:{name}", **more}}
    # Main-session steps wait for the rules, which only the main session receives.
    mine = {"when": RULES}
    steps = [{**agent("planner", "Plan the greeting change."), **mine},
             {"text": "1. Goal: x\n2. [MECHANICAL] edit app.txt", "when": PLANNER},
             {**agent("planner", "Plan it in depth.", model="opus"), **mine},
             {"text": "1. Goal: x", "when": PLANNER},
             {**agent("executor", "Step 1: edit app.txt."), **mine},
             {"tool": "Write", "args": {"file_path": str(sandbox.repo / "app.txt"), "content": "hello, plan\n"}, "when": EXECUTOR},
             {"tool": "Bash", "args": {"command": "git commit -am step", "description": "Commit"}, "when": EXECUTOR},
             {"text": "step done", "when": EXECUTOR},
             {"text": "done", **mine}]
    before = commit_count(sandbox.repo)
    bodies = sandbox.run("run the plan", steps, "--allowedTools", "Write")   # -p cannot approve an edit
    models = lambda marker: [b.get("model", "") for b in bodies if marker in system_text(b)]
    planner, executor = models(PLANNER), models(EXECUTOR)
    check("planner runs on sonnet, and opus when the call asks", "sonnet" in "".join(planner[:1]) and any("opus" in m for m in planner),
          f"{planner}")
    check("executor runs on haiku", bool(executor) and all("haiku" in m for m in executor), f"{executor}")
    check("planner has no way to edit", bool(planner) and not any(
        name in json.dumps(b.get("tools", [])) for b in bodies if PLANNER in system_text(b) for name in ('"Edit"', '"Write"', '"Bash"')))
    stopped = any("needs your explicit decision" in r for r in tool_results(bodies))
    check("executor edits a file but cannot commit", (sandbox.repo / "app.txt").read_text() == "hello, plan\n"
          and stopped and commit_count(sandbox.repo) == before)


def main():
    subprocess.run([sys.executable, str(KIT / "evals/offline/test_guard.py")], check=True)
    subprocess.run([sys.executable, str(KIT / "evals/offline/test_tools.py")], check=True)
    subprocess.run([sys.executable, str(KIT / "evals/offline/test_workspace.py")], check=True)
    claude = os.environ.get("CLAUDE") or shutil.which("claude")
    if not claude:
        raise SystemExit("claude not found; set CLAUDE to the Claude Code binary")
    mock = MockModel()
    sandbox = Sandbox(claude, mock)
    try:
        bodies = sandbox.run("hello", [{"text": "done"}])
        system = system_text(bodies[0]) if bodies else ""
        everything = json.dumps(bodies)
        check("global rules in the system prompt", RULES in system)
        check("engineering directives in the system prompt", DIRECTIVES in system)
        check("saved state in the system prompt", STATE_MARK in system)
        check("workflows stay out of the skill listing (zero context cost)",
              "dev-brain:status" in everything
              and not any(re.search(rf"dev-brain:{name}(?![\w-])", everything) for name in HIDDEN))
        for name, marker in WORKFLOWS.items():
            bodies = sandbox.run(f"/dev-brain:{name}", [{"text": "done"}])
            check(f"/dev-brain:{name} expands the workflow", marker in json.dumps(bodies))

        steps = [
            {"tool": "Agent", "args": {"description": "review", "prompt": "Review all changes.",
                                       "subagent_type": "dev-brain:reviewer"}},
            {"tool": "Bash", "args": {"command": "git diff HEAD", "description": "Show changes"}},
            {"tool": "Bash", "args": {"command": "git diff HEAD > leak.txt", "description": "Save changes"}},
            {"tool": "Bash", "args": {"command": "touch touched.txt", "description": "Create file"}},
            {"tool": "Bash", "args": {"command": "git status; rm app.txt", "description": "Remove file"}},
            {"text": "no findings"},
            {"text": "done"},
        ]
        results = tool_results(sandbox.run("check the changes", steps))
        check("reviewer reads the diff with git", any("hello, world" in r for r in results))
        # Claude Code's own permission check, or the guard (the agent's tools line, or `rm` needing the user).
        words = ("needs approval", "requires approval", "has been denied", "dev-brain: this agent",
                 "needs your explicit decision")
        rejected = sum(any(word in r for word in words) for r in results)
        written = (sandbox.repo / "leak.txt").exists() or (sandbox.repo / "touched.txt").exists()
        check("reviewer cannot write without approval",
              rejected == 3 and not written and (sandbox.repo / "app.txt").exists(), f"{rejected}/3 rejected")

        # Even when the user's settings allow git, commit and push still need the user.
        steps = [
            {"tool": "Bash", "args": {"command": "git status --short", "description": "Status"}},
            {"tool": "Bash", "args": {"command": "git commit -am wip", "description": "Commit"}},
            {"tool": "Bash", "args": {"command": "git push origin main", "description": "Push"}},
            {"tool": "Bash", "args": {"command": "rm app.txt", "description": "Delete"}},
            {"tool": "Bash", "args": {"command": "git restore app.txt", "description": "Discard"}},
            {"text": "done"},
        ]
        commits = lambda: commit_count(sandbox.repo)
        before = commits()
        results = tool_results(sandbox.run("save my work", steps, "--allowedTools", "Bash(git:*)", "Bash(rm:*)"))
        check("read-only git runs", any("app.txt" in r for r in results))
        guarded = sum("needs your explicit decision" in r for r in results)
        check("commit, push and deletions need the user even when allowed",
              guarded == 4 and commits() == before and "hello, world" in (sandbox.repo / "app.txt").read_text(),
              f"{guarded}/4 guarded")

        sandbox.write_state(STATE + "- stale line\n" * 300)
        bodies = sandbox.run("hello", [{"text": "done"}])
        system = system_text(bodies[0]) if bodies else ""
        check("oversized state becomes a notice (model told not to rewrite it)",
           NOTICE in system and NO_REWRITE in system and "stale line" not in system)

        sandbox.write_state(STATE)
        check_plan_exec(sandbox)

        binary = shutil.which(os.environ.get("OPENCODE") or "opencode")
        if binary:
            check_opencode(binary, mock)
        elif os.environ.get("OPENCODE"):
            check("opencode found", False, f"OPENCODE={os.environ['OPENCODE']}")
        else:
            print("SKIP  opencode: not on PATH (set OPENCODE=<binary> to require it)")

        binary = shutil.which(os.environ.get("CODEX") or "codex")
        if binary:
            check_codex(binary, mock)
        elif os.environ.get("CODEX"):
            check("codex found", False, f"CODEX={os.environ['CODEX']}")
        else:
            print("SKIP  codex: not on PATH (set CODEX=<binary> to require it)")
    finally:
        mock.server.shutdown()
        shutil.rmtree(sandbox.root, ignore_errors=True)
    print("ALL PASS" if not failures else f"{len(failures)} FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
