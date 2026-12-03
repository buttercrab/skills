---
{
  "id": "craft-julia-evans-explanation-gaps",
  "kind": "guide",
  "title": "Julia Evans: diagnose confusing explanations",
  "summary": "Test background assumptions, concrete examples and missing causal bridges against a particular learner.",
  "status": "curated",
  "availability": "public",
  "facets": {
    "tasks": [
      "frame",
      "explain",
      "revise"
    ],
    "genres": [
      "explanation",
      "tutorial",
      "article"
    ],
    "languages": [
      "english"
    ],
    "contexts": [
      "technical-documentation",
      "prerequisite-knowledge"
    ]
  },
  "sources": [
    {
      "url": "https://jvns.ca/blog/confusing-explanations/",
      "title": "Julia Evans: Patterns in confusing explanations",
      "locator": "All 13 patterns, especially audience assumptions, strained analogies, realistic examples, missing information, unsupported statements and what without why",
      "revision": "Author post dated 2021-08-19; inspected 2026-11-08"
    }
  ],
  "evidence": {
    "mode": [
      "source-inspected",
      "conceptual"
    ],
    "inspected_at": "2026-11-08",
    "freshness": "live-at-inspection",
    "scope": "Relevant primary text sections identified in source locators inspected; craft guidance and original transfer analysis, not empirical reader testing."
  },
  "reuse": "Original annotations and application contrasts with links; no source passages, examples, images or author-voice imitation redistributed.",
  "related": [
    "example-inside-git-inspectable-objects",
    "craft-google-audience"
  ]
}
---

## When to use

An explanation seems obvious to experts but loses someone approaching the topic now. Ask a specific intended learner what they recognize and where their understanding breaks, rather than treating the writer's own learning history as universal.

## What to inspect

Inspect how Evans distinguishes useful technical terms from empty labels, realistic examples from decorative ones, and a bounded analogy from an elaborate competing model. Her audience discussion includes changing background knowledge over time.

## What to borrow and adapt

For an explanation of retries, begin with one failed operation and the concrete question of what happens on a second attempt. Introduce the relevant state before naming a general abstraction. If an analogy helps explain repetition but fails for side effects, state that boundary. Label a deliberately wrong approach before asking the reader to inspect it; do not let it masquerade as advice.

## Mismatches and limits

This is a practitioner's self-observation with examples, not a controlled comparison of teaching methods. One imagined reader can focus a draft but cannot represent every reader; actual feedback is stronger. Do not invent personal experience, learner testimony or causal reasons to make prose engaging. Not every explanation must start concretely: experts may prefer a formal model or concise definition.

