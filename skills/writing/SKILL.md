---
name: writing
description: "Use for a written deliverable or revision: reports, dashboards, plans, handoffs, articles, docs and drafts. Put substantial human-facing writing in Doop. Short conversational replies stay in chat; agent handoffs stay text."
---

# Writing

If the reader stops after the opening, what will they believe and do? Make that safe. Give the whole picture at low resolution first: the result, what it means to this reader and what, if anything, they need to do. Later detail should sharpen that picture, never reverse it.

## Write through the reader's next question

Use the reader's language. Lead with the consequential change, even when it's something that **didn't** happen. Put a missed requirement, a material unknown or a correction beside the claim it qualifies. Report against the person's actual gate. A successful substep can be true and still leave exactly the wrong impression.

> “The export ran successfully” leaves the team free to delete the originals.
>
> “Keep the originals. The export finished, but we haven't restored it yet. Mina will compare the restored records with the source before we retire it.”

Follow the question raised by each sentence. Why? What changes? Compared with what? Who can resolve it? Answer there, not in an appendix. If the answer isn't known, say what that prevents. Cut the diary of effort and details that can't change understanding or action. Keep cause and consequence together in prose. Use bullets for peers and numbers for an actual sequence.

Preserve attribution, dates, units, denominators and uncertainty. Distinguish observation from inference. Don't turn a pilot into a general result, correlation into cause or a proposal into a commitment. Never invent a quote, example presented as fact or sense of urgency.

## Match the reader

**Owner update or dashboard.** What did they ask for, where does it stand and what needs their judgment? Give a recommendation rather than handing back routine decisions. End with the next action, its owner and the condition for completion. Keep stable goals and decisions separate from moving status. Check goals against the latest instruction, running state against live evidence and measurements against raw results. Date changing facts and replace superseded claims. Reporting is read-only toward the systems described: no new jobs or changes to make the story come true.

**Article or edit.** Start from the reader's question. Make the central claim early, explain unfamiliar terms at first use and meet the strongest objection where it arises. Preserve the author's stance, voice and register. Edit the requested layer; flag larger concerns separately. For generic prose, replace the missing example or connection rather than chasing a detector score. For craft decisions see the [writing library](library/index.md) and [reading paths](library/PATHS.md), or run `python3 scripts/catalog.py find "<terms>" --status curated` here.

**Handoff.** Give the next executor the outcome and done condition, exact paths, revision, observed state and time, running work and ownership of uncommitted changes, settled decisions and why, authority and limits, passed, failed and unrun checks, and the first safe next action. Omit credentials. A saved note is not delivery or transfer of ownership. Say which actually happened.

## Deliver the document

Choose the destination by who reads it and whether they will return to it. A document a person will decide from, keep or pass on goes on a **Doop canvas**, not a separate artifact or HTML page. That includes a long answer and a handoff to a person. A destination or format the person named comes first, and text that belongs to a project, such as a README or runbook, is edited in that project. Read an existing destination first, preserve unrelated work and reopen to verify the edit. A quick answer stays in chat; a handoff only agents will read stays in text.

Read Doop's guide first. Confirm the intended audience and destination before writing private material. Use a private canvas for the owner, not an implicitly shared workspace. Never widen access or publish without permission. If the reader needs access you can't grant, tell the owner which sharing step remains; a URL alone doesn't prove access.

Stream readable document frames section by section with `append_frame_html`, summary first. Use a clear column and distinct headings, body and captions. Put a diagram, SVG, table or chart where it makes a relationship easier to see, beside the sentence interpreting it. Fit to content and check each frame with `get_frame_screenshot` and `inspect_frame`; fix clipping, overlap and cramped text. Return the short verdict and canvas URL. If Doop is unavailable or no authorized destination is usable, say why and provide Markdown with Mermaid where useful, within the permitted audience.

## Cold-read the result

For substantial writing, give an authorized fresh reader just the intended audience and the document, figures included or described. Ask what they would do, which questions remain and where they first got lost. Repair the first misleading inference where it arose. Repeat until no gap would change the reader's action. If a fresh read isn't possible or safe, read from the top without relying on conversation context. For a short message that self-check is enough.
