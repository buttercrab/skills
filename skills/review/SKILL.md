---
name: review
description: "Use when asked to review, critique, or audit work someone already produced: gate a design note or diff against code-style with a verdict, check claims, a diagnosis, or completion against current evidence, or, only when explicitly asked, sweep a whole repository into a full report."
metadata:
  dependencies: code-style, writing
---

# Review

A review judges work against evidence, not against the author's description of it. Its job is to find what is wrong, missing, or unproven, so it gives no praise and leaves formatting nits to the formatter. A finding is worth reporting only when someone can point at it: a file and line at a pinned revision, a command and its output, a requirement and the evidence that meets or misses it. Missing proof and a demonstrated defect are different findings; say which one you have. "No supported findings in what I inspected" is an honest result and does not prove the work correct beyond that scope.

The author of the work never reviews it. Run the critic as a separate worker that sees only the work and the brief, because an author's context makes its own gaps invisible. When no separate worker is available, use a fresh session; if that is impossible too, say in the result that the review was not independent.

Pick the mode from what was asked. A design or a diff whose quality is in question is a gate review, including a change that already landed when the question is whether to keep it as it is. A claim, a status report, a diagnosis, or "is this done?" is an audit. A whole repository or large area reviewed end to end is a sweep, and because a sweep costs many workers and hours, run it only when the person explicitly asks for one; otherwise offer it and do a gate or audit of the part in question.

## Gate review

Open the code-style skill and read it in full first; it is the standard. Also read the repository's own rules (agent guides, contributor docs), because breaking those is a finding of its own, and learn which surfaces are owner surfaces: public or semantic contracts such as protocols, storage formats, CLI flags, config keys, and public APIs, whose change needs the owner's word.

Give the critic any examples the repository has of its standard applied to its own code. For a design gate, the note should state the core mechanism, what it deletes with file:line, the complexity bound, the surfaces it touches, and the test that fails before the change; a note missing these is itself the first finding. For a diff gate, fetch the exact head commit and read the full diff and the surrounding code it touches. The description is a claim, not evidence.

The verdict is one of three, because the question a gate answers is whether the change fixes the root:

- **solve**: the root cause is fixed and nothing is left over.
- **partial**: a real mechanism with leftovers. Each leftover gets file:line and its fix, and is fixed in the same change unless it is bigger than the change, in which case it becomes a named, filed follow-up.
- **patch**: the change treats symptoms; back to design.

List findings most severe first. Each names the location, the code-style rule it breaks in plain words, what is wrong in the code's actual shape, and the root fix: the mechanism that makes the problem impossible, not a local edit. A finding that is really a choice for the owner, such as changing a public contract, is stated as a decision with options and a recommendation rather than forced into a rule. Send the findings to the author verbatim. The gate passes on solve, or on partial with every leftover fixed or filed. A re-review at the new head takes the previous findings as input, marks each fixed (with the commit) or still open, looks for problems the fix introduced, and gives a fresh verdict.

## Audit

An audit answers a specific question, such as "does this work?", "is this finished?", or "why does this fail?", with evidence at the same scope as the claim. A green unit test is evidence for that unit, not for a deployment or a user flow, and a status report is a claim to check against source and behavior, not independent verification.

Pin what you are judging (a revision, a runtime, an artifact) and refresh volatile state when the answer depends on it. For a completion audit, list each requirement the person set, in their exact terms, and mark it met, violated, or unverified with the evidence; an easier proxy check does not satisfy a named gate. For a diagnosis, follow the causal path rather than building a ledger. For each candidate defect, find the concrete trigger, the reachable path, and the wrong result; then try the strongest innocent explanation (intended compatibility, a guard elsewhere, stale state) before keeping it. Reproduce when it is useful and permitted, and keep the command, revision, and output so someone can repeat it. Security findings need a reachable trigger and an unsafe result, checked with negative cases; otherwise call them unverified risks.

An audit inspects; it does not fix. Check what an unfamiliar test or setup command does before running it, run ordinary tests and reproductions in an isolated copy when they could change the reviewed checkout, and do not migrate data, deploy, or edit the product under review unless fixing was also asked. Lead the result with the answer, then findings in impact order, each with condition, consequence, location, evidence, and the fix or check that settles it. Severity describes impact and confidence describes the strength of the evidence; report both rather than letting one stand in for the other. Say what you could not inspect.

## Repository sweep

Open the code-style skill first, as for a gate. A sweep is research: its workers read and report and never change the checkout. Every step writes its output to a file in one sweep directory, so each later step reads reports rather than memory. The briefs for each worker are in [sweep briefs](references/sweep.md).

1. **Pin the revision.** Every file:line in every report refers to it.
2. **Split into units** by concern, each under about 35k lines, with an exact file manifest. The manifests together cover every tracked text file exactly once; name each exclusion (lockfiles, generated files checked elsewhere) with its reason, and check that the union equals the tracked file list.
3. **Collect leads** from earlier audits and known complaints. They are leads, not coverage, and each must be confirmed or refuted in its unit.
4. **Run one unit critic per unit**, in parallel when workers are available and in waves within the host's concurrency cap; otherwise one after another, each in a fresh context. Never merge units or lower the reading bar to save time.
5. **Send shallow reports back once**, naming the files to read in full.
6. **Run the cross-cutting passes** over all unit reports: single source of truth, layering and dependency direction, concurrency and lifecycle, errors and typed boundaries.
7. **Write the synthesis**, then have a **fresh critic** review it for what the sweep missed, softened, or overclaimed. Re-verify every disputed claim and record what changed.
8. **Write the full report** for the person. Open the writing skill first and follow it: big picture first, every root problem explained, decisions with options and a recommendation, in the reader's language.

Track cost as you go (workers, tokens or money, wall time); the report states it.

The bars that make a sweep worth reading:

- **Full reads, not greps.** Every manifest file is read in full, in chunks small enough that truncated output cannot pass for reading. Search finds copies; it never counts as coverage.
- **Evidence on every finding**, from a line the critic actually read. Repeated instances of one defect are one finding listing every location.
- **Wrong model to right model.** Each root problem names the wrong model in one sentence, the right model, and what fixing it deletes. A list of symptoms is not a root problem.
- **Count duplicated facts**, how many copies already disagree, and the owner each should bind to; most owners already exist.
- **Live bugs are verified** and assigned to the work that fixes them.
- **The synthesis gets its own critic**, and the report says what it changed.
- **Coverage limits are named**: what was excluded, truncated, or under-read.
