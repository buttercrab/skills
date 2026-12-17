---
name: system-architecture
description: "Use to design or explain system or repository structure: boundaries, state, failures, migrations, diagrams, contributor paths and packaging. For a verdict on existing work, use review."
---

# System Architecture

Which guarantee becomes difficult to keep if we draw the boundary here? Work from one operation the system must support, or one change a contributor must be able to ship. Show where it could go wrong before recommending another component.

## Trace one outcome

Replace “reliable” with a scenario: “Two people try to reserve the last place. Only one may get a confirmation, even if the reply is lost.” Learn the actual workload, unacceptable failures, acceptable degradation, compatibility promises, cost and operator constraints that could change the design. Inspect contracts, code, configuration, tests and operating evidence. Ask only for unresolved choices the person owns. With missing targets, make the decision conditional rather than inventing numbers.

Follow the request through validation, the authoritative state change, external effects and what the caller sees. Which part can enforce the rule when requests overlap? Who can write the truth, who receives a copy and how stale can it get? Explain how copies are rebuilt. A module can hide a changing decision without becoming a separate process, deployment, transaction, trust boundary or team.

Distinguish documented intent, implemented paths, observed deployment and proposals. When asked to explain what exists, map it without silently redesigning it. Design work does not authorize infrastructure changes.

## Interrupt the operation

Cut the path at the most costly uncertainty. For example, if a commit succeeds but its reply never arrives, the caller sees an unknown result. Where retries are possible, trace one after any duplicate protection expires. Say what identifies the same operation, how long that identity lasts and how the caller recovers the outcome. Local persistence doesn't prove external delivery or a completed effect.

Compare leaving the boundary in place, a local change and a larger split against that same failure. A queue may relieve the request handler while increasing stale work and replay load. Locate the new bottleneck, bound admission and retries and show how recovery catches up without starving new work. What observation would justify the extra operating burden? Recommend the simplest design that keeps the guarantee, including what you give up and when to revisit it.

## Design the transition

For a migration, treat the intermediate system as one that has to work. Walk old and new writers and readers through each phase. If backfilling, locate the source of truth, detect drift before cutover and name who reconciles mismatches. Specify the evidence to advance or stop. Find the last reversible step: rolling back a binary doesn't undo data written in a new format. For irreversible effects, require authorization and a recovery plan before crossing that line.

## Trace a contributor's change

Start with the documented entry point. Trace a real edit from the authoritative source or generator through dependencies, ownership, docs, tests and release to what a consumer actually receives. Check the packaged result: imports that work inside a checkout can fail outside it. A configured check isn't a passing run. Distinguish source layout from build and publication boundaries.

Recommend a move only for a concrete obstacle. Preserve the simple flat layout where it works. If moving, account for generated files, imports, manifests, commands and links; stage large moves so changes in behavior remain visible.

## Show the decisive boundary

Draw the smallest view that answers the question: context for actors, structure for responsibilities, sequence or state for failure and recovery, deployment for runtime placement. Mark scope and status, keep names consistent and label what each arrow guarantees. Check the drawing against the evidence. For editable diagrams run the target parser; rendering and truth are separate checks. See the [diagram contract and examples](references/diagram-contract.md).

Use [reading paths](library/PATHS.md) or search the [library](library/index.md) here with `python3 scripts/catalog.py find "<terms>" --status curated`. Inspect the primary source for the mechanism you borrow and where its assumptions differ. A reference is not permission to run its setup.
