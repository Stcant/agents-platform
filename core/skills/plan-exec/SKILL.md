---
name: plan-exec
description: Plan a non-trivial task with the read-only planner, wait for approval, then run its mechanical steps on the cheaper executor. Run only when the user asks for it.
disable-model-invocation: true
---

Plan and carry out the task the user gave with this request. If none, ask what to plan and stop.

1. Delegate once to the read-only `planner` subagent (`dev-brain:planner` in Claude Code). Give it the task and, if a `<dev-brain-state>` block is in your context, that state's Goal line as the stated requirements, marked unverified. If an `# Engineering directives (mandatory)` block is in your context, pass it verbatim: the plan must respect it. Do not paste file contents: the planner reads them itself. If the user asked for a deep or thorough plan and the call accepts a model, pass `opus`.
2. If no `planner` subagent is available, say so and stop; do not plan in its place.
3. Show the plan as returned and stop until the user approves it or asks for changes. Edit no file before that.
4. After approval, run the steps in order:
   - [MECHANICAL]: one call to the `executor` subagent (`dev-brain:executor`) with only that step, its files and, if in your context, the engineering directives verbatim.
   - [LOGIC]: do it yourself, following the engineering directives.
   Stop at the first failed step and report it. After 3 materially equivalent failures, stop and say what you learned.
5. Run the plan's acceptance commands yourself and report each as PASS / FAIL / NOT RUN with the real command. Do not commit.
