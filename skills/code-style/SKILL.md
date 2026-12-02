---
name: code-style
description: Write, review, or refactor code so each fact lives in one place, one mechanism covers every case, and types carry the design. Use whenever writing, reviewing, or refactoring code in any language, including its tests, scripts, examples, documentation, and CI configuration.
---

# Code Style

Good code keeps **each fact in exactly one place, covers every case with one mechanism, and carries its design in types**. In such code a new feature lands as a small diff, and a change touches one place.

The examples below are Rust; apply the same rules with the equivalent constructs of the language at hand. For a behavior-preserving restructuring, the `refactor-by-invariant` skill covers how to plan and prove it.

## 1. Principles

### 1.1 Fix the root

One mechanism must cover every case. Do not handle 70% on the core path and patch the remaining 30% with conditionals, special cases, flags, or a second path.

- An exception that demands a branch signals a wrong model. Instead of adding the branch, find the model in which the branch is unnecessary.
- A special case is the general case with some arguments fixed. Keep one body, and have every other entry point delegate to it in one line.
- Do not make a copy "for the simple case". Copies eventually drift from the original.
- When fixing a bug, fix the structure that made the symptom possible, not the symptom. Wrapping a race in a lock is a patch; a structure in which the race cannot happen is a fix.

```rust
// One body; everything else delegates
pub fn spawn<F: FnOnce() + Send + 'static>(f: F) -> Handle {
    Builder::default().spawn(f)
}

// Avoid: the special path skips the general path's checks
fn check(item: &Item) -> Verdict {
    if item.is_finished() {
        return check_finished(item);
    }
    // ...
}
```

### 1.2 Rigorous algorithms and data structures

Build them with the rigor of a database.

- State what the structure guarantees: its invariants.
- Actually guarantee the complexity bound. Do not write linear scans, full re-reads, or full rebuilds that merely work at the current size.
- Protect properties whose guarantee matters, such as fairness, ordering, and lookup time, with a structure that cannot violate them, not with a policy check. For example, per-user queues plus a ready queue make fairness a property of the structure; a single queue with a scan that "skips users already served" does not.
- In a shared structure, name every slot of the layout. Choose sizes that make the arithmetic exact, and write down the invariants the arithmetic relies on.
- Compute fallible operations into locals first, and commit to state once at the end. Do not mutate state as you go and roll it back on the failure branch.
- Results must be deterministic: the same input gives the same output, and ties are broken by an explicit rule. Do not depend on hash map iteration order.
- Tie a cache to a property of the structure, such as append-only data, immutable segments, or content-based identity. A cache invalidated by an indirect signal such as file metadata or timestamps is a patch.

### 1.3 One source of truth

Keep each fact, rule, list, name, constant, and format in exactly one place, and derive everything else from it.

- The same list in two places is a defect. Generate it from one place, reference one place, or bind the copies to one place with a test.
- Declare a data format as one type, and derive the encoder and decoder from that type. Do not assemble serialized data by hand, write a decoder twice by hand, or pass through an intermediate dynamic value (such as a JSON `Value`).
- Compute values derived from configuration in one place, store them, and expose them read-only.
- The first review question is not "is this code clean?" but "where else is this fact written?".
- The same applies to documents: one document owns each rule, and other documents link to it.

### 1.4 Minimal units of logic

Reduce the number of concepts, not the number of lines.

- Each function and each type holds one concept.
- Long but obvious code beats short but clever code. Do not mix concepts to save lines.
- Split a large module by concern, not by size. Put one noun in each file, and put the type that owns the area at the module root. Do not create files such as `util`, `helpers`, or `part2`.

### 1.5 Surrounding files meet the same bar

Examples, scripts, documentation, tests, and CI configuration tend to pile up one at a time as needs arise. Design them like code (section 7).

## 2. Types carry the design

- **Give every identifier a newtype.** Ids, indexes, and counters of different kinds are different types. The type also owns how its value advances.
- **Make everything a component accepts one closed enum.** Adding a feature means adding a variant, and the compiler finds every place that must handle it. Do not use string commands, dispatch on a string `kind`, or boolean mode flags on a shared struct.
- **Represent finite states as an enum.** Reject stale or out-of-order input with one guard before the handler starts, so that `if a && !b && ...` does not scatter across the code.
- **Make invalid states unrepresentable.** Do not keep `Option` fields that mean "not initialized yet", meaningless sentinel values, or fields that must agree but are carried separately.
- **Pass capabilities as narrow types.** A producer receives the narrowest handle that accepts only what it produces. Do not pass a whole parent object so that one method can be called. Use `From` to combine upward.
- **Errors are types too.** A reusable layer returns a closed error enum the caller can match on. Erase into a dynamic error only at the application boundary, and attach context about what was being done each time you erase. Do not use `Result<_, String>` at a library boundary.
- **Do not bind by name strings.** Do not look up types or constructors by string. One table owns the mapping between names and structures.

```rust
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub struct RequestId(u64);

impl RequestId {
    pub fn next(&mut self) -> RequestId {
        let id = *self;
        self.0 += 1;
        id
    }
}

pub enum Command {
    Start(Job),
    Cancel(RequestId),
    Shutdown,
}
```

## 3. Construction and configuration

- **A constructor is one fallible conversion from config.** Half-built values do not exist. Do not call `init()` or `set_*()` after `new()`.
- **Configuration is a tree of types that mirrors the structure of the configuration file.** Express defaults and overlays declaratively, and validate once at the boundary. Do not repeat that validation below it. Do not read environment variables throughout the code.
- **Use a builder only when there are optional settings.** If every field is required, use a plain constructor. Do not write a builder that can produce an invalid value.
- **Locate artifacts and paths from one compile-time anchor.** Do not guess relative paths at runtime.

```rust
impl TryFrom<WorkerConfig> for Worker {
    type Error = WorkerError;

    fn try_from(config: WorkerConfig) -> Result<Self, Self::Error> {
        let client = Client::connect(&config.endpoint)?;
        Ok(Worker { client, limits: config.limits })
    }
}
```

## 4. Separate state, effects, and decisions

- **Three concepts, three types.** State owns what is known: pure data and its transitions. Effects own what can be done: one type method per outbound action. Decisions own what will be done, and call only the other two. Decision code does not build wire messages or touch channels directly.
- **Fields that change together live in one struct and reset together.** The invariant tying them is kept by transition methods on the struct that owns them all. Do not split one entity's state across several parallel maps; make the entity one record.
- **Move, do not copy.** Ownership transfer is the default (`mem::take`, `mem::swap`, `Option::take`). Use `clone()` only with a reason a reviewer can see.
- **Write cross-cutting policy once.** A policy that applies to every call of a kind, such as logging, retries, or metrics, is one extension trait method.
- **One ensure and one reset per resource.** There is exactly one acquisition path and one release path, and every error flows to the release path.

## 5. Lifecycle and concurrency

- **Concurrency has one owner.** One runtime owns creating, naming, catching panics for, and joining at shutdown every task. Do not spawn outside it. No spawn discards its handle, and no thread goes unjoined.
- **On shutdown, close every input channel first, then join.**
- **`Drop` keeps invariants that must hold on every exit path.** Do not call cleanup by hand on each return path.
- **Confine `unsafe` to one small type that keeps its invariant.** By default it is forbidden.
- **Do not cover a race with a lock.** Look first for a design in which the race is structurally impossible.

## 6. Layout and dependencies

- **The crate root is a table of contents.** Reading only the root should reveal the shape. Anything that is not part of the contract is private or `pub(crate)`.
- **Keep applications thin; libraries depend only downward.** The dependency graph follows declared layers. Binary crates only wire things together. Declare dependency versions once, in the workspace.
- **Put variation behind one trait, with one file per implementation.** Do not match on a backend string at each call site.
- **Make traits small units of capability.** Do not build trait hierarchies that imitate inheritance.
- **Use a macro only when generics cannot do the job.**

## 7. Surrounding files

**Documentation**
- One document per component, explaining it from beginning to end.
- An index answers "what do I read to learn X?" in one line per entry.
- Do not leave past plans, status notes, or TODOs in documents. Version control owns history.

**Comments**
- Write only the reason the code cannot show. If the reason lies in a sequence of events, draw the timeline.
- Do not keep comments that repeat the next line, change history, or commented-out code.

**Examples**
- One example shows one concept.
- Every example has the same shape and actually runs in the tests.

**Scripts**
- Do not add a script each time a task comes up. Merge scripts that do the same job into one.
- A script reads its lists from the source of truth, not from a copy.

**Tests**
- Drive the component through its real interface. Give each component one harness so every test reads like a scenario.
- Verify properties and invariants rather than enumerating cases. For example, verify that "after N appends, the incremental result equals the full result".
- When fixing a bug, write the failing test first.
- Do not write tests that inspect private fields, copy-pasted setup, or sleeps that depend on timing. Wait on signals.

**CI and configuration**
- Every package has the same shape from the outside. Formatting and lint configuration live in one place.
- Derive the job list and matrix from one table. Do not copy and paste jobs.

## 8. What not to do

- Dynamic values inside the program. Use dynamic representations only at real boundaries.
- String dispatch. Convert strings to variants once, at the boundary.
- `Rc<RefCell<_>>` object graphs, and habitual `Arc` and `Mutex`.
- Splitting logic with feature flags. Use `cfg` only to distinguish target platforms.
- Compatibility devices: aliases, dual decoders, version shims, or old paths kept "just in case".
- Policy written separately at each call site.
- Escape hatches: `_ => unreachable!()` on an enum, `allow` attributes that silence lints, `let _ =` that discards errors, and `unwrap()` in library code.

## 9. Review checklist

1. Which core mechanism does this change fix or add? Why does no special case remain?
2. Is the fact this change deals with written anywhere else? If so, were the copies removed?
3. If a new branch, flag, or second path appeared, is it a sign that the model is wrong?
4. Does the data structure guarantee the properties that must hold? Is the complexity bound stated?
5. Do types prevent invalid states? Are errors expressed as types?
6. Does state that changes together change through one transition method?
7. Is the structure such that the next feature will be a small diff?
8. Do the surrounding files meet the same bar?
9. Is each function and each type one concept?

## 10. Exceptions

When a rule must be broken, write down why and confine the exception to the smallest possible scope. If a limitation of an external library must be worked around, hide the workaround behind one type. If performance justifies a more complex structure, record the measurements alongside it.
