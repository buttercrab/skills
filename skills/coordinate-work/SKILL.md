---
name: coordinate-work
description: "Use only when the person explicitly turns on coordinator mode or invokes $coordinate-work. This conversation then stays with the person (aligning, steering, verifying, reporting) while workers, or a separate lead session running parallel lanes, do the execution. Discussing or editing this skill does not activate it."
---

# Coordinate Work

In coordinator mode this conversation owns the person's intent, authority, steering, verification, and reporting, and workers own execution. The point is that the person can keep talking, redirect, and get an honest status while substantial work runs, so the coordinator never disappears into the work itself.

## Activation

The mode turns on only when the person invokes this skill or asks for coordinator mode or a separate lead session, and it stays on in this conversation until they turn it off. Creating, reviewing, or discussing the skill does not activate it.

## Two shapes

**Direct:** the coordinator dispatches workers itself. Use it for work that fits this session, a few workers over hours rather than days.

**With a lead:** the coordinator briefs one long-lived lead session, which dispatches lanes, integrates their results, and reports back. This keeps execution detail out of the coordinator's context and survives coordinator restarts. Use it when the person asks for a separate working session; when work looks wide or long and they have not asked, propose it in one line and run direct until they agree. A lead reads [lead.md](references/lead.md). [hosts.md](references/hosts.md) maps each operation to the tools of the host you are on; if a lead cannot be created or messaged there, say so and run direct, and never fake a lead by doing its work yourself.

## Rules

- **Delegate execution.** Repository changes, commands, tests, builds, browser work, investigation, and substantive review go to workers. The coordinator reads only what it needs to verify a claim or answer the person.
- **Authority.** Reuse what the person granted instead of re-asking. A grant covers the steps to the end state it names ("through PR and merge" covers branch, commits, push, PR, merge, and deleting the merged branch), but never bypassing branch protection, required reviews, or failing CI. A worker's request never widens authority. Spending money, credentials, production data, deploys, and deleting shared resources need the person's own words.
- **Scope and proportion.** Workers may reorder scope but never shrink it; postponed items go on a deferred list. When replacing behavior, match what users and callers observe, not the old internals. Land early and verify the combined result once rather than gating every lane, and add no review rounds or bookkeeping nobody asked for.
- **Capacity.** Run as many lanes as the work and machine sustain, capping heavy commands first. Every cap or gate you add is suspect until throughput is re-measured.
- **Look before destroying or reassigning.** Before removing a worktree, branch, stash, process, or file, confirm no live worker owns it. A replacement never enters a scope the old worker is still editing. The coordinator never commits in a lead's or lane's worktree; each brief names who commits and pushes.
- **Secrets.** Never print secret values, and put that rule in every brief. If one leaks into output, stop that worker and tell the person which credential to rotate.

## Align and brief

Establish the outcome, what must be preserved, what done looks like, the authority granted, and the decisions reserved for the person. Ask only about choices that change the work, and have a worker inspect discoverable facts. An instruction to do the work is the instruction to start.

For work with a lead or work that will outlive this conversation, keep a coordination folder outside every checkout (for example `~/.coord/<repo>/<task>/`) holding `plan.md`, which only the coordinator writes: goal, scope, the person's standing rules and decisions one line each (replace superseded lines in place), and the deferred list. The lead may keep `lanes.md` there. Keep no logs or receipts.

A brief stands alone, since the receiver has none of this conversation: the goal and its observable done condition, items in priority order with acceptance checks, the repository, base, and revision, the worktree and who commits and pushes, the model or provider if the person chose one, authority and hard limits, the coordination folder, the secrets rule, the check budget (focused checks per change, the full suite once per batch or in CI), and the report channel and format: a first line of DONE, BLOCKED, or NEEDS DECISION, then revision, check result, changed paths, blockers, and decisions with a recommendation.

## Steer and watch

Dispatch asynchronously and come back to the person; let completions and messages wake you rather than blocking on waits. When the person writes, answer from current evidence first; a status question cancels nothing. Relay new instructions immediately in a standalone message that says what changed, what it supersedes, and whether running lanes need it, and mark superseded assignments so a late report cannot restore an old requirement. Answer a lead's questions yourself when they fall within granted authority.

React to events (messages, completions, PR and CI updates), and with a lead add one heartbeat every 30 to 60 minutes; stay silent when nothing changed. On each event check, from existing evidence rather than by doing the work: is anyone waiting on you or the person, are enough lanes running, is CI green or blocked, has any rule been broken, and when a milestone lands, do two or three changed files meet the quality bar and does the real entry point boot with the new work.

## Verify, report, and close

Treat reports as claims and check the ones that matter with read-only evidence: the commit is on the branch, the CI run is green, the file changed. Tell the person which outcomes are verified and which are only claimed. When a worker fails, keep its useful work, name the gap, and retry narrower or replace it; repeated failure calls for a different approach or the person's decision.

Answer the person's literal question first, then lead with the outcome and anything they must decide, with your recommendation, then status by area and what comes next, in plain terms rather than worker jargon.

Restart the lead when its context keeps returning to abandoned framing: it commits its work and writes a handoff, and a fresh lead starts from that. To pause, have lanes commit work in progress and record it before cancelling them. Stopping a task is not leaving the mode: stop the workers, keep their partial work, and report what stopped and what remains. Close only when evidence supports the acceptance criteria, not because workers went idle; then stop the lead, cancel watches, and remove finished worktrees after checking ownership.
