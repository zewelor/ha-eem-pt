---
name: blueprint-dev-instance
description: >-
  Start or restart the shared Home Assistant development instance, inspect entries, states, logs and diagnostics
  with script/ha, or verify what a config migration persisted. For coordinator logic use haci-coordinator-debug.
  SYMPTOMS — about to run script/develop without checking status, read live state from .storage, or ask the
  developer to look up an entity that script/ha can read.
---

# Use the shared development instance

Run `script/ha status` first. The developer can start or stop the instance between commands. Reuse a running
instance and recheck once if its state changes unexpectedly. Report any remaining discrepancy.

- Announce starts and restarts. `./script/develop` takes over this checkout and stops debugpy processes matching
  port 5678. Check for other users of that port before starting. Never kill unrelated processes.
- Restart after edits to Python, `manifest.json`, `services.yaml`, translations or config flows. For entry data or
  options alone, `script/ha reload` reloads the entry without reimporting Python.
- Announce exclusive use before resets, token rotation or revocation and repeated restarts. Calls, config flows,
  reloads and log level changes affect the shared instance. A completed flow may leave a new entry behind.

## Inspect and verify

For command options and authentication, read the [script/ha reference](../blueprint-tooling/references/ha-cli.md).
Use `haci-coordinator-debug` to diagnose the failure and check the coordinator contract.

| Question                              | Evidence                                                                                    |
| ------------------------------------- | ------------------------------------------------------------------------------------------- |
| Did the entry load?                   | `script/ha entries`                                                                         |
| What state or unique ID does it have? | `script/ha states` or `script/ha entities`                                                  |
| What did the coordinator return?      | `script/ha diagnostics` with sensitive data redacted                                        |
| What failed first?                    | `script/ha logs --level error`, then `config/home-assistant.log` for startup and tracebacks |
| What did a migration persist?         | Relevant registry data in `config/.storage/` only after shutdown                            |

Never read or write `config/.storage/` while Home Assistant runs. Its delayed saves can hide changes and overwrite
edits. Never read credentials, including `auth`, `auth_provider.*` and `dev_access_token`, even when stopped.

Reproduce the original scenario and check the entry, state and new warnings. Check `script/ha status` again before
reporting the final run state.
