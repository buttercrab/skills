# Personal agent skills

Seven skills, each a short principles document that owns one kind of request. A skill works on its own except for the dependencies it declares, which the installer adds.

| Skill | Purpose | Invocation | Depends on |
| --- | --- | --- | --- |
| `code-style` | Write, change and refactor code so each fact lives in one place, one mechanism covers every case and types carry the design; carry contract changes through every boundary. | Normal discovery | — |
| `review` | Judge finished work against evidence: gate a design or diff against code-style, audit claims and completion, or sweep a whole repository when asked. | Normal discovery | `code-style`, `writing` |
| `writing` | Write reports, updates, handoffs and articles top-down, with the reader's questions answered in place, checked by a cold reader. | Normal discovery | — |
| `research-with-evidence` | Synthesize supplied sources or find and compare options with claim-level evidence and stated limits. | Normal discovery | — |
| `system-architecture` | Decide and explain system boundaries, state, failure and migration, and how a repository is structured, with diagrams. | Normal discovery | — |
| `design-with-intent` | Draw out the person's direction, compare design references and carry the chosen ideas into verified work. | Normal discovery | — |
| `coordinate-work` | Keep the conversation with the user while workers, or a lead session running parallel lanes, execute. | Explicit opt-in only | — |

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

Invoke `$coordinate-work` or ask to turn coordinator mode on. The mode stays active in that chat until you turn it off; creating, reviewing or discussing the skill does not activate it.

The conversation handles intent, authority, briefs, steering, verification and plain reports; workers execute. Short work runs **direct** (the coordinator dispatches workers). Wide or long work runs **with a lead**: a separate long-lived session that dispatches parallel lanes, integrates their results and reports back. Which hosts support each shape is recorded in [host mappings](skills/coordinate-work/references/hosts.md).

## Maintain the libraries

To add or refresh a resource, follow the [library maintenance path](docs/library-maintenance.md): canonical cards, source evidence, regenerated indexes, focused checks and installed-package behavior.

## Install

```bash
./install.sh --list
./install.sh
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
