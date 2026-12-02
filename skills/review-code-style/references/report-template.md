# Full report template

The full report is what the reader actually reads. Write it after the synthesis critic's changes are folded in.

## Rules

- **The reader's language.** Write in the language the reader uses (for a Korean reader, Korean). Keep code identifiers, file:line, commit hashes and finding ids exactly as they are.
- **Self-contained.** It reads on its own: no "see the thread", no undefined lane letters or finding ids. Links to the source reports are for checking, not for understanding.
- **Decision-first.** The summary says what is wrong, what starts now and what needs the reader. Decisions that block work come first.
- **Prose, not bullet fragments.** Paragraphs carry the argument; numbered lists only for decisions and genuine sequences. No padding.
- **Evidence, not volume.** The strongest few file:line per claim, not every one.

## Sections

Translate the headings into the reader's language. For a Korean reader: 요약 / 근본 문제 순위 / 영역별 목표 형태 / 중복된 사실 목록과 각 사실의 주인 / critic이 바꾼 것 / lane 순서 / 결정하실 것 / 단위별 원본 리포트 링크.

1. **Summary.** The verdict in a few paragraphs. Whether the problems are scattered mistakes or a dozen-odd wrong models repeated everywhere, with the main ones named in plain words. Where the right owners already exist in the tree, and the few genuinely new mechanisms needed. Rule violations that are deleted without a decision. How much was read and how: units, files, lines, commit, exclusions, send-backs, the cross-cutting passes, and the synthesis critic. The numbers: findings, facts written in two or more places, and how many of those copies already disagree; live bugs found. What starts without a decision and what needs one. The cost.
2. **Root problems, ranked.** One subsection per root problem, in rank order. For each: the wrong model in one sentence, the representative evidence (the strongest file:line, and any bug it caused), the right model, what it deletes, the size (S/M/L) and the lane. Say how the ranking was made.
3. **Target shape per area.** Components grouped by layer, plus the surrounding files (docs, examples, scripts, CI, tests). Half a page per area at most: the types and the one mechanism per concern that the area should have.
4. **Duplicated facts and their owners.** The totals, then each family of facts with its count, how many already disagree, and its owner. Name the disagreements users can see today. Say what pattern most rows share; usually it is a missing binding to an owner that already exists, not a missing owner.
5. **What the critic changed.** The synthesis critic's verdict, what changed because of it (roots remodelled, bugs added or withdrawn, blockers re-checked, lanes re-cut, decisions added, claims corrected), and what was rejected, with the reason.
6. **Lane order.** The lanes in order with their dependencies. Rule-violation deletions first. What can start now, and what waits on which decision or in-flight change. Every live bug, each assigned to a lane or marked as a standalone fix. The recommended first lanes and why.
7. **Decisions for the reader.** Numbered, the ones that block a lane first. Each states the question, the options, the recommendation, and what it unblocks. Leave out anything the repository's rules already settle.
8. **Appendix: unit reports.** A link to every unit report, cross-cutting report, the synthesis and the synthesis critic, grouped by area.
