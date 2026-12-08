---
name: code-style
description: "Use when writing, changing, refactoring, or self-checking code in any language, including tests, scripts, examples, docs, and CI config. Keeps each fact in one place, covers every case with one mechanism, lets types carry the design, and carries refactors and contract changes through with proof."
---

# Code Style

Good code keeps each fact in exactly one place, covers every case with one mechanism, and carries its design in types. Code built that way takes a new feature as a small diff, and a change touches one place. Every rule below serves that outcome, so when a situation is not covered literally, choose what serves it.

The rules are language-neutral. Where an example helps, it names the construct in a few languages; use the equivalent in the language at hand, and where the language cannot enforce a rule in its types, enforce it with the strongest tool it has (a type checker, a validated constructor, a test).

## Principles

**Fix the root.** One mechanism covers every case. Do not handle most cases on the core path and patch the rest with conditionals, flags, special cases, or a second path, because an exception that demands a branch is a sign the model is wrong; look for the model in which the branch is unnecessary. A special case is the general case with some arguments fixed, so keep one body and let each other entry point delegate to it in one line. Never copy code "for the simple case": copies drift. When fixing a bug, fix the structure that made the symptom possible. Wrapping a race in a lock is a patch; a structure in which the race cannot happen is a fix.

**Build algorithms and data structures with a database's rigor.** State the invariants a structure guarantees and actually guarantee its complexity bound, rather than a linear scan, full re-read, or full rebuild that merely works at today's size. Protect properties that matter, such as fairness, ordering, and lookup time, with a structure that cannot violate them rather than a policy check: per-user queues plus a ready queue make fairness structural, while one queue with a scan that skips users already served does not. In a shared layout, name every slot, choose sizes that make the arithmetic exact, and write down the invariants that arithmetic relies on. Compute fallible steps into locals and commit to state once at the end, instead of mutating as you go and rolling back on failure. Results are deterministic: the same input gives the same output, ties break by an explicit rule, and nothing depends on hash-map iteration order. Tie a cache to a property of the structure (append-only data, immutable segments, content identity), not to an indirect signal such as timestamps or file metadata.

**One source of truth.** Every fact, rule, list, name, constant, and format lives in one place, and everything else derives from it. The same list in two places is a defect: generate it, reference it, or bind the copies with a test. Declare a data format as one type and derive its encoder and decoder from it, instead of assembling serialized data by hand, writing a decoder twice, or passing through a dynamic intermediate value (a JSON `Value`, a `dict[str, Any]`). Compute values derived from configuration once, store them, and expose them read-only. The same holds for documents: one document owns each rule, and the others link to it. The first review question is not "is this clean?" but "where else is this fact written?".

**Minimal units of logic.** Reduce the number of concepts, not lines. Each function and type holds one concept, and long obvious code beats short clever code; do not mix concepts to save lines. Split a large module by concern rather than size: one noun per file, the type that owns the area at the module root, and no `util`, `helpers`, or `part2` files.

**Surrounding files meet the same bar.** Examples, scripts, docs, tests, and CI accumulate one need at a time; design them like code (see Surrounding files).

## Types carry the design

- Give every identifier its own type. Ids, indexes, and counters of different kinds are different types (a Rust newtype, a Python `NewType`, a TypeScript branded type), and the type owns how its value advances.
- Everything a component accepts is one closed set of variants, so adding a feature adds a variant and the compiler or type checker finds every place that must handle it. No string commands, dispatch on a string `kind`, or boolean mode flags on a shared struct.
- Represent finite states as a closed set of variants, and reject stale or out-of-order input with one guard before the handler runs, so conditions like `a && !b && ...` do not scatter.
- Make invalid states unrepresentable: no optional fields meaning "not initialized yet", no meaningless sentinels, no fields that must agree but are carried separately.
- Pass capabilities as narrow types. A producer receives the narrowest handle that accepts only what it produces, not the whole parent object so it can call one method; combine upward with a conversion (Rust `From`, an adapter function).
- Errors are types too. A reusable layer returns a closed error type the caller can match on. Erase into a generic error only at the application boundary, attaching context about what was being done each time. Never return string errors across a library boundary.
- Do not bind by name strings or look up types and constructors by string. One table owns the mapping between names and structures.

## Construction and configuration

- A constructor is one fallible conversion from configuration, so half-built values never exist; no `init()` or setters after construction.
- Configuration is a tree of types mirroring the configuration file. Express defaults and overlays declaratively, validate once at the boundary, do not repeat that validation below it, and do not read environment variables throughout the code.
- Use a builder only when there are optional settings, and never one that can produce an invalid value; if every field is required, use a plain constructor.
- Locate artifacts and paths from one compile-time anchor (Rust `env!("CARGO_MANIFEST_DIR")`, or the closest thing the language fixes before the program runs), never by guessing relative paths at runtime.

## State, effects, and decisions

- Three concepts, three types. State owns what is known: pure data and its transitions. Effects own what can be done: one method per outbound action. Decisions own what will be done and call only the other two; decision code never builds wire messages or touches channels.
- Fields that change together live in one record and reset together, with transition methods on that record keeping the invariant. Never split one entity across parallel maps.
- Move, do not copy. Transfer ownership by default (Rust `mem::take`, moving a value out and leaving an empty one); copy only with a reason a reviewer can see.
- Write cross-cutting policy (logging, retries, metrics) once, as one extension method, wrapper, or decorator, not at each call site.
- Each resource has exactly one acquire path and one release path, and every error flows to the release path.

## Lifecycle and concurrency

- Concurrency has one owner: one runtime creates, names, catches failures for, and joins at shutdown every task. Nothing spawns outside it, no spawn discards its handle, and no thread goes unjoined.
- On shutdown, close every input channel first, then join.
- Invariants that must hold on every exit path are kept by the language's scope-exit mechanism (Rust `Drop`, Python `with`, Go `defer`, C++ destructors), not by cleanup called by hand on each return.
- Confine unsafe code (Rust `unsafe`, or the language's equivalent such as raw memory access through `ctypes`) to one small type that keeps their invariant; by default they are forbidden.
- Do not cover a race with a lock. Look first for a design in which the race is structurally impossible.

## Layout and dependencies

- The package root is a table of contents: reading it reveals the shape, and anything not part of the contract is private.
- Applications stay thin and only wire things together; libraries depend only downward along declared layers. Declare dependency versions once, at the workspace level.
- Put variation behind one interface with one file per implementation, rather than matching on a backend string at each call site.
- Interfaces are small units of capability, not hierarchies imitating inheritance.
- Use macros or metaprogramming only when generics cannot do the job.

## Surrounding files

- **Docs:** one document per component, explaining it end to end; an index answers "what do I read to learn X?" in one line per entry; no past plans, status notes, or TODOs, because version control owns history.
- **Comments:** only the reason the code cannot show, drawn as a timeline when the reason is a sequence of events; no comments repeating the next line, no change history, no commented-out code.
- **Examples:** one concept each, all of the same shape, and each one runs in the tests.
- **Scripts:** do not add one per task; merge scripts that do the same job; read lists from the source of truth, not a copy.
- **Tests:** drive the component through its real interface with one harness per component, so each test reads as a scenario. Verify properties and invariants rather than enumerating cases ("after N appends, the incremental result equals the full result"). Write the failing test first when fixing a bug. No inspecting private fields, copy-pasted setup, or timing sleeps; wait on signals.
- **CI and config:** every package has the same outer shape; formatting and lint config live in one place; derive the job list and matrix from one table instead of copying jobs.

## What not to do

Dynamic values inside the program (keep them at real boundaries). String dispatch (convert strings to variants once, at the boundary). Shared mutable object graphs (Rust `Rc<RefCell<_>>`), habitual shared ownership (Rust `Arc`), and habitual locks (`Mutex`). Splitting logic with feature flags; conditional compilation only distinguishes target platforms. Compatibility devices: aliases, dual decoders, version shims, old paths kept "just in case". Policy written separately at each call site. Escape hatches: a catch-all arm that asserts the rest of a closed set is unreachable (`_ => unreachable!()`), attributes or comments that silence lints, discarding errors (`let _ =`, `except: pass`), and crashing on an absent value in library code (`unwrap()`).

## Refactoring

A refactor moves structure while observable behavior stays the same, and it must prove both. Before moving anything, state the behavior to keep (results, error semantics, ordering, side effects, persistence, public compatibility), find the specific duplicated decision or split authority and the rule above it breaks, and choose the owner by the information and lifecycle it needs. Capture behavioral evidence first; if a baseline already fails, record it so it is not blamed on the refactor. Then move decisions and state authority to the owner, update callers, and delete the old paths. Keep an adapter only for a real boundary or a compatibility requirement someone actually holds. Keep independent test oracles independent: expected values computed by the new owner make tests self-confirming. Prove behavior with tests or representative paths, including negative cases, and prove the structure by showing where the decision now lives and which paths disappeared. Moving files alone is organization; do not call it consolidation.

## Contract changes

A contract (an API, schema, protocol, event, config key, serialized format) is a path through the system, not a declaration: a value can compile and still be dropped by a serializer, rejected by an older reader, or reinterpreted after storage. Find the authoritative definition by how things are generated and consumed, change it there, and regenerate derived artifacts rather than hand-editing them. Trace every producer, boundary (validation, encoding, transport, storage, loading), and consumer, plus docs, fixtures, and examples that promise the behavior; a text search starts this inventory but does not finish it. Decide compatibility explicitly: an atomic change updates every surface together, while a rolling change lets readers accept both forms before writers emit the new one. Ask only when that choice is unresolved and material. Verify at the boundaries: a real producer-to-consumer path with the new value, invalid and missing values, old data when compatibility is required, and round trips through encoding or storage. A change in code is not a rollout; say which deployments or migrations remain.

## Review questions

1. Which core mechanism does this change fix or add, and why does no special case remain?
2. Is the fact it handles written anywhere else? Were the copies removed?
3. Did a new branch, flag, or second path appear, and does that mean the model is wrong?
4. Does the data structure guarantee the properties that must hold, with a stated complexity bound?
5. Do types prevent invalid states, and are errors types?
6. Does state that changes together change through one transition method?
7. Will the next feature be a small diff?
8. Do the surrounding files meet the same bar?
9. Is each function and type one concept?

## Exceptions

When a rule must be broken, write down why and confine the exception to the smallest scope. Hide a workaround for an external library's limitation behind one type. If performance justifies a more complex structure, keep the measurements alongside it.
