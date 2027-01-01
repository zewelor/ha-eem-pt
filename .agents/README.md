# Agent configuration

This directory is the vendor-neutral home for shared agent instructions, skills, lifecycle-hook implementations, and
scratch work. Vendor discovery files under `.github/`, `.claude/`, and `.codex/` either link here or call the shared
implementation.

```text
.agents/
├── hooks/          shared lifecycle-hook implementations
├── instructions/   path-scoped style rules, one file per file type
├── skills/         task-triggered procedures (Agent Skills standard)
└── scratch/        working notes and generated reports — gitignored
```

## Which client reads what

Discovery paths are per-vendor; no standard defines them. Real directories live where the most clients look, and
symlinks fill the rest:

| Client         | Always-loaded context                   | Path-scoped rules                     | Skills            |
| -------------- | --------------------------------------- | ------------------------------------- | ----------------- |
| Codex CLI      | `AGENTS.md` (native)                    | — none; open the file yourself        | `.agents/skills/` |
| GitHub Copilot | `AGENTS.md` (native)                    | `.github/instructions/` via `applyTo` | `.agents/skills/` |
| VS Code        | `AGENTS.md` (native)                    | `.github/instructions/` via `applyTo` | `.agents/skills/` |
| Claude Code    | `CLAUDE.md`, which imports `@AGENTS.md` | `.claude/rules/` via `paths`          | `.claude/skills/` |

```text
.agents/instructions/         real directory — edit here
.agents/skills/               real directory — edit here
.agents/hooks/                real directory — called by vendor hook configs
.github/instructions        → ../.agents/instructions
.claude/rules/instructions  → ../../.agents/instructions
.claude/skills              → ../.agents/skills
```

Editing through a symlink edits the same file. Do it in `.agents/` anyway, so your diff shows the path other
maintainers see. Never turn a symlink back into a real directory — that is how vendor copies drift apart.

Lifecycle hooks are configured in `.claude/settings.json` for Claude Code, VS Code, and local Copilot, and in
`.codex/hooks.json` for Codex. Both call the same scripts under `.agents/hooks/`; edit the shared script rather than
forking behavior into a client directory.

Each instructions file carries the same glob list twice: `applyTo` for Copilot and VS Code, `paths` for Claude Code.
`script/skills-check` fails the build if the two disagree, or if `paths` is missing — a rule without it loads into
every Claude Code session instead of the files it was scoped to.

For shared Home Assistant skills see [the plugin settings and routing in AGENTS.md](../AGENTS.md).
The directories here contain only local procedures and project rules.

## The four layers

| Layer                             | Loaded                      | Contains                                             |
| --------------------------------- | --------------------------- | ---------------------------------------------------- |
| `AGENTS.md`                       | always                      | project identity, workflow rules, validation loop    |
| `.agents/instructions/*.md`       | per touched file            | passive style rules for a file type                  |
| `.agents/skills/*/SKILL.md`       | when the task matches       | active procedures — how to carry out a specific task |
| `docs/development/`, `docs/user/` | when a human or agent reads | explanations, decisions, human-facing guides         |

Rule of thumb: _style rules_ belong in `instructions/`, _procedures_ belong in a skill, _explanations_ belong in
`docs/`. If you find yourself repeating a procedure in `AGENTS.md`, it is a skill.

Codex is the exception on layer two — its nested `AGENTS.md` support keys off the working directory rather than the
file being edited, so nothing loads automatically. Read the matching project rules before editing.

## Placeholders

Files here use generic placeholders instead of this project's concrete identifiers, to keep instructions reusable:

| Placeholder     | Means                                                            | Example in this repo |
| --------------- | ---------------------------------------------------------------- | -------------------- |
| `<domain>`      | the integration domain, i.e. the `DOMAIN` constant in `const.py` | `eem_online`         |
| `{ClassPrefix}` | the class name prefix used by every integration class            | `EemOnline`          |

Substitute them mentally against `const.py` and `manifest.json`; never write them literally into code.

## Customizing in your own repository

Review blueprint changes manually. For project-specific procedures, create a companion skill under
`.agents/skills/<your-prefix>-<topic>/SKILL.md` and list it in [the catalogue](skills/README.md) and
[AGENTS.md](../AGENTS.md). Update both when renaming or retiring it.

## Validation

```bash
script/skills-check   # skills and instruction files — part of script/lint-check, so CI enforces it
```

Writing and maintaining skills is documented in [`skills/README.md`](skills/README.md).
