# Errata: architecture assessment, run 2026-11-07

These dated notes correct the frozen records of [run 2026-11-07](runs/2026-11-07/README.md), its [corrections](corrections/manifest.json) and their reviews. The records stay unchanged, as [library maintenance](../../library-maintenance.md) requires; read them together with these notes.

## 2026-12-03: the run has 12 Mermaid blocks, not 13

Four sentences count 13 diagram blocks:

- [results.md:25](results.md) says "7 of 13 passed; 6 sequence blocks failed".
- [results.md:27](results.md) says "All 13 corrected blocks parse".
- [runs/2026-11-07/README.md:10](runs/2026-11-07/README.md) says "Seven of thirteen blocks parsed, six sequence blocks failed".
- [correction-review.md:9](correction-review.md) says the corrected result reports "all thirteen corrected blocks syntax-valid".

The data has 12. [diagram-syntax-original.json](runs/2026-11-07/diagram-syntax-original.json) holds 12 results, 6 `syntax-valid` and 6 `parse-failed`. [diagram-syntax-corrected.json](corrections/diagram-syntax-corrected.json) holds 12 results, all `syntax-valid`. The five `runs/2026-11-07/assessments/*/diagrams.md` files contain 3, 2, 2, 2 and 3 Mermaid blocks, and the five `corrections/*/diagrams.md` copies contain the same.

The correct statement is: 6 of 12 blocks passed and 6 sequence blocks failed; all 12 corrected blocks parse. The failure count, its cause (unescaped semicolons in sequence messages) and every judgment in [review.md](review.md) are unaffected.

## 2026-12-03: the checkers and recorded paths only work on the author's machine

[check-assessments.mjs](runs/2026-11-07/check-assessments.mjs) hard-codes its input root as `/Users/jaeyong/skills/docs/evaluations/architecture-library/runs/2026-11-07/assessments` (line 6) and writes its result to `/private/tmp/architecture-assessment-diagram-results.json` (line 16). [check-diagrams.mjs](corrections/check-diagrams.mjs) uses the same two paths as defaults when no arguments are given (lines 6 and 16). Both import Mermaid from a `./node_modules` directory that is not in the repository (line 5). Neither script runs as shipped on another machine; the recorded JSON results above are the evidence.

The run's `run-manifest.json` and the assessments' `COMMON.md`, `receipts.json`, `work-log.md` and `assessment.md` files record `/Users/jaeyong` and `/private/tmp` paths where the run took place. Those paths do not resolve anywhere else; the copies archived under `runs/2026-11-07/` are the durable artifacts.
