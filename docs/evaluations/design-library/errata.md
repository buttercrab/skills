# Errata: design library evaluation, run 2026-11-07 and real-project trial

These dated notes correct the frozen records of the library [results](results.md), [run 2026-11-07](runs/2026-11-07/README.md) and the [real-project trial](real-project-taster/brief.md). The records stay unchanged, as [library maintenance](../../library-maintenance.md) requires; read them together with these notes.

## 2026-12-03: prototype and checkout paths only resolve on the author's machine

[gallery-trial.md](real-project-taster/gallery-trial.md) names its two prototypes by absolute paths under `/Users/jaeyong/.codex/visualizations/` (lines 34 and 54). Neither file is in the repository, so no reader can open them. [brief.md:9](real-project-taster/brief.md) and [gallery-trial.md:61](real-project-taster/gallery-trial.md) name the author's local Taster checkout at `/Users/jaeyong/Development/Github/taster`; the change applied there is preserved as [visual-collection.patch](real-project-taster/visual-collection.patch) and [visual-collection-tested.patch](real-project-taster/visual-collection-tested.patch).

The run's manifests and the trials' `work-log.md` files record `/Users/jaeyong` and `/private/tmp` paths where the run took place, and [results.md](results.md) quotes one in its case 05 note. Those paths do not resolve anywhere else; the copies archived under `runs/2026-11-07/` are the durable artifacts.
