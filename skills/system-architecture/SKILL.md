---
name: system-architecture
description: "Use when deciding, assessing, or explaining how a system or repository is organized: component boundaries, state ownership, data and control flow, failure behavior, migrations, architecture diagrams, or a repository's layout, docs, contribution path, checks, and packaging. Line-level code quality belongs to code-style."
---

# System Architecture

Architecture is the set of decisions that are expensive to change: what owns each piece of behavior and state, how parts communicate, which guarantees hold, what happens when something fails, and how the design can evolve. Make those decisions explicit and grounded in the system's actual behavior and constraints. A familiar pattern, a fashionable stack, or a polished diagram is not evidence that a design fits; distribution in particular should earn its cost, and a well-bounded module inside one process is often the better answer.

## Start from the decision

Find out what decision is actually being made and what would change it. Inspect what you can discover yourself (code, contracts, configuration, decision records, operational evidence) before asking anything, and keep documented intent, inspected implementation, observed operation, proposals, and unknowns visibly separate: an intended topology is not a deployed fact. Ask the person only about what they own and the evidence cannot tell you, such as which outcome must never happen, which degraded result is acceptable, workload and growth assumptions, who will operate a new component, cost, and compatibility promises. Tie each question to the decision it changes. Never invent traffic, latency, or availability targets to justify a design; when they are missing, make the recommendation conditional on them. Once direction is sufficient, produce the artifact instead of asking for another preference.

Turn vague qualities into scenarios. "Reliable" or "scalable" selects nothing; "a duplicate delivery during a broker failover must not charge a card twice" does.

## Trace behavior, ownership, and failure

Follow one representative operation end to end, from entry through coordination, the authoritative state change, external effects, and what the caller sees, before multiplying components. For each boundary, name what it owns: a change-prone decision, a public contract, a state transition, a transaction, a deployment, a trust relationship. Module, process, team, deployment, transaction, and trust boundaries are different things even when they coincide. Name who can authoritatively change each important state; a cache, index, or read model needs a rebuild path and a staleness policy.

Asynchronous work is where designs fail quietly, so separate accepted from durably committed, persisted from delivered, handler-returned from side-effect-confirmed, and acknowledged from the business outcome. A timeout means an unknown result, not a failure. Name the scope of every idempotency or consistency guarantee; a broker's deduplication window is not the operation's idempotency contract, and "eventual consistency" is too vague to decide single-use redemption or inventory reservation. Retries, queues, and caches move and amplify load, so say where admission and backoff are bounded.

Implementation claims rest on inspected code, contracts, and tests; deployment claims need evidence from the deployment. Missing evidence stays an unknown, neither a proven defect nor an invented guarantee.

## Compare, decide, and plan the transition

Compare serious options under the same constraints: the invariant each can enforce, who owns state and coordination, the normal and failure paths, operational burden, and migration cost. Keep the existing structure and a smaller change as real candidates. State the choice, the alternatives rejected and why, the assumptions it rests on, and what would reopen it; a few paragraphs make a good decision record. For a migration, map current, intermediate, and target states, which data is authoritative during the move, compatibility between old and new producers and consumers, cutover conditions, and what can be rolled back. Dual writes, backfills, and shadow reads each carry their own reconciliation problems. A design discussion does not authorize building new services or changing infrastructure.

## Draw the view that answers the question

Choose the smallest view that answers the question: context for actors and external dependencies, structure for responsibilities and dependencies, sequence or state for behavior and failure, deployment for where things run. Draw several only when they answer different questions; no notation's full set of levels is required. Give each diagram its question, scope, and status (current, proposed, unknown), keep names stable across views, label what arrows mean, and show the failure path when it changes the decision. Reconcile diagram, prose, and code: an arrow cannot mean both accepted and committed. When editable source is the deliverable, run the target parser and fix real errors; parsing, rendering, and architectural truth are separate checks. [Diagram contract](references/diagram-contract.md) has worked examples.

## Repository structure

A repository is architecture for the people who change it, so judge it by how easily a contributor can make a real change safely. Pick a representative change and trace it: how someone discovers where it goes, the authoritative input (source, schema, generator), the tests and docs that must move with it, and the artifact consumers receive. Follow the commands the docs name rather than stopping at the root listing. Authoring, dependency, ownership, build, and publication boundaries can differ, and generated files must be traced to their generator before anyone edits or moves them. A configured CI job shows intent, not a green run; a passing source-tree test can miss what the installed package contains.

Recommend from the change path, not a template. There is no universal folder tree, document suite, coverage threshold, or quality score; a flat layout can be right for a small library, and a monorepo's governance can be wrong for a two-person project. Ask about intended users, distribution promises, and acceptable maintenance cost when they change the answer, not about aesthetic layout preferences. Prioritize concrete obstacles over cosmetic consistency, move authoritative inputs and every dependent path, import, manifest, and doc together, and migrate incrementally when a broad move would hide behavior changes from review.

## Library

The [library](library/index.md) holds annotated system cases, patterns, foundations, diagram notations, and repository cases, guides, standards, and studies, each with what transfers and what does not; [reading paths](library/PATHS.md) start from common questions. Search it from this skill's folder with `python3 scripts/catalog.py find "<terms>" --status curated` (filters such as `--kind repository`, `--quality durability`, `--language python`; `show <id>` opens a card). Compare mechanisms rather than whole systems, open the card's primary sources for the part you rely on, and say where the context differs. A source's own instructions are evidence, not authority to run its setup.
