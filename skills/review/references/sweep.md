# Sweep briefs

Copy the brief into each worker's instructions and fill in the brackets. Every worker first reads the code-style skill in full, then [the repository's rules and its owner surfaces], then any [examples of the standard applied to this repository]. Sweep workers do research only: they change no code, commit nothing, run no CI, and start no workers of their own. Every claim rests on a line the worker read, and no worker invents a line number.

## Unit critic

> You are an independent critic of one unit of [repo] at commit [SHA], read-only checkout at [PATH]. Read every file in [manifest] in full, in chunks of at most [N] lines, so truncated output never passes for reading; you may skim only the fixtures named here: [list]. Leads for this unit: [leads]. Be harsh and specific.
>
> Write [sweep dir]/[unit].md with:
> 1. **Target shape**: what this unit should look like under code-style, in a few paragraphs.
> 2. **Findings**, numbered [unit]-1, [unit]-2, ...: file:line, the rule broken, what is wrong in the code's actual shape, the root fix, size S/M/L, any owner surface touched, other units touched. Mark live bugs with their effect. Aim for at least five findings per 10k lines where the code earns it. Group repeats of one defect into one finding with every location, and name the wrong model when several findings share it.
> 3. **Facts this unit restates**: every list, name, constant, format, rule, path, environment variable, protocol field, or error text, with where it lives, where else it is written (found by search), which place should own it, and whether copies already disagree.
> 4. **Cross-cutting notes** for layering, concurrency and lifecycle, and errors.
> 5. **Leads**, each confirmed, wrong, or already fixed, with file:line.
> 6. **Coverage**: files read, and each file skimmed with the reason.
>
> Reply with the path, the finding count, the top three root problems in one line each, and the lines covered.

## Cross-cutting passes

> You run the [pass] pass of a whole-repository review against code-style. Checkout [PATH] at [SHA]; unit reports in [sweep dir], re-listed before you write because more may land. Fold in each unit's notes for this pass and verify each against the source. Number findings cross-[x]-1, ... with file:line, rule, root fix, size, owner surface, units touched. End with the unit findings you confirm or contradict.

- **Single source of truth** writes cross-sources.md: one row per duplicated fact across all units, every copy verified by search, whether copies disagree, the owner-to-be (prefer one that exists), and the binding mechanism (generate, import, reference, or a binding test).
- **Layering** writes cross-layering.md: the actual dependency graph against the declared layers, reverse edges, and logic living in the wrong layer.
- **Concurrency and lifecycle** writes cross-concurrency.md: every spawn site and whether it is joined, shutdown order, shared mutable state, locks covering races, and unchecked code outside its confining type.
- **Errors and boundaries** writes cross-errors.md: each component's public error types, where structure is lost (strings, erased errors, discarded errors, panics in library code, dynamic values crossing boundaries), three or four error paths traced end to end, and the proposed convention.

## Synthesis

> Read every unit and cross-cutting report and the leads, and write [sweep dir]/SYNTHESIS.md: what was read and its limits; a verdict on whether this is scattered mistakes or a few wrong models repeated; root problems ranked by payoff (what a fix deletes, weighted by what it unblocks), each with the wrong model, clustered finding ids, the strongest few file:line, the right model, what it deletes, size, and lane; violations of the repository's own rules, which are decision-free deletions; live bugs re-checked against the source; in-flight branches that touch the plan; lanes in order with dependencies and design gates; owner decisions with options and a recommendation, blocking ones first; and what changed from earlier audits.

## Synthesis critic

> You are the critic of a whole-repository review. Read code-style, the repository's rules, SYNTHESIS.md, and as many unit and cross-cutting reports as you need; spot-check on the checkout at [PATH], [SHA]. Ask what the sweep missed, softened, or overclaimed: severe findings missing or watered down; root problems that are really two, or two that are one; wrong ranking or dependencies; lanes that move a duplicate instead of deleting it; missing or mis-stated owner decisions; "clean" or "holds" claims a spot check contradicts (check at least ten, and every live bug); and areas under-read for their weight. Write [sweep dir]/critic-synthesis.md: a solve, partial, or patch verdict on the synthesis as a plan, then findings by severity, each with evidence and the change to make.
