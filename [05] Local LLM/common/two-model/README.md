# Start here: the two-model setup files

This folder contains OpenCode settings, a small plugin and helper scripts.
It does not contain a model, and opening this folder does not start Swift.

**For daily use, open the [beginner walkthrough](../08-two-model-coding.md#1-daily-use-if-setup-is-already-installed).**

**For first-time installation or upgrading an older setup, follow
[Install or update](../08-two-model-coding.md#3-install-or-update-the-setup-once).**

## What was built

| Part | What it does |
|---|---|
| OpenCode settings | Give the online main model permission to implement complex work and delegate small tasks to local Swift. |
| Swift guard plugin | Fix the missing report at the step limit, reject oversized tasks, and limit a task to two admitted attempts. |
| Installer | Copy the settings and plugin into OpenCode's configuration folder. Back up existing settings before an explicit upgrade. |
| Reporting check | Use temporary files to check that Swift reports the values it read when it reaches its step limit. |

The application importer's progress logging is a separate change in that
application's `scripts/` folder. It is not part of this plugin.

## Which file is which?

| File or folder | Do you need to edit it? |
|---|---|
| `opencode-v2.example.json` | Usually no. It is the repository example, not your live configuration. |
| `install-config.py` | No. Run it as shown in the walkthrough. The default is a preview only. |
| `swift-guard/` | No. The installer copies this plugin to OpenCode's configuration folder. |
| `check-reporting.py` | No. Run it only for a reporting diagnostic, while Swift is idle. |

After installation, the live settings are in
`~/.config/opencode/opencode.json` and the installed plugin is in
`~/.config/opencode/local/swift-guard/`. `~` means your home folder.
Changing the example JSON here alone does not change those installed files.

You describe the application change to OpenCode normally. The main agent
creates the worker's internal `Task-ID` and `Files` headers when it delegates.
You do not need to create those headers for every request yourself.

For settings, budgets, backups and diagnostics, use the
[technical reference](../09-two-model-reference.md). Runtime code is in
[swift-guard/index.js](swift-guard/index.js); its tests stay in this repository.
