---
name: code-style
description: "Use when implementing, refactoring or self-checking code, including tests, scripts, examples, configuration, CI and related docs. Covers behavior-preserving changes and contracts across producers and consumers. For an independent verdict on existing work, use review."
---

# Code Style

The next change to a rule should need one decision in one place. Find the behavior the caller relies on and the state that makes it possible. For a bug, capture a failing case at the real interface first. What let this state arise? Fix that, not just the last place it became visible.

## One fact, one owner

Trace two paths that should obey the same rule. Put the decision where the necessary information and lifetime meet; have the paths supply their differences as inputs. A special case with fixed arguments can delegate. If two similar calculations must change for different reasons, sharing them forces the next caller to add a mode switch. Share the invariant, not the resemblance.

Give each concept a name and a home. Keep applications thin, dependencies pointing toward the rules, package roots legible and internals private. Split by responsibility, not length. Prefer a direct implementation to a framework for hypothetical variation. When backends really differ, select once and pass a small capability, not the whole parent. Keep an unavoidable workaround local and explain the constraint that requires it.

- **Facts.** Derive copies of a schema, constant, configuration, package version or job list from its owner. If another format must carry the same fact, bind it with a check. Resolve paths from a stable project or package anchor, not a guessed working directory.
- **Types.** Parse external data once. Apply defaults and overlays, validate and construct a complete value or return a specific error. Distinguish IDs and units that can be confused. Model finite commands and states as exhaustive variants, not scattered strings, flags or optional fields that must agree.
- **Decisions.** Keep state transitions separate from choosing and performing effects. Change coupled fields together, reject stale input before acting, do fallible work before committing where possible. Preserve actionable errors across layers; add context at boundaries. Don't swallow errors, suppress checks or hide missing cases behind a catch-all.

Before you finish, try the next likely mistake: add another case, leave out an argument, mistype an option. A check this project actually runs should catch it; it should never quietly do the wrong thing. Use the strongest guard that keeps existing callers and data working: a type the build checks, then a validated constructor or a table that must be complete, then a test. If only a stricter rule would close the gap, report it as a separate choice.

## Guarantees that survive use

Choose the structure that enforces the promised ordering, fairness and time or space bound. Count work on the hot path as data grows. Make ties deterministic. A cache must follow the identity or revision of the data it represents. Measure before accepting complexity to save time.

Give mutable state, resources and spawned work clear owners. Prefer transferring ownership to sharing. Eliminate competing writers before adding synchronization; if coordination is necessary, protect the whole invariant. Scope cleanup to every exit, stop accepting work before draining or cancelling, observe failures and join tasks. Avoid unsafe operations; isolate any necessary ones behind the type that enforces their preconditions. Centralize repeated effects such as retries so layers don't multiply each other's attempts.

## What kind of change is this?

**Refactor.** Capture results, ordering, errors, side effects and persisted or public behavior before moving the decision. Record baseline failures. Redirect callers and delete the redundant paths. Show both proofs: the same observable behavior, including negative cases, and the one place the rule now lives. Moving files alone proves neither. Keep expectations independent of the new implementation.

**Contract change.** Trace a value from its authoritative definition through every producer, validator, encoder, transport, store and reader. Check generators, fixtures, examples and docs too. Regenerate derived outputs. Can all readers and writers change together? If not, upgrade readers before emitting the new form and keep compatibility until old data and clients are accounted for. Confirm a material change to a public promise with its owner. Test the real round trip including invalid, missing, old and new values as applicable. Say what remains to deploy or migrate.

For example, an absent limit may mean “use the default” while zero means “accept none.” A truthiness check silently turns a pause into traffic. Prove the distinction survives saving and loading, not just that the parser accepts zero.

## Make the evidence last

Use a shared harness at the public interface. Check properties across cases, wait on signals rather than sleeps and include a failure the tempting shortcut would miss. Run examples as tests. Keep scripts, CI and documentation tied to the same inputs as the product; explain only reasons the code cannot show. Check the smallest path that can expose the failure, widening to consumers when a contract crosses boundaries.
