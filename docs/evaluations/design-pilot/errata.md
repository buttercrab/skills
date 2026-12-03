# Errata: design-with-intent pilot, run 2026-11-07

These dated notes correct the frozen records of the pilot [results](results.md) and its [run archive](runs/2026-11-07/manifest.json). The records stay unchanged, as [library maintenance](../../library-maintenance.md) requires; read them together with these notes.

## 2026-12-03: links and artifact paths only resolve on the author's machine

[skill-review.md](skill-review.md) links its five locations (lines 9, 11, 21, 22 and 25) to absolute paths under `/Users/jaeyong/skills/skills/design-with-intent/`. Those links are dead everywhere else. They name line numbers in the v1 skill that the review read; [package-v1.json](runs/2026-11-07/package-v1.json) preserves that text, and the files under `skills/design-with-intent/` have changed since, so the line numbers do not match the current skill.

[source-review-core.md](source-review-core.md) (lines 30, 57, 84, 109, 134 and 159) and [source-review-boundary.md](source-review-boundary.md) (lines 23, 50 and 77) name each reviewed artifact as `/private/tmp/design-with-intent-pilot-20261107/review-input/<label>/index.html`. That temporary directory no longer exists. The archived copies are under [runs/2026-11-07/artifacts](runs/2026-11-07/artifacts/): [review-condition-map.json](runs/2026-11-07/review-condition-map.json) maps each core label to its trial directory, and every mapped `index.html` matches the recorded SHA-256. The boundary probes keep their labels (`artifacts/probe-04`, `probe-05` and `probe-06`).

The run manifests and the artifacts' `work-log.md` files also record `/Users/jaeyong` and `/private/tmp` paths where the run took place. Those paths do not resolve anywhere else.
