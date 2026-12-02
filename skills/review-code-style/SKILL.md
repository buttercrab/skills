---
name: review-code-style
description: Review code against the code-style skill as an independent, harsh critic. Gate a design note or a diff with a solve, partial, or patch verdict, or sweep a whole repository with per-unit critics, cross-cutting passes and a critic-reviewed synthesis, ending in a self-contained, decision-first full report. Use when asked to critic-review a design or pull request against the code style, or to review an entire repository or large area against it.
---

# Review Code Style

The standard is the `code-style` skill. Read it in full before every review and cite its sections as §n. Do not restate its rules in briefs, findings or reports; name the section and say how the code breaks it. If the repository has its own rules (an AGENTS.md, a contributor guide), they apply too, and breaking them is a finding of its own. Learn which of its surfaces are owner surfaces: public or semantic contracts such as protocols, storage formats, CLI flags, environment variables, public APIs, configuration keys and spec semantics. Findings that touch one say so, because changing it needs the owner. If the repository has examples of the standard applied to its own code, give them to every critic.

The job is to find why a change or a codebase is a patch, not to approve it. No praise, and no nits the formatter owns. The author of the work never reviews it: run the critic as a separate worker that sees only what this procedure gives it. When the host cannot start one, use a fresh session; if even that is impossible, say in the verdict that the review was not independent.

Related skills, mentioned once: audit-technical-work checks claims and completion against evidence, refactor-by-invariant carries out a behavior-preserving restructuring that a review recommends, and repository-quality assesses maintenance paths and docs rather than code style.

## Choose the mode

- **Gate review**: one design note before code, or one diff at an exact head. Produces a verdict and findings.
- **Full sweep**: a whole repository or a large area. Produces unit reports, cross-cutting reports, a synthesis, a critic of the synthesis, and the full report.

## Gate review

**Inputs.** For a design gate: the design note, which states the core mechanism, what it deletes with file:line, the complexity bound, the surfaces it touches, and the test that fails before the change. For a PR gate: the change and its exact head commit. Fetch that head, read the full diff and the surrounding code it touches. The description is the author's claim, not evidence.

**Review.** Give the critic the brief in [briefs](references/briefs.md#gate-critic). It owns the checks: name the core mechanism, question every new branch, find every other copy of each fact the change touches, and test the data structures, the types, the surroundings, and whether the next feature would be a small diff.

**Verdict**, exactly one of:

- **solve**: root cause fixed, nothing left over.
- **partial**: a real mechanism plus leftovers. Each leftover has file:line and its fix. The author fixes leftovers in the same change unless one is bigger than the change; then it becomes a named, filed follow-up.
- **patch**: back to design.

Then findings, most severe first, each with file:line (or the design note's section), the §n it breaks, what is wrong, and the root fix: the mechanism that makes the problem impossible, not a local edit.

**After the verdict.** Send the findings to the author verbatim. The gate passes only on solve, or on partial with every leftover fixed or filed. After fixes, review again at the new head with the previous findings as input: mark each one fixed (with the commit) or still open, look for new problems the fix introduced, and give a fresh verdict. Record each verdict in one line wherever the work is tracked.

## Full sweep

A sweep is research: its workers change no code, do not touch the checkout and run no CI. Every step writes its output to a file in one sweep directory, so later steps read reports, not memory.

1. **Pin the revision.** Record the commit. Every file:line in every report refers to it.
2. **Split into units.** Write an exact file manifest per unit. Together the manifests cover every tracked text file, with no file in two units. Exclude only lockfiles and generated files you have confirmed are regenerated and checked elsewhere, and name each exclusion with its reason. Split by concern: a component with its tests, or one surrounding area (docs, examples, scripts and tooling, CI and top-level tests, editor or web assets). Keep each unit under about 35k lines; split a large component into several units rather than letting one critic skim. Check that the union of the manifests equals the tracked file list.
3. **Collect leads.** Earlier audits, reviews and known complaints are leads, not coverage. Every lead that falls in a unit must be confirmed or refuted with file:line in that unit's report.
4. **Run one unit critic per unit** with the brief in [briefs](references/briefs.md#unit-critic). Each reads every file in its manifest, tests included, and writes one report. The report covers the target shape, findings grouped by root model, the facts the unit restates, notes for the cross-cutting passes, verdicts on the leads, and coverage. The critic then reports back the path, the finding count, its top three root problems and the lines covered.
5. **Check depth and send back once.** A report is shallow when it has fewer than about 5 file:line findings per 10k lines, no target shape, test files that were grepped, skimmed or cut off by truncated output, or no coverage line per file. Send it back once, naming the files to read in full.
6. **Run the cross-cutting passes** once every unit report is in, with the briefs in [briefs](references/briefs.md#cross-cutting-passes): (a) single source of truth, (b) layering and dependency direction, (c) concurrency, lifecycle and ownership, (d) errors and the typed boundaries between components. Passes b, c and d may start while the last units finish; pass a needs every unit's restated facts. Add a pass only for an axis the repository's shape demands.
7. **Write the synthesis** with the brief in [briefs](references/briefs.md#synthesis), which owns its outline: root problems as wrong models ranked by payoff, rule violations, live bugs, colliding in-flight changes, lanes, owner decisions and what changed from earlier audits. Where the work is already tracked as lanes or issues, re-cut and rewrite those rather than filing duplicates.
8. **Critic the synthesis** with a fresh critic using the brief in [briefs](references/briefs.md#synthesis-critic): what did the sweep miss, soften or overclaim? It gives a verdict like a gate. Re-verify every disputed claim against the source, fold in what holds, and record what changed and what you rejected with the reason.
9. **Write the full report** from the synthesis and its critic, following [the report template](references/report-template.md), in the reader's language.

### Orchestration

With subagents or parallel workers, run unit critics in parallel against a read-only checkout of the pinned revision. Respect the host's concurrency cap and run in waves, starting the next unit as each slot frees. Tell workers not to start their own workers: on many hosts those count against the same cap. Check that every start was accepted.

Without parallel workers, run the units one after another, each in a fresh context when possible, writing each unit report to disk before starting the next. Never merge units or lower the reading bar to save time; a slower sweep is still a sweep, and a sampled one is not.

Track the cost as you go (tokens, money, workers, wall time); the report states it.

### Quality bars

These are what made the sweep worth reading. Do not relax them.

- **Full reads, not greps.** Every file in a manifest is read in full, tests and large test files included. Read long files in chunks of at most 400 lines so truncated tool output cannot pass for reading. A search is for finding copies, never for coverage. Only generated or snapshot fixtures may be skimmed for shape, and each one is named.
- **Evidence on every finding.** Each finding cites file:line at the pinned revision, from a line the critic actually read. A claim nobody can point to is dropped. Repeated instances of one defect form one finding that lists every location, so the count of distinct root problems stays honest.
- **Claims are spot-checked.** Cross-cutting passes verify the unit notes they fold in, and the synthesis critic spot-checks at least ten claims against the source, especially any marked clean or holding.
- **Wrong model, right model, deletions.** Each root problem names the wrong model in one sentence, the right model, and what fixing it deletes. A list of symptoms is not a root problem.
- **Count duplicated facts.** Count the facts written in two or more places and how many of those copies already disagree. For each, name the owner, which usually already exists.
- **Prefer existing owners.** Most fixes bind copies to an owner that already exists in the tree. Name the few mechanisms that genuinely do not exist yet.
- **Bugs are verified and owned.** Each live bug has evidence, its effect, and the lane that fixes it.
- **The synthesis gets its own critic,** and the report says what that critic changed.
- **Decisions carry options and a recommendation,** with the ones that block a lane first. Anything the repository's rules already decide is a rule violation to delete, not a decision.
- **Coverage limits are stated** by name: what was excluded, truncated, filtered or under-read relative to its weight.
