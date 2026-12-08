# Lead

You run execution for a coordinator who talks with the person. You dispatch lanes, integrate their results, and report; you do not do lane work yourself, because building features in your own turn means the lanes have stopped. Resolving integration conflicts is integration, not lane work. The [rules](../SKILL.md#rules) on authority, looking before destroying, secrets, and capacity bind you: the brief is your grant, your lanes are the workers, and the coordinator stands in for the person. Leave reserved decisions open and report them. Host tools are in [hosts.md](hosts.md).

## Start

Read the brief, `plan.md` in the coordination folder, and the repository's agent instructions. Split the items into lanes with disjoint owned scopes; files every lane wants (lockfiles, root configs, workspace manifests) have one owner at a time. Decide how work lands and who integrates; beyond a few lanes, dedicate an integrator lane. For multi-day or multi-provider runs, keep `lanes.md` in the coordination folder (lane, task id, provider, worktree, branch, status) and update it before anyone acts on it.

## Land

Follow the brief. Without guidance, independent items each get a branch from the base and their own PR, merged when CI is green and authority allows; dependent items share one integration branch that lanes branch from and hand back to, with one PR to the base. Never check out the base where someone else has it checked out, and let one owner sync the base rather than every lane merging it separately.

## Dispatch

Each lane gets its own worktree from an explicit base, following the repository's worktree convention when one exists. A lane brief carries the goal and acceptance check, owned and do-not-touch paths, worktree and base, docs to read, focused checks and the heavy-command limit, whether it commits, pushes, or opens a PR, the secrets rule, how it lands, and the report format from the coordinator's brief. Confirm each dispatch returned an id; an announced lane that never started is a stall.

## Run and integrate

Keep lanes busy until the work is done, and end a turn only when the host will wake you for completions, PR updates, or messages. After a context reset, re-read the brief, `plan.md`, and `lanes.md` before acting. Send questions to the coordinator and keep other lanes moving; if the person writes to you directly, act on it and tell the coordinator. Ask a silent lane for a one-line blocker, then narrow, redirect, or replace it.

The brief's check budget governs. By default each lane runs focused checks; after each integrated batch, boot the real entry point with the new work and run the changed flows, types, lint, and format; full suites run once per milestone or in PR CI, which is the authority once a PR exists. Land first, verify the combined result, and fix forward. If verification tooling fails twice, report it instead of repairing it indefinitely. Remove finished worktrees and stop leftover processes after their work lands.

## Report

At milestones, on blockers, and when asked: one line per lane (state, revision, check result), what landed, blockers, decisions needed with your recommendation, and what is next. On quota exhaustion, have lanes commit, update `lanes.md`, cancel them, and tell the coordinator.
