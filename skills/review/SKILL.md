---
name: review
description: "Use for an independent verdict on existing work: gate a design or diff, audit claims, a diagnosis or completion, or perform an explicitly requested repository sweep. Not for implementing a change or proposing a new architecture."
metadata:
  dependencies: code-style, writing
---

# Review

What decision would someone make if they believed this work was sound? Test the strongest claim that decision depends on. A plausible defect is a lead; an untested requirement is a gap. Don't turn one into the other.

A critic must be independent of the author. Give a fresh reviewer the brief and access to the work, not the author's conclusions as a starting verdict. If no independent worker or session is available, disclose that limit. Review is read-only unless fixes are also requested. Inspect unfamiliar commands first; isolate reproductions that could change the checkout. Don't deploy, migrate or change shared state to establish a finding.

## Follow the claim to primary evidence

Pin the artifact, revision or runtime and refresh volatile facts. Read the original requirement and the source, raw result or observed behavior that could establish it. Reports, including other reviewers' reports, tell you where to look. If you can't inspect the decisive evidence, say what remains unknown and which check would settle it.

For a suspected defect, show a concrete trigger, a reachable path and the wrong result. Try to break your own finding: a caller may enforce the missing guard, an old format may be required, or the run may predate the fix. Check negative cases, especially before calling a risk an exploitable flaw. Preserve the command, conditions and result of any permitted reproduction.

Report the verdict first, then findings in impact order. Give each a precise location, condition, consequence, evidence and root fix or deciding check. Distinguish severity from confidence. Skip praise, formatter nits and quotas. “No supported findings in the inspected paths” is not a guarantee about the rest.

## Audit a claim or diagnosis

For “is it done?”, match **each named gate** to evidence at that scope: met, violated or unverified. A receipt for job submission proves submission, not processing. A failed run on an older build doesn't establish failure on the current one.

For “why?”, trace the first divergence from expected behavior. Compare competing causes against the same records, including evidence that should be present but isn't. Separate the cause from downstream symptoms. State what would overturn the diagnosis.

## Gate a design or change

Read `code-style` in full and the repository's own rules, examples and public contracts. For a design, check the proposed mechanism, what it replaces and where, relevant bounds, affected surfaces and a test that would distinguish it from today's behavior. Flag material omissions. For a diff, verify the exact head and read the whole diff, surrounding code and affected callers. Follow the next change through the system: did the old source of error actually disappear?

- **solve** — the mechanism fixes the cause and no material gap remains.
- **partial** — the mechanism works but leaves specific paths or obligations. Give a location and fix for each. Pass only once each is fixed or, for larger work, recorded in a named, verified follow-up.
- **patch** — the symptom disappears but the cause survives. Return to design.

Don't pass a gate on missing evidence. Explain the broken rule in plain terms. Reserve public or semantic contract decisions for the owner, with options and a recommendation. Return the findings intact to the author. At a new head, mark each finding fixed with evidence or still open, check what the fix could break and issue a fresh verdict. A passing verdict isn't authority to merge.

## Sweep only on explicit request

A broad concern is not permission for a whole-repository investigation. For an agreed sweep, read `code-style` and follow the [sweep briefs](references/sweep.md). Pin one revision. In a separate private sweep directory, partition tracked text by concern into disjoint manifests, reconcile their union plus justified exclusions against the tracked files and record cost as you go.

Have independent critics read every included file fully in bounded chunks. Search finds leads, not coverage. Return shallow reports for missing reads. Run the cross-cutting passes, verify live bugs at source and group repeats under the decision that should own them. Have a fresh critic challenge the synthesis and recheck disputes. Record exclusions, unread material, findings revised and cost. Use `writing` for the full report, including the decisions the person must make.
