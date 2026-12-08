---
{
  "id": "foundation-flp-model-lead",
  "kind": "foundation",
  "title": "FLP original proof: model inspection remains a prerequisite",
  "summary": "An original consensus impossibility lead whose deeper model/proof could not be inspected.",
  "status": "candidate",
  "availability": "partial",
  "facets": {
    "tasks": [
      "compare",
      "model-failure"
    ],
    "contexts": [
      "consensus"
    ],
    "qualities": [
      "availability",
      "correctness"
    ],
    "languages": [],
    "scale": [
      "distributed"
    ]
  },
  "sources": [
    {
      "url": "https://groups.csail.mit.edu/tds/papers/Lynch/jacm85.pdf",
      "title": "Fischer, Lynch and Paterson: Impossibility of Distributed Consensus with One Faulty Process",
      "locator": "First page and abstract; detailed model and proof not read",
      "revision": "JACM32(2), 1985; original author/institution PDF",
      "pinned": true
    }
  ],
  "evidence": {
    "mode": [
      "source-inspected",
      "partial"
    ],
    "inspected_at": "2026-11-07",
    "freshness": "historical",
    "scope": "Opening and abstract only; the original model, proof and technical report were not accessible. Candidate lead, not full-paper inspection."
  },
  "reuse": "Original annotation and links only. No papers, figures, source packages or upstream assets redistributed; copying terms not adjudicated.",
  "related": [
    "system-raft-host-integration"
  ]
}
---

# FLP original proof: model inspection remains a prerequisite

## When to use

Treat this as a discovery lead when a proposal invokes FLP or claims that consensus is impossible in practice.

## What to inspect

The retrieved opening states a possible nonterminating execution with one faulty process. The exact model and proof must be inspected before applying that result.

## What to borrow and adapt

Our application question: which timing, failure and progress assumptions does the proposed design actually make? Do not reject a consensus implementation or invent a liveness guarantee from this incomplete receipt.

## Diagram implications

A future model should separate failure assumptions, message delivery and a requested progress property. No proof-specific schedule or visually inspected figure is supplied by this card.

## Mismatches and limits

Candidate only. No model/proof review, simulation or implementation verification supports a decision here. Read the original before promoting a specific impossibility claim.
