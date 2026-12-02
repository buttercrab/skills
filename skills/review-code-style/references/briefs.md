# Briefs

Copy the relevant brief into each worker's instructions and fill in the bracketed parts. Every brief starts the same way. The worker reads the `code-style` skill in full first, cites its sections as §n, and then reads [the repository's own rules]: its agent and contributor guides, and which surfaces count as owner surfaces. Owner surfaces are public or semantic contracts whose change needs the owner, such as protocols, storage formats, CLI commands and flags, environment variables, public APIs, configuration keys and language or spec semantics. If [examples of the standard applied to this repository] exist, the worker reads them too.

Sweep workers do research only. They change no code, do not commit or modify the checkout, run no CI, and start no workers of their own. Every claim rests on a line the worker read. A worker never invents a line number.

## Gate critic

> You are an independent critic. Read the `code-style` skill in full, then [the repository's rules]. You have no context beyond this brief.
>
> Review [the design note at PATH | the change NUMBER at head SHA]. For a change, fetch that head and read the full diff and the code around every hunk, not only the description. Be harsh: your job is to find why this is a patch.
>
> 1. Name the core mechanism. If you cannot, the verdict is patch.
> 2. Find every new branch, flag, special case or second path, and ask whether the model is wrong instead.
> 3. Search the whole repository for every fact the change touches and list where else it is written.
> 4. Check data structures: invariants, the complexity bound, scans or re-reads standing in for a structure, caches tied to a structural property.
> 5. Check types: distinct identifier types, closed enums, typed errors, sentinels, half-built state, state reset by one transition.
> 6. Check the surroundings the change touches: docs, examples, scripts, CI, tests.
> 7. Would the next feature here be a small diff?
>
> Output a verdict (solve, partial or patch), then findings, most severe first. Each finding has file:line, the §n it breaks, what is wrong and the root fix. No praise, no formatter nits. [For a re-review: here are the previous findings. Mark each fixed with its commit or still open, and look for problems the fixes introduced.]

## Unit critic

> You are one unit critic in a whole-repository review against the `code-style` skill. This is research only: change no code, do not commit, do not modify the checkout, run no CI. Do not start workers of your own: the slots belong to unit critics, so read your files yourself, in sequence.
>
> Read these first, in full: the `code-style` skill; [the repository's rules, including which surfaces are owner surfaces]; [examples of the standard applied, if any]. Earlier audits are leads, not coverage: [leads].
>
> The code is a read-only checkout at [PATH], commit [SHA]. Your manifest is [MANIFEST]: [N] files, about [L] lines. Read every file in it completely, tests included; do not sample. Read in chunks of at most 400 lines and confirm that no output was cut off. A file you only searched, skimmed or saw truncated has not been read. Large generated or snapshot fixtures may be skimmed for shape, but name each one you skimmed. You should search the whole repository to check whether a fact your unit holds is also written elsewhere.
>
> Be harsh: find why this unit is a patch. No praise and no formatter nits. Write exactly one file, [sweep dir]/[unit].md, with these sections:
>
> 1. **Target shape.** About half a page: if this unit were written from scratch to the style, its core types, its one mechanism per concern and its module layout, with concrete type and module names.
> 2. **Findings**, numbered [unit]-1, [unit]-2, … and ordered by severity. Each has one or more file:line, the §n it breaks, what is wrong (concretely, with the code's shape), the root fix (the mechanism that makes the defect impossible, not a local edit), size S/M/L, whether it touches an owner surface and which one, and the other units it touches. Mark live bugs (wrong behavior today) with their effect. Aim for at least 5 file:line findings per 10k lines, and more where the code earns it. Group repeated instances of one defect into one finding that lists every location, and count distinct root problems honestly. When many findings share one wrong model, say so and name the model.
> 3. **Facts this unit restates.** A table of every fact: list, name, constant, format, rule, enum of kinds, path, environment variable, protocol field, error text. Give where it lives in this unit (file:line), where else it is written (found by search) and which place should own it. Mark copies that already disagree. Be exhaustive, because this feeds the single-source-of-truth pass.
> 4. **Cross-cutting notes.** Short bullets for passes b (layering and dependency direction), c (concurrency, lifecycle and ownership) and d (errors and typed boundaries).
> 5. **Leads.** Each lead that falls in this unit, marked confirmed, wrong or already fixed, with file:line.
> 6. **Coverage.** The number of files read, and each file skimmed rather than read, with the reason.
>
> When the file is written, report the output path, the number of findings, the top three root problems in one line each, and the line count covered.

## Cross-cutting passes

Every pass shares this preamble:

> You run one cross-cutting pass of a whole-repository review against the `code-style` skill. Read it in full first, then [the repository's rules, including its declared layers and dependency rules]. The read-only checkout is at [PATH], commit [SHA]. The unit reports are in [sweep dir]. More reports may still land while you work: re-list the directory before writing and fold in any new ones, and say which are still missing. Research only: change no code, run no CI, start no workers. Be harsh, and rest every claim on a line you read, with file:line.
>
> Fold in each unit report's notes for your pass (section 4) and verify each one against the source. Number your findings cross-[x]-1, cross-[x]-2, … Each finding has file:line, §n, the root fix, size, whether it touches an owner surface, and the units it touches. End with the unit findings this pass confirms or contradicts. Report to your parent when the file is written.

**(a) Single source of truth** writes [sweep dir]/cross-sources.md.

> Merge section 3 of every unit report, plus the facts named in the other cross-cutting reports, into one inventory of duplicated facts. The same fact seen from several units is one row. For each row, give:
> - the fact;
> - every copy with path:line, verified by search on the checkout, adding copies the units missed and dropping wrong ones;
> - whether the copies already disagree, with the evidence;
> - the owner-to-be: one place, such as a type, a table, a spec section or a generated artifact, preferring one that already exists;
> - the mechanism that binds every other copy to it: generate, import, reference, or a test that binds them;
> - the lane it belongs to;
> - whether moving ownership touches an owner surface.
>
> Group the rows by family. Typical families are wire and storage formats, grammars and identifier syntax, bindings and type maps, closed vocabularies (kinds, reasons, states, statuses), limits and constants, paths and environment variables, keywords and operators, error and refusal texts, docs rules owned by one document, test fixtures and harness copies, and CI and script tables. Use the families this repository has. Output a summary with counts (facts in two or more places, and how many already disagree), the families ranked, the full table, and the list of facts whose copies already disagree. Each of those is a live bug.

**(b) Layering and dependency direction** writes [sweep dir]/cross-layering.md.

> Build the actual dependency graph from every package manifest: normal, dev and build dependencies, and features. Compare it with the intended layers in [the repository's architecture docs and rules], and with what any enforcement script really checks against what it claims. Find:
> - upward or sideways dependencies;
> - core components that name a specific library, tool, host or language, or that read the environment;
> - binaries that hold logic instead of only wiring (§6);
> - package roots that are not a table of contents, and public surface that is not contract;
> - dev dependencies or files pulled in by path that bend the layers;
> - versions declared outside the central declaration;
> - second implementations of a layer: a component that restates another's job instead of depending on it.
>
> Output the actual graph and the target graph (mermaid diagrams), then the findings.

**(c) Concurrency, lifecycle and ownership** writes [sweep dir]/cross-concurrency.md.

> Search the whole tree, product and tests, for every concurrency and lifecycle primitive in the languages it uses:
> - thread, task and process spawns, and scoped spawns;
> - shared-state primitives (reference counting, mutexes, read-write locks, condition variables), channels and atomics;
> - global or thread-local mutable state and lazily initialized statics;
> - process exit, panic or exception catching, destructors and cleanup hooks, signal handling, and unsafe code.
>
> For each site, read the surrounding code; don't just count. For each component, say who owns concurrency (§5):
> - whether spawned handles are joined;
> - whether shutdown closes inputs before joining;
> - whether panics are caught and reported to whoever waits;
> - where a race is covered by a lock, a flag or a timeout;
> - where global mutable state lives;
> - where an invariant needed on every exit path is not held by a destructor;
> - where unsafe code breaks the confinement rule.
>
> Output a per-component table of spawn sites with joined yes or no, then the findings. A typical root fix is one runtime owner per process.

**(d) Errors and typed boundaries** writes [sweep dir]/cross-errors.md.

> For every component, list its public error types and what crosses each boundary. Separate closed enums the caller can match from:
> - string results, boxed or erased errors, and string fields in error variants;
> - errors re-classified by matching message text or codes, and display text used as data;
> - errors dropped by discarding or by converting to an optional;
> - unwrap or expect in library code;
> - dynamic values such as JSON crossing internal boundaries.
>
> Trace three or four representative error paths end to end, from where the failure starts to what the user sees, and show where structure is lost. Propose the error convention: one closed error type per reusable layer, typed conversion upward, and context attached only at the application edge. Output a per-component boundary table, the traced paths and the findings.

## Synthesis

> Read every unit report, every cross-cutting report and the leads. Write [sweep dir]/SYNTHESIS.md in English:
>
> 1. **What was read.** Units, files, lines, the commit, exclusions with their reasons, send-backs, and coverage limits by name.
> 2. **Verdict.** A few paragraphs. Is this scattered mistakes, or a small number of wrong models repeated everywhere? Where do the right owners already exist? Which mechanisms genuinely do not exist yet?
> 3. **Root problems, ranked by payoff.** Many findings share one wrong model, so name the model. Payoff is the findings and duplicated facts a fix deletes, weighted by how much later work it unblocks, so a small foundational fix ranks above a large leaf. For each root problem: the wrong model in one sentence, the clustered finding ids, the strongest evidence (a few file:line, not all), the right model, what it deletes, its size and its lane.
> 4. **Rule violations.** What breaks rules the repository already has. These are decision-free deletions and go first.
> 5. **Live bugs.** A table of defect, evidence, effect and owning lane, each re-checked against the source. Withdraw anything a pass refuted and say so.
> 6. **In-flight changes.** Open branches or pull requests that touch the plan's files, file by file: which lanes each one blocks, and a recommendation for each.
> 7. **Lanes.** Map the root problems onto existing lanes or tracked issues where they exist, and re-cut them where needed. Give the order and the dependencies, what can start now, what waits on which decision or change, and the recommended first lanes. Split each large lane into streams that land on their own, each with a design gate.
> 8. **Owner decisions.** Numbered, the blocking ones first, each with options and a recommendation. Mark anything that changes an owner surface.
> 9. **Changes from earlier audits.** Which leads were confirmed, which were wider than claimed, which were wrong, and what the earlier work missed entirely.

## Synthesis critic

> You are the critic of a whole-repository review against the `code-style` skill. Research only: change no code, start no workers. Read the `code-style` skill and [the repository's rules], then [sweep dir]/SYNTHESIS.md, as many of the unit and cross-cutting reports in [sweep dir] as you need, and the leads. A read-only checkout at [PATH], commit [SHA], is for spot checks.
>
> Your question: what did the sweep miss, soften or overclaim? Be harsh. Check specifically:
>
> 1. Severe findings in the unit or cross-cutting reports that are missing from, or watered down in, the root problems, the live bugs or the lane plan.
> 2. Root problems that are really two models, two that are really one, or a model named wrongly.
> 3. Ranking errors, and dependency edges that are wrong or missing, including blockers from in-flight changes. Re-check claimed blockers file by file.
> 4. Lanes that would only move a duplicate rather than delete it, lanes too big to land as one coherent stream, and findings that are in no lane at all.
> 5. Owner decisions that are missing, mis-stated or not really owner decisions. Also the reverse: refactors that actually change an owner surface, and rule violations presented as decisions.
> 6. Places where a critic softened a claim (praise, "clean", "holds") that a spot check contradicts. Spot-check at least 10 claims on the checkout with file:line, and confirm every live bug is real at the commit.
> 7. Areas the sweep under-read relative to their weight (other languages, generated files, tooling, research code), and whether that hides a root problem.
>
> Write [sweep dir]/critic-synthesis.md: a verdict (solve, partial or patch) on the synthesis as a plan, then numbered findings ordered by severity. Each finding has evidence (file:line, or report and finding id) and the change to make.
