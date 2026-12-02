# Briefs

Copy the relevant brief into each worker's instructions and fill the bracketed parts. Every brief starts the same way: read the `code-style` skill in full first, then the repository's own rules, and cite the style's sections as §n.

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
> Output a verdict (solve, partial or patch), then findings, most severe first, each with file:line, the §n it breaks, what is wrong and the root fix. No praise, no formatter nits. [For a re-review: here are the previous findings; mark each fixed with its commit or still open, and look for problems the fixes introduced.]

## Unit critic

> You are a unit critic in a whole-repository review against the `code-style` skill. Read it in full, then [the repository's rules]. Work read-only on [checkout] at commit [SHA]. Do not start workers of your own.
>
> Your manifest is [PATH]: [N] files, about [L] lines. Read every file in it, tests included, from first line to last. Read in chunks of at most 400 lines and confirm that no output was cut off; a file you only searched, skimmed or saw truncated is not read. Use search only to find where else a fact is written.
>
> Leads to confirm or refute with file:line: [list, or "none"].
>
> Be harsh: find why this unit is a patch. No praise and no formatter nits. Write [sweep dir]/[unit].md with:
>
> 1. **Target shape.** If this unit were written from scratch to the style: its core types, one mechanism per concern, its module layout. Half a page.
> 2. **Findings**, numbered [unit]-1, [unit]-2, …, each with file:line, the §n it breaks, what is wrong, the root fix (the mechanism that makes it impossible, not a local edit), size S/M/L, whether it touches a public or owner-facing surface, and the other units it touches. Mark anything that is a live bug (wrong behavior today) and give its effect.
> 3. **Facts this unit restates.** Every list, name, constant, format or rule it holds that also lives, or looks like it lives, elsewhere, with paths. Mark copies you saw disagree.
> 4. **Leads.** Each lead: confirmed or refuted, with file:line.
> 5. **Coverage.** One line per file: read fully, or exactly what was not read and why.

## Cross-cutting passes

Each pass reads every unit report and then the source, at the same commit, and writes [sweep dir]/cross-[name].md with numbered findings (file:line, §n, wrong model, root fix, size). They look across units for what no single unit critic could see.

> **(a) Single source of truth.** Merge every unit's restated facts into one inventory. Group by family (wire and storage formats, syntax and identifiers, closed vocabularies, limits and constants, paths and environment variables, error text, docs rules, test fixtures, CI and script tables, and whatever else the repository has). For each fact: every place it is written, whether the copies agree today (re-check the disagreeing ones against the source), what binds them now (generation, import, a test, or nothing), and the owner-to-be, preferring an owner that already exists. Report the totals: facts in two or more places, and how many already disagree.
>
> **(b) Layering and dependency direction.** Compare the declared layers (docs, manifests, any enforcement script) with the built dependency graph, including dev and test dependencies and files pulled in by path. List every edge that goes the wrong way, every component that holds two layers, and what the enforcement actually checks versus what it claims.
>
> **(c) Concurrency, lifecycle and ownership.** List every place that spawns threads, tasks or processes, and whether its handle is kept and joined; hand-made pools; shutdown order; races covered by locks, flags or timeouts; cleanup that bypasses destructors; resources with more than one acquire or release path.
>
> **(d) Errors and typed boundaries.** Trace errors across component boundaries: closed error types in lower layers, where they are erased to strings or codes, where callers recover meaning by matching text, discarded errors, and errors that change meaning on the way up. Also list values that cross a boundary as strings or untyped data where a type exists.

## Synthesis

> Read every unit report, every cross-cutting report and the leads. Write [sweep dir]/SYNTHESIS.md in English:
>
> 1. **What was read**: units, files, lines, the commit, exclusions with reasons, send-backs, and coverage limits by name.
> 2. **Verdict**: a few paragraphs. Is this scattered mistakes, or a small number of wrong models repeated everywhere? Where do the right owners already exist? Which mechanisms genuinely do not exist yet?
> 3. **Root problems, ranked by payoff**: the findings and duplicated facts a fix deletes, weighted by how much later work it unblocks; a small foundational fix ranks above a large leaf. For each: the wrong model in one sentence, the clustered finding ids, the strongest evidence (file:line, a few, not all), the right model, what it deletes, size, and lane.
> 4. **Rule violations**: what breaks rules the repository already has. These are decision-free deletions and go first.
> 5. **Live bugs**: a table of defect, evidence, effect and owning lane, each re-checked against the source. Withdraw anything a pass refuted and say so.
> 6. **In-flight changes**: open branches or pull requests that touch the plan's files, which lanes each blocks, file by file, and a recommendation for each.
> 7. **Lanes**: ordered, with dependencies; what can start now; what waits on which decision or change; the recommended first lanes. Each large lane is split into streams that land independently, each with a design gate.
> 8. **Owner decisions**: numbered, each with options and a recommendation, the blocking ones first.

## Synthesis critic

> You are an independent critic of a repository review's synthesis. Read the `code-style` skill, then [sweep dir]/SYNTHESIS.md, then as many unit and cross-cutting reports and source files as you need to test it. The question is: what did the sweep miss, soften or overclaim?
>
> Check that each root problem is a model and not a restatement of duplication; that roots which differ in risk are separate and roots that are one model are merged; that every live bug is real at [SHA] and has an owner; that rule violations are not dressed up as decisions; that claimed blockers hold file by file; that the lane order and dependency edges are justified; that every large lane can land in pieces; that coverage limits are stated honestly; and that nothing a cross-cutting pass refuted survives.
>
> Give a verdict (solve, partial or patch) and numbered changes, each with evidence.
