# Sweep briefs

Copy the brief into each worker's instructions and fill in the brackets. Every worker first reads the code-style skill in full, then [the repository's rules and its owner surfaces], then any [examples of the standard applied to this repository]. Sweep workers do research only: they change no code, commit nothing, run no CI, and start no workers of their own. Every claim rests on a line the worker read, and no worker invents a line number.

## Unit critic

> You are an independent critic of one unit of [repo] at commit [SHA], read-only checkout at [PATH]. Read every file in [manifest] in full, in chunks of at most [N] lines, so truncated output never passes for reading. Leads for this unit: [leads]. Test each against the source, including the strongest explanation for why it might be intentional.
>
> Write [sweep dir]/[unit].md with:
> 1. **Target shape**: what this unit should look like under code-style, in a few paragraphs.
> 2. **Findings**, numbered [unit]-1, [unit]-2, ...: file:line, the rule broken, condition and consequence, evidence, the root fix, size S/M/L, any owner surface touched, other units touched. Separate verified bugs from unverified risks. Group repeats of one defect into one finding with every location, and name the wrong model when several findings share it.
> 3. **Facts this unit restates**: every list, name, constant, format, rule, path, environment variable, protocol field, or error text, with where it lives, where else it is written (found by search), which place should own it, and whether copies already disagree.
> 4. **Cross-cutting notes** for layering, concurrency and lifecycle, and errors.
> 5. **Leads**, each confirmed, wrong, or already fixed, with file:line.
> 6. **Coverage**: files read, and any gaps with the reason. Return incomplete coverage for a full read before synthesis.
>
> Reply with the path, the finding count, the most consequential root problems if any, and the lines covered.

## Cross-cutting passes

> You run the [pass] pass of a whole-repository review against code-style. Checkout [PATH] at [SHA]; unit reports in [sweep dir], re-listed before you write because more may land. Fold in each unit's notes for this pass and verify each against the source. Number findings cross-[x]-1, ... with file:line, rule, root fix, size, owner surface, units touched. End with the unit findings you confirm or contradict.

- **Single source of truth** writes cross-sources.md: one row per duplicated fact across all units, every copy verified by search, whether copies disagree, the owner-to-be (prefer one that exists), and the binding mechanism (generate, import, reference, or a binding test).
- **Layering** writes cross-layering.md: the actual dependency graph against the declared layers, reverse edges, and logic living in the wrong layer.
- **Concurrency and lifecycle** writes cross-concurrency.md: every spawn site and whether it is joined, shutdown order, shared mutable state, locks covering races, and unchecked code outside its confining type.
- **Errors and boundaries** writes cross-errors.md: each component's public error types, where structure is lost (strings, erased errors, discarded errors, panics in library code, dynamic values crossing boundaries), representative error paths traced end to end, and the proposed convention.

## Synthesis

> Read every unit and cross-cutting report and the leads. Write [sweep dir]/SYNTHESIS.md: coverage and gaps, changes since earlier audits, and root problems ranked by consequence. For each, show the mistaken model, finding IDs, strongest file:line evidence, proposed model, what it removes, size and lane. Recheck live bugs against source.
>
> Check proposed removals against supported callers and compatibility promises. A style violation doesn't authorize changing a public contract. Put blocking owner decisions first, with options and a recommendation. Sequence lanes around dependencies, design gates and in-flight branches.

## Synthesis critic

> You are the critic of a whole-repository review. Read code-style, the repository's rules, SYNTHESIS.md and the unit and cross-cutting reports you need. Verify every live bug and challenge high-impact “clean” claims at [PATH], [SHA]. Look for missed or softened findings, overclaims, bad grouping or sequencing, fixes that merely move duplication, missing owner decisions and under-read areas. Write [sweep dir]/critic-synthesis.md: a solve, partial or patch verdict on the plan, then findings by severity with evidence and the change to make.
