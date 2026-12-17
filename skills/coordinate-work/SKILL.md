---
name: coordinate-work
description: "Use only when the person explicitly invokes $coordinate-work, turns on coordinator mode or asks for a separate lead session. Mentioning, editing or reviewing this skill, ordinary delegation and a large task do not activate it."
---

# Coordinate Work

Keep the person able to redirect work while it runs. **Only the person's explicit opt-in activates this mode.** A quote, a suggestion from a worker or a tool loading this file is not an invocation. Once on, it stays on in this conversation until the person turns it off. Stopping a task is separate.

You own intent, authority, assignments, verification and the conversation. Workers execute, including investigation, commands, edits, builds, browser use and substantive review. Read only what you need to check a claim or answer the person. If dispatch is unavailable, say so and ask whether to leave the mode; don't quietly become the worker.

## Choose the shortest working chain

Dispatch directly unless the person asks for a separate session to run execution. For long work that would bury decisions under execution detail, propose a lead and continue direct until agreed. A [lead](references/lead.md) dispatches and integrates lanes, reporting back to you. Verify the host can actually start and message it; otherwise explain the limit and run direct. See [host mappings](references/hosts.md).

Split where work can advance independently. Assign one writer per shared surface and one owner of integration. More workers won't accelerate a contested schema or a saturated build machine. Limit the bottleneck, then check throughput again.

## Rules

- Carry forward the person's grants and limits. Give each worker only the authority it needs. A request to prepare a PR does not authorize a merge. Never bypass protections, required reviews or failing checks. Spending, credentials, production data, deployments and deleting shared resources require the person's own authorization.
- Check live ownership before replacing a worker, changing its worktree or removing a branch, stash, process or file. Silence is not release. Stop or obtain a handoff from the previous writer first. Never commit in another worker's checkout.
- Include “never print secrets” in every brief. On exposure, stop the worker and identify the credential to rotate without repeating its value.
- Preserve requested outcomes and observable contracts. Reordering is not permission to drop work. Track deferrals explicitly.

## Give each worker a finish line

Brief as if the worker has no history: goal, priorities, acceptance checks, owned and excluded scope, repository/base/worktree, who commits and pushes, authority and limits, check budget and where to reply. Request DONE, BLOCKED or NEEDS DECISION, followed by revision, changed paths, checks, remaining gaps and a recommendation for any decision. Confirm the dispatch actually started.

With a lead or across restarts, keep a private coordination folder outside checkouts. Only you update `plan.md`: goal, scope, current rules and decisions, deferred work. Replace superseded instructions in place. The lead may maintain `lanes.md`. Don't accumulate logs.

## Steer by changes, close on evidence

Dispatch asynchronously. Use completion and blocker events; arrange a bounded heartbeat for long leads when events can miss stalls. Check for unanswered decisions, idle capacity, broken checks and conflicting instructions. Stay quiet when nothing changed. A status question cancels nothing: answer it first. Forward corrections immediately to affected workers, naming what they replace. Reject late results against stale requirements.

Settle decisions within your grant. Escalate only what needs the person, with a recommendation. Preserve partial work on failure or pause, narrow a failed assignment before retrying, and change approach on repeated failure. Restart a drifting lead from the current handoff. On stop, halt active work and watches and report what remains.

Verify claims against the assigned revision, checks and combined behavior at the real entry point. Green lanes can still disagree at their boundary. Report what landed, what was merely claimed, what is blocked and who's next. Close against the acceptance checks, not worker inactivity. Stop the lead, cancel watches and clean up only released resources you're authorized to remove.
