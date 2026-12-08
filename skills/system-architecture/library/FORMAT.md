# Architecture and repository resource card format

Canonical entries are UTF-8 Markdown in `library/entries/<id>.md`, with a strict JSON object between `---` lines. Generated indexes are views of these original annotations. No upstream source body or artwork is redistributed.

Required metadata:

- `id`: lowercase hyphenated filename stem, opaque (a prefix carries no classification); `kind`: `system`, `pattern`, `foundation`, `notation`, `tool`, `repository`, `guide`, `standard`, or `study`. The first five describe architecture resources, and the last four repository-structure resources.
- `title`, `summary`: concrete transferable mechanism, not a quality ranking.
- `status`: `curated`, `candidate`, `needs-review`, or `retired`.
- `availability`: `public`, `partial`, `local-only`, or `unavailable`.
- `facets`: unique slug lists for `tasks`, `contexts`, `qualities`, `languages`, `scale`; a list may be empty when the facet does not apply (architecture cards usually leave `languages` empty, repository cards `qualities`). Labels come from each facet's closed set; [VOCABULARY.md](VOCABULARY.md) states the label rules.
- `sources`: nonempty objects with `url`, `title`, `locator`, `revision`, `pinned`. Prefer immutable commit URLs for inspected code and version/section IDs for standards/papers. Mutable documentation needs an explicit access/version boundary.
- `evidence`: mode list, `inspected_at` ISO date, `freshness` (`versioned`, `live-at-inspection`, `historical`, `unknown`), and `scope`. A source's `pinned` is `true` when its revision fixes the content the card relies on (a commit, release, version or dated publication) and `false` when the source can change after inspection (a live page, default branch or unversioned documentation); a card with any unpinned source has freshness `live-at-inspection`, and validation enforces this. An earlier evidence pass the card does not cite is not an inspection: write `not re-read on <date>` for what it covered, never `inspected`. Modes: `source-inspected`, `documented-flow`, `visual-inspected`, `interaction-tested`, `empirical`, `conceptual`, `discovery-only`, `partial`. Reading implementation/config/tests is not execution, deployed topology or current operational guarantees.
- `reuse`: original annotations and links, copying/asset limits; `related`: existing card IDs. Each relation is stored once, on the card whose ID sorts first in code-point order (`-` before digits before letters), so it lists only IDs that sort after its own; the generated views and `show` list each relation on both cards. A relation is undirected.

Required body sections for all cards: `## When to use`, `## What to inspect`, `## What to borrow and adapt`, `## Mismatches and limits`.

System cards also require `## Architecture trace`: a concrete behavior/change → owning boundary/state → selected implementation/config/test or first-party specification → claimed guarantee/failure limit. Inspect normally at least three substantive source locations; a README architecture picture alone is insufficient for implementation claims. Papers/docs-only cases are valid if clearly labeled with their actual evidence scope.

System and notation cards require `## Diagram implications`: what question/view is useful, which boundaries/arrows/state/failure points it must expose and what cannot be inferred. Diagram source inspection differs from actual visual viewing/rendering; do not claim the latter from an image URL or Mermaid text. Never require all C4/UML levels for a small problem.

Ordinary read-only tracing can use `source-inspected` without flow receipts. If `documented-flow` is used, include `flow_evidence` objects with URL, locator, sequence (nonempty string or list) and method. `visual-inspected` requires `visual_evidence` URL/locator/observed/method. `interaction-tested` additionally requires flow_evidence and `interaction_evidence` URL/actions/observed/method. No executions are required for curation.

Explain when a mechanism should not transfer: workload, failure assumptions, team capability, operations budget, state/transaction ownership, deployment constraints or evidence limitations. A source count or famous system does not establish superiority. Formal results retain their exact model; published measurements remain authors' reports unless reproduced. Historical inspection can be retained only with attribution and honest freshness/access scope.

Repository cards require `## Change path`: a concrete trigger → authoritative input → source/tests/docs/configuration touched → relevant validation/distribution. Identify what was actually followed and what remains unknown. Root tree listings alone do not establish this path. Guides/standards/studies should give a concrete application contrast rather than a universal checklist.

Each repository card should inspect multiple substantive artifacts (normally a contributor/entry document, an authoritative source/manifest/build input, and a test/CI/documentation/release boundary). Use enough evidence for the claimed mechanism; do not pad counts. Keep sources exact and narrow. Explain context mismatch: a mature monorepo may illustrate source authority while imposing unsuitable governance cost on a two-person library.

Candidate discovery and curated support are different statuses. A failed lookup is not evidence of nonexistence. If a source or requested artifact is unavailable, preserve the access gap and narrow the claim. Direct evidence may contradict a popular README account; reconcile the difference. Do not interpret missing inspected proof as a demonstrated defect.
