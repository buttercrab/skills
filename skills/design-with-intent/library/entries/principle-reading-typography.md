---
{
  "id": "principle-reading-typography",
  "kind": "foundation",
  "title": "Typography: distinguish preference, metrics and reading performance",
  "summary": "Evaluate type in its actual reader/task/rendering context; neither a preferred font nor an observed best-versus-worst contrast establishes a universal typeface choice.",
  "status": "needs-review",
  "availability": "partial",
  "facets": {
    "tasks": [
      "read",
      "evaluate"
    ],
    "contexts": [
      "typography",
      "individual-differences",
      "accessibility"
    ],
    "platforms": [
      "web",
      "mobile-web",
      "cross-platform"
    ],
    "character": []
  },
  "sources": [
    {
      "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC3428264/",
      "title": "Does Print Size Matter for Reading?",
      "locator": "Print-size metrics; x-height; fluent range; low-vision discussion",
      "revision": "Legge and Bigelow, 2011",
      "pinned": true
    },
    {
      "url": "https://jeffhuang.com/papers/Readability_TOCHI22.pdf",
      "title": "Towards Individuated Reading Experiences",
      "locator": "Sections 5.1.2, 6.1–6.2 and 7.3",
      "revision": "Wallace et al., TOCHI 2022; DOI 10.1145/3502222",
      "pinned": true
    }
  ],
  "evidence": {
    "mode": [
      "source-inspected",
      "empirical"
    ],
    "inspected_at": "2026-11-07",
    "freshness": "historical",
    "scope": "Original full methods and an independent review not re-read on 2026-11-07: the PMC copy and both font-paper endpoints were not accessible. Reopen the originals before quoting exact results."
  },
  "reuse": "Original decision annotation and source links only; no original paper, figures, data or third-party assets redistributed. Consult the source's terms for substantial reuse.",
  "related": [
    "standard-text-adaptation"
  ]
}
---

# Typography: distinguish preference, metrics and reading performance

## When to use

Use when selecting typography for sustained reading, interpreting a readability claim, or deciding whether a brand font conflicts with the actual reading task.

## What to inspect

In Legge/Bigelow, distinguish nominal type size, glyph metrics and visual angle. In Wallace, inspect font assignment, size normalization, exclusions, remote measurement and the within-reader comparison. The card describes a historical study whose full methods were not re-read on 2026-11-07, not a prospective personalization test.

## What to borrow and adapt

Assess actual text at intended rendering sizes, scripts, devices and viewing conditions. Separate preference from reading effectiveness and from interface hierarchy. Preserve user adaptation and investigate a real problem before imposing personalization controls.

For a long-form club, test representative passages and long titles, then consider navigation and save controls separately. A font that suits a brand heading need not be the same role as reading text.

## Mismatches and limits

Do not promise the paper's observed fastest-versus-slowest difference as a deployable speed gain. The main study did not sample every font for every reader, excluded reading disabilities and did not find one universally fastest font. It does not require an app font picker or establish that serif/sans, novelty or one CSS size causes success. Original endpoints need access verification before quoting exact measurements.
