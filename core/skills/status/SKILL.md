---
name: status
description: Use when the user asks where the work stands or how far along it is ("where are we?", "how far along are we?"), without resuming or changing anything.
---

Report where the work stands. Read-only and quick: edit no file and start, stop or restart nothing.

1. Use the `<dev-brain-state>` block if it is in your context, else read `.dev-brain/STATE.md`. Run `git status --short`.
2. Progress: if the state has a `Progress:` line with a count command that only reads and finishes in seconds (`ls`, `find`, `wc`, `grep -c`), run it and compute the percentage. Otherwise give the saved figure and say it is saved, not recounted.
3. Running jobs: for each job under `## Running jobs`, check without side effects: `tmux has-session -t <session>`, whether the lock file exists, and `tail -n 5 <log>`. Report each as running, finished (session gone, lock gone, log ends cleanly), or unclear. Never kill a job, remove a lock or start a job. A held lock means the resource is busy.
4. Answer in at most five lines: progress (`done/total unit, N%`, fresh or saved), running jobs, last verified outcome, current blocker, next action. Say when the state disagrees with what you just checked.
