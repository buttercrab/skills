---
{
  "id": "flow-figma-ui3-state-visibility",
  "kind": "example",
  "title": "Figma UI3: visible state in repeated expert work",
  "summary": "Use a documented redesign reversal to distinguish hiding an infrequent action from hiding a frequently inspected value.",
  "status": "curated",
  "availability": "public",
  "facets": {
    "tasks": [
      "inspect",
      "configure",
      "compare"
    ],
    "contexts": [
      "creative-tools",
      "expert-work"
    ],
    "platforms": [
      "desktop-web",
      "web"
    ],
    "character": []
  },
  "sources": [
    {
      "url": "https://www.figma.com/blog/our-approach-to-designing-ui3/",
      "title": "Figma on Figma: Our approach to designing UI3",
      "locator": "Docked panels; Blend modes: Bridging past and present; clip-content discussion",
      "revision": "2024-10-01 first-party account",
      "pinned": true
    }
  ],
  "evidence": {
    "mode": [
      "source-inspected",
      "documented-flow",
      "visual-inspected"
    ],
    "inspected_at": "2026-11-07",
    "freshness": "historical",
    "scope": "Historical first-party redesign account read; embedded blend-mode and clip-content exploration screenshots visually inspected. No authenticated current-product interaction."
  },
  "flow_evidence": [
    {
      "url": "https://www.figma.com/blog/our-approach-to-designing-ui3/",
      "locator": "Docked panels; Blend modes: Bridging past and present; clip-content discussion",
      "sequence": [
        "Inspect current property",
        "Expose or change value",
        "Continue canvas work; compare cost of repeatedly opening a control"
      ],
      "method": "Teaching abstraction of the first-party redesign account, not an exact observed interaction sequence or interaction test."
    }
  ],
  "reuse": "Link and original annotation only. No upstream screenshots, assets or instructions redistributed; page-specific copying terms not established.",
  "related": [
    "flow-linear-triage-decisions",
    "visual-raycast-list-detail"
  ],
  "visual_evidence": [
    {
      "url": "https://www.figma.com/blog/our-approach-to-designing-ui3/",
      "locator": "Blend modes: Bridging past and present; clip-content exploration images",
      "observed": "Early blend-mode droplet control shown with an open menu; four clip-content exploratory panels compare dropdown, toggle and icon treatments. These are historical design explorations.",
      "method": "Public HTTPS page screenshots visually inspected in a desktop browser on 2026-11-07."
    }
  ]
}
---

# Figma UI3: visible state in repeated expert work

## When to use

Use when an expert repeatedly checks a property while manipulating an object: drawing tools, video editors, admin consoles, or a dense configuration panel. The match is state inspection and correction cost, not a recommendation to imitate Figma's entire layout.

## What to inspect

Read the docked-panel and blend-mode sections, then the clip-content reversal. The account explains why an icon or nested option could make the panel quieter while adding repeated inspection or action cost. It does not disclose a controlled effect estimate.

## What to borrow and adapt

Classify what users need to see separately from what they occasionally need to invoke. For an operations table, a visible nondefault allocation value might matter more than keeping every row visually identical. Compare an always-visible value with a compact default-state control; retain a clear route for changing or removing the exception.

Adapt the decision to task frequency, screen size and adjacent work. A static screenshot cannot tell how often the hidden state is checked. Ask about the actual repeated occasion before deciding whether to hide it.

## Mismatches and limits

This is a historical product-team account, not a live test of current Figma or proof against icons and progressive disclosure. An occasional novice task may benefit from more guidance and fewer simultaneous controls. The inspected images show historical explorations; they do not establish current product behavior or an aesthetic fit for another task. Linear's triage case offers a different example where explicit decisions, rather than continuous property inspection, dominate.
