---
name: writing
description: "Use when writing or revising anything a person or agent will read: reports, daily updates, status or dashboard pages, handoffs, articles, docs prose, or edits to someone's draft. Puts the big picture first, answers the reader's questions before they ask, keeps reasoning connected, and checks the result with a cold reader."
---

# Writing

Writing works when the reader finishes with the right picture and no questions that matter, having spent as little attention as the picture requires. Three properties get there, and they reinforce each other.

**Big picture first.** Open with the whole map: what happened or what is true, what it means for the reader, and what they need to decide or do. Then go down one level at a time. A reader who stops after the first paragraph should already hold a correct, if coarse, picture, and each later section should sharpen it rather than overturn it. Bad news goes before reassuring detail about the same outcome, because a reader who stops early must not leave with the wrong conclusion.

**No questions left.** At every point where the reader would ask "why?", "so what changes?", or "what next?", the answer is already there, in the next sentence or the same one. Answer the questions that change a decision or an action, and cut the rest: explaining every step you took, what you read, or how hard it was answers questions nobody asked. Importance is about consequence, not effort or recency. A fact belongs when leaving it out could cause a wrong decision; an uncertain fact with high impact still belongs, labelled with its uncertainty.

**Flow.** Paragraphs connect through "because" and "so": a cause leads to its consequence, a finding to what it changes. Keep connected reasoning in prose, since cutting it into bullets drops exactly those links and leaves the reader to rebuild them. Use bullets for genuinely parallel items and numbered lists for real sequences or decisions.

## What a reader must not miss

The most important information is often what did not happen. Before writing, look for requested outcomes that did not land, required checks or evidence that are missing, failures hidden behind successful substeps, evidence that contradicts an earlier report, and decisions made on the reader's behalf. Say these plainly ("not done", "not verified", "unknown") and put them where the reader will see them, not under a success. When a person set an exact acceptance gate, report against that gate in their terms; an easier proxy is supporting evidence, and the gate stays not done until it is met. When a newer fact or instruction replaces an older one, name the old one as superseded rather than letting both stand. Never manufacture certainty or urgency to make the text sound decisive.

Keep claims at the strength of their evidence. Tightening a sentence must not turn "may" into "does", a pilot into a population result, or a correlation into a cause, and it must preserve numbers, units, dates, and attribution. Do not invent anecdotes, quotes, or specifics to make prose vivid. Separate what was observed from what was inferred and what was assumed when the difference changes what the reader does.

## Pictures

Use a picture when it explains structure, flow, ownership, a before and after, or a comparison better than prose does: a mermaid diagram, an SVG, a chart, or a table. A picture carries part of the top-down map, so place it where that part of the map is introduced and tell the reader, in the surrounding prose, what to take from it. A figure the text never interprets is decoration; leave it out.

When the Paper design app is available (for example as a connected integration with its own tools, whose host rules you should read first), build substantial reports or their key figures there and link the Paper file from the written report, so the reader gets a designed page and the text stays the authoritative summary. When Paper is not available, draw the figures as mermaid or SVG in the document itself.

## The cold-read test

Checklists do not catch the gaps a writer cannot see in their own text, so verify with a reader who lacks your context. When the text is done, give it, and only it, to a fresh reader (a subagent or new session with no access to your conversation), tell it who the intended reader is, and ask it to list every question it still has after reading, plus the first place it got lost. Revise until the questions that remain would not change the reader's decision or action, and fold any answer that requires new information into the text rather than an appendix. When no fresh reader is available, reread the text as the intended reader would, from the top, stopping at each sentence to ask why, so what, and what next. For short messages, the self-read is enough.

## Reading for the owner

Reports, daily updates, and status pages for the person who owns the work answer one question first: where do things stand against what they asked for, and what do they need to do? Write in the reader's language. Report outcomes, not a diary of activity; activity is not success. Give one next action with its owner and the condition that makes it done, or the one external change that would unblock progress. When the report is a living page such as a dashboard, keep stable facts (goal, acceptance criteria, decisions) separate from living state (status, blockers, next action, each with its source and the time it was checked), and replace stale state instead of letting old and new sit side by side. Preparing a report is read-only: it does not authorize running new jobs or publishing anywhere the person did not name.

## Reading for the next agent

A handoff lets a fresh executor with none of your context continue safely. It needs the current state (repository, branch or revision, what is running, what is uncommitted and whose it is), observed now rather than remembered; the requested outcome and its done condition; the decisions made and why, so they are not reopened; the authority actually granted and any limits on it; verification already done, distinguishing passed, failed, and only suggested; and the first concrete action to take, with any check to run before it. Use exact paths and identifiers instead of "as discussed". Facts that may have changed, such as remote state or another worker's ownership, carry the time they were observed. Leave out credentials and history the next executor does not need.

## Reading for an outside reader

An article, essay, or public explanation starts from what the reader already knows and the question that brings them, and states its point early enough that every section can be read as serving it. Explain terms on first use, give concrete examples where an abstraction would lose the reader, and address a serious counterargument when the claim warrants it. When editing someone else's draft, preserve their stance, voice, and register, and change only the layer they asked about; name any larger concern separately instead of rewriting the argument. When a draft is called generic or "AI-like", find what actually weakens it (no specific reader, interchangeable examples, missing reasoning, inflated certainty) and fix that; no word, punctuation mark, or detector score establishes quality or authorship. The annotated [writing library](library/index.md) holds article and revision examples, craft guidance, and editorial practice; search it with `python3 scripts/catalog.py find "<terms>" --status curated` from this skill's folder when a specific craft decision needs a model.
