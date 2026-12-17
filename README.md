# Personal agent skills

Choose by the outcome you want. Each skill works on its own except for the dependencies shown below, which the installer adds. Invoke one directly as `$name`, or let the host choose from the descriptions. Coordination requires an explicit request.

| Skill | Purpose | Invocation | Depends on |
| --- | --- | --- | --- |
| `thinking` | Decide a difficult tradeoff from first principles. Test the cause and trace second-order effects before committing. | Normal discovery | — |
| `code-style` | Implement or refactor around one owner per rule. Prove behavior across callers, data formats and consumers. | Normal discovery | — |
| `review` | Independently gate a design or diff, audit a claim against primary evidence, or sweep a repository on request. | Normal discovery | `code-style`, `writing` |
| `writing` | Give readers the big picture and answer the next question in place. Deliver substantial human-facing documents in Doop, short replies in chat and agent handoffs as text. | Normal discovery | — |
| `research-with-evidence` | Reconcile supplied sources or compare options on like terms, with citations and limits. | Normal discovery | — |
| `system-architecture` | Design or explain boundaries, failure and migration by tracing an operation or a contributor's path to the shipped package. | Normal discovery | — |
| `design-with-intent` | Turn the user's task and visual direction into a reference comparison, concept or verified interface. | Normal discovery | — |
| `coordinate-work` | Stay available while workers execute, with one writer per shared surface and verified progress. | Explicit opt-in only | — |

For example, use [`$thinking`](skills/thinking/SKILL.md) for “Should we reward faster replies if customers keep coming back with the same problem?” Use `research-with-evidence` to compare studies of response incentives, `review` to check a claim that a pilot worked, or `writing` to explain the decision. No skill requires loading `thinking` first. A typo fix needs none of that analysis.

## Resource libraries

Three skills carry an annotated library of cards that say what a resource is good for, what to inspect, what to borrow and where it does not fit. Each library is canonical Markdown cards with a generated index, searchable with a stdlib-only helper from the repository root:

```bash
python3 skills/design-with-intent/scripts/catalog.py find "onboarding" --status curated
python3 skills/system-architecture/scripts/catalog.py find "retry" --status curated
python3 skills/system-architecture/scripts/catalog.py list --kind repository --language python --status curated
python3 skills/writing/scripts/catalog.py find "revision" --status curated
```

- [Design library](skills/design-with-intent/library/index.md): design skills, product, screen and flow examples, systems, patterns, foundations and tools.
- [Architecture library](skills/system-architecture/library/index.md): system cases, patterns, foundations, diagram notations and tools, plus repository cases, guides, standards and studies on layout, docs, validation and distribution.
- [Writing library](skills/writing/library/index.md): article and revision examples, craft guidance and editorial practice.

Research and evaluation records for each library live under `docs/research/` and `docs/evaluations/`. They are frozen history and keep the skill names that were current when they were written.

## Coordinator mode

Invoke `$coordinate-work`, ask to turn coordinator mode on, or explicitly request a separate lead session. The mode stays active in that chat until you turn it off; creating, reviewing or discussing the skill does not activate it.

The conversation handles intent, authority, briefs, steering, verification and plain reports; workers execute. Short work runs **direct** (the coordinator dispatches workers). Wide or long work runs **with a lead**: a separate long-lived session that dispatches parallel lanes, integrates their results and reports back. Which hosts support each shape is recorded in [host mappings](skills/coordinate-work/references/hosts.md).

## Maintain the libraries

To add or refresh a resource, follow the [library maintenance path](docs/library-maintenance.md): canonical cards, source evidence, regenerated indexes, focused checks and installed-package behavior.

## Install

```bash
./install.sh --list
./install.sh
./install.sh --only thinking
./install.sh --only review,coordinate-work
./install.sh --exclude coordinate-work
```

In Capy, add `https://github.com/buttercrab/skills` under Settings → MCP & plugins → From GitHub repository, and click **Sync** on the plugin page after each update. `plugin.json` and `mcp.json` make the repository an [Agent Plugins](https://agent-plugins.org/specification) 1.1.0 plugin with no MCP servers.

Python 3 is the only installer prerequisite. Full installation links every skill under `skills/` into `~/.agents/skills`, `~/.codex/skills` and `~/.claude/skills`. A skill declares the skills it needs as `metadata.dependencies` in its `SKILL.md` frontmatter. `--only` also installs the dependencies of the named skills and reports what it added, and `--exclude` refuses to remove a dependency of a skill that stays included.

Claude Code discovers personal skills in `~/.claude/skills` and supports symlinked skill folders ([official documentation](https://code.claude.com/docs/en/skills#choose-where-skills-load)). The installer links each complete skill directory, including its reference library. Override target paths with `AGENT_SKILLS_DIR`, `CODEX_SKILLS_DIR` or `CLAUDE_SKILLS_DIR` when needed.

Selected non-link targets are rejected. Replaced links remain in same-filesystem backup directories. All three install targets share one lock, durable journal, rollback, and crash recovery. Inspect the printed backup paths before any manual removal.

## Preserved software

The installable catalog is only `skills/*/SKILL.md`. The repository also keeps this software, which is not installed as a skill:

- `tools/validation/`: isolated local runner, state snapshots, and baseline checks.

Credentials and operational state remain in the ignored `.env/` and `.planning/` locations.

## Validate

Exit codes follow the [exit-code table](docs/exit-codes.md). Use an isolated dependency environment rather than modifying the system Python:

```bash
uv run --with pyyaml --with jsonschema python -B -m unittest discover -s tests
```

Use the installed skill-creator's `quick_validate.py` on each active skill. Packaging checks validate metadata, discovery policy, and resource links. Behavioral trials inspect actual agent decisions and task outcomes; text matching is not behavioral proof.

The isolation runner needs macOS `sandbox-exec`. See `tools/validation/README.md`.
