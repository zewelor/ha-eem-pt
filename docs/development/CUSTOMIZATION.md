# Customization & Extensibility

Keep project-specific changes separate from shared scripts so you can review upstream changes more easily.

## Manual blueprint updates

This project reviews [blueprint changes](https://github.com/jpawlowski/ha-integration-blueprint) manually.
There is no weekly sync workflow. Use [`.templatesyncignore`](../../.templatesyncignore) as a guide to project-owned
files when comparing changes. Preserve local scripts, hooks and approval rules. Check compatibility with the
minimum Home Assistant version in `hacs.json`.

For agent skills, follow the [project setup](../../AGENTS.md#home-assistant-agent-skills). Shared skills follow
the `v1` tag independently of blueprint updates. Review changes to local skills and instructions separately and run
`script/check` before merging.

---

## Hook Scripts

Every development script supports **pre** and **post** hook scripts. Hooks are plain shell scripts that are sourced into the calling script's environment, so they can read and set variables, call functions already defined in the script, and produce output using the same formatting helpers.

### Where hooks live

```text
script/hooks/          # Hooks for scripts in script/
├── lint.pre.sh        # Runs before script/lint
├── lint.post.sh       # Runs after script/lint
├── test.pre.sh        # Runs before script/test
├── test.post.sh       # Runs after script/test
├── setup/
│   ├── bootstrap.pre.sh
│   ├── bootstrap.post.sh
│   └── ...
└── ...

.devcontainer/hooks/   # Hooks for .devcontainer/ scripts
├── setup-shell.pre.sh
├── setup-shell.post.sh
├── setup-git.pre.sh
├── setup-git.post.sh
└── post-attach.post.sh
```

Both directories are listed in `.templatesyncignore`. Preserve their contents when applying blueprint updates.

### Writing a hook

The naming convention, the complete table of every available pre/post hook, worked examples, and the rules that apply
to sourced scripts are maintained as an agent skill reference so that humans and AI agents work from the same source:

📖 [`.agents/skills/blueprint-tooling/references/hooks.md`](../../.agents/skills/blueprint-tooling/references/hooks.md)

Use hooks for project-specific changes. This keeps the shared scripts easy to compare with the blueprint
and lets you test local overrides after each manual update.

---

## Environment Variables

The devcontainer setup can be customized through environment variable files without modifying `devcontainer.json`.

### Two-layer system

| File                       | Committed          | Purpose                                              |
| -------------------------- | ------------------ | ---------------------------------------------------- |
| `.devcontainer/.env`       | ✅ Yes             | Project-level defaults, shared with all contributors |
| `.devcontainer/.env.local` | ❌ No (gitignored) | Personal overrides, never affects others             |

Values in `.env.local` always win over `.env`. Both files use standard shell variable syntax:

```bash
HA_VERSION=2026.8
HA_INSTALL_HACS=1
APT_UPDATE=0
```

After changing either file, run **Dev Containers: Rebuild Container** to apply.

### Available variables

| Variable          | Default                  | Description                                                                                                     |
| ----------------- | ------------------------ | --------------------------------------------------------------------------------------------------------------- |
| `HA_VERSION`      | version from `hacs.json` | Home Assistant version to install. Accepts `latest`, `beta`, `YEAR.MONTH`, or an exact version like `2026.8.2`. |
| `HA_INSTALL_HACS` | `1`                      | Set to `0` to skip HACS installation (speeds up first-time setup).                                              |
| `APT_UPDATE`      | `0`                      | Set to `1` to run `apt-get update && apt-get upgrade` during setup.                                             |

### Scope limitations

These files are sourced by lifecycle hook scripts (`onCreateCommand`, `postCreateCommand`, etc.) and written into the shell RC files so interactive terminals also see the values. They are **not** available to:

- **DevContainer features** — features are installed during image build, before the container starts
- **`containerEnv`** — set independently by the Docker runtime

For feature versions (Python, Node.js) or Python runtime flags (`PYTHONASYNCIODEBUG` etc.), edit `devcontainer.json` directly.

Scripts under `script/` are also outside this scope — they read the **process** environment and never source these
files. Variables that steer them belong in a hook script (see [Hook Scripts](#hook-scripts)):

| Variable            | Default                 | Description                                                                                |
| ------------------- | ----------------------- | ------------------------------------------------------------------------------------------ |
| `HA_DEV_TOKEN`      | `1`                     | Set to `0` so `script/develop` does not mint the access token `script/ha` uses.            |
| `HA_DEV_TOKEN_DAYS` | `30`                    | Lifetime of that token in days. It is rotated automatically once fewer than 7 days remain. |
| `HA_URL`            | `http://127.0.0.1:8123` | Which instance `script/ha` talks to.                                                       |
| `HA_TOKEN`          | the seeded token file   | Authenticate `script/ha` as someone else, e.g. against a real installation.                |

```bash
# script/hooks/develop.pre.sh
export HA_DEV_TOKEN=0
```

The token lives in `config/.storage/dev_access_token` (mode `0600`), next to the Home Assistant auth store.
Git ignores the file, and `script/setup/reset` removes it along with that store.
`script/setup/seed-auth --revoke` removes it and its refresh token; `--force` rotates it. Both require Home Assistant
to be stopped.

### Personal overrides

Copy the example file and uncomment what you need:

```bash
cp .devcontainer/.env.local.example .devcontainer/.env.local
```

Git ignores `.devcontainer/.env.local`. Keep your personal overrides when updating the shared defaults.

---

## VS Code Settings Overrides

The blueprint ships with `.vscode/settings.default.jsonc` as the shared baseline for workspace settings.

If you want personal or project-local overrides without changing the devcontainer definition, copy it once to
`.vscode/settings.json` and edit only what you want to override:

```bash
cp .vscode/settings.default.jsonc .vscode/settings.json
```

How this works in practice:

- `settings.default.jsonc` documents the recommended defaults.
- `settings.json` is your override layer (for example different formatter behavior, Python path, or terminal profile).
- This lets you customize editor behavior without having to modify `.devcontainer/devcontainer.json` for most cases.

### Git behavior

`settings.json` is already ignored by Git via `.gitignore` (`.vscode/*` with explicit allowlist for selected files), so it is not committed by default.

If you intentionally want to share a tracked workspace settings file with collaborators, use `settings.default.jsonc` for that purpose.

---

## Python Dependencies

### Integration runtime dependencies (`requirements.txt`)

`manifest.json → requirements` is the authoritative list — Home Assistant reads it at runtime and installs those packages automatically. `requirements.txt` exists solely as a development mirror of the same packages, so tools like type-checkers, pytest, and your IDE can resolve imports without running Home Assistant.

Both files must be kept in sync by hand. This is by HA design and is unavoidable. The step-by-step procedure for adding
a dependency — including how to decide whether a third-party library is worth taking on — lives in the
[`blueprint-tooling`](../../.agents/skills/blueprint-tooling/SKILL.md) skill.

Keep the integration's own `requirements.txt` when applying blueprint updates.

```text
# requirements.txt
my-device-library>=1.2.0
aiohttp>=3.9.0
```

> [!NOTE]
> Review upstream changes to `requirements_dev.txt` and `requirements_test.txt` manually.
> Add only integration runtime packages to `requirements.txt`.

### Personal extra packages (`requirements.local.txt`)

For personal or machine-specific packages that should not be committed, create a `requirements.local.txt` in the project root. It is gitignored and never committed. Common uses: debugging tools (`ipdb`, `icecream`), profilers, private packages, or additional dev/test packages beyond what `requirements_dev.txt` and `requirements_test.txt` provide.

```text
# requirements.local.txt — gitignored, never committed
ipdb
pytest-sugar
my-private-package @ git+https://github.com/me/my-package.git
```

`script/setup/bootstrap` automatically installs it after `requirements.txt` if the file exists.

| File                     | Purpose                                        |
| ------------------------ | ---------------------------------------------- |
| `requirements.txt`       | Your integration's runtime dependencies        |
| `requirements_dev.txt`   | Development tool dependencies (shared)         |
| `requirements_test.txt`  | Test dependencies (shared)                     |
| `requirements.local.txt` | Your personal extra packages (never committed) |
