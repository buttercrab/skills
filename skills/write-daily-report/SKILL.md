---
name: write-daily-report
description: Write a concise, decision-useful daily report from existing project evidence, with today's goal, active constraints, material changes, missing or blocked work, parallel work, exact evaluation-gate coverage, and one next action with an owner and done condition. Use for daily reports, standup updates, end-of-day reports, or today's execution handoff. Report preparation is read-only and never authorizes new evals, training, jobs, settings changes, merges, or implementation. This skill owns the daily format, not technical verification, durable dashboard state, restartable handoffs, or external publication; write externally only with explicit authority.
metadata:
  dependencies: prioritize-important-information
---

# Write Daily Report

Turn current evidence into a short execution handoff for one day. Report outcomes and decisions, not a diary of agent activity.

## Establish today's frame

1. Identify the report date and reporting window.
2. Establish the governing intent for today's work as `prioritize-important-information` (its "Establish the governing intent" section) defines it.
3. Read the previous report only to preserve continuity and detect changes. Do not copy stale status forward.
4. Recheck volatile claims against current authoritative evidence before presenting them as current.
5. Separate critical-path work, parallel support, and parked work.

If the request supplies facts rather than live access, state that evidence boundary. Do not imply that uninspected systems were verified.

Preparing a report is read-only project work. Do not launch evals, training, jobs, settings changes, implementation, commits, merges, or other project mutations merely to fill an evidence gap. Run a named evaluation only when the user separately requested or authorized that exact evaluation contract; otherwise report `not verified` and the evidence needed.

## Select material information

Apply the importance test in `prioritize-important-information` (its "Apply the importance test" section), run the checklist in `prioritize-important-information` (its "Search for negative space" section), and order what survives by `prioritize-important-information` (its "Produce a decision-first hierarchy" section). The daily format below says where each material fact goes; the importance skill owns how it is ranked.

## Use the daily format

Write these sections in this order:

### Today

State one current commitment, its done condition, and the active constraints the governing intent named. Do not restate the whole roadmap.

### What materially changed

List the verified deltas since the previous report that are material facts, held to the five-item target and its exceptions in `prioritize-important-information` (its "Produce a decision-first hierarchy" section).

### Not done or blocked

Put here what the negative-space check found, with the exact blocker and who or what can unblock it.

Name the evaluation gate exactly. If the requested ASR sheet evaluation did not complete, write `ASR sheet evaluation: not done` or the exact partial coverage.

### In parallel

Include only useful work that does not compete with the current commitment.

### Next

Give exactly one action, its owner, its done condition, and a concrete ETA when one can be supported. If no action is possible, give the single external change required to unblock progress.

## Keep the report clean

- Use plain language and explain necessary acronyms or symbols.
- Do not duplicate the project dashboard, roadmap, experiment inventory, or full evidence ledger.
- Do not end with several choices or an open-ended offer.

## Respect publication authority

Draft in chat unless the user explicitly authorizes writing to a named page, document, or external system. When a live report is authorized, read the current destination first, preserve its recognizable structure, update only the authorized surface, and verify the resulting content. Invocation of this skill alone never authorizes an external write or any evidence-generating project work.

Use `maintain-project-dashboard` when the request is to create or refresh the durable operating base rather than today's report. Use `write-task-handoff` when a fresh executor needs a restartable cross-session artifact.
