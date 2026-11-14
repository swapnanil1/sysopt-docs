# Use OpenCode with an online model and local Swift

This is the beginner walkthrough for Linux, with OpenCode and Swift on the same PC. The setup was tested with OpenCode 2.2.6. It uses the V2 configuration format.

**Already installed this setup? Start at [Daily use](#1-daily-use-if-setup-is-already-installed).** You do not need to reinstall it each time.

**Setting it up for the first time? Start at [Install or update](#3-install-or-update-the-setup-once).** You will need a working Swift server first; use the [Linux server guide](../%5B02%5D%20Linux.md) if you do not have one.

[Local LLM index](../README.md) | [Settings and troubleshooting](09-two-model-reference.md) | [Files in this folder](two-model/README.md)

## What this setup does

You talk to OpenCode. Its online main model handles the request and can write code itself. When a small part is suitable, it asks your local Swift model to do that part. It then checks the result.

```mermaid
flowchart TD
    You[You describe a change] --> OpenCode[OpenCode: main conversation]
    OpenCode --> Main[Online main model plans and reviews]
    Main --> Direct[Main model implements complex work]
    Main --> Small[Local Swift handles one small task]
    Small --> Review[Main model checks the files and results]
    Direct --> Review
    Review --> Done[Result shown to you]
```

The main model receives project context over the internet. Swift receives its assigned task through the local server. OpenCode runs the file and terminal tools on your PC.

| Name you will see | What it means |
|---|---|
| **OpenCode** | The application connecting the models, your files and terminal commands. |
| **orchestrator** | The name of the main chat role. It uses the online model you select. |
| **swift-worker** | A helper role that always uses local Swift. |
| **llama-server** | The program that loads Swift into GPU memory and answers model requests. |
| **Swift guard** | A small OpenCode plugin included here. It fixes the missing final report and limits oversized or repeated local tasks. |

An agent is a named role with instructions and tools. It is not another model you need to download.

## 1. Daily use, if setup is already installed

You need two terminals. You can open both inside your editor.

### Terminal A: keep Swift running

If Swift is already running, leave it alone. Otherwise run:

```bash
cd "$HOME/llm"
./start-llm.sh
```

Wait for a message saying the model is loaded and listening. **Leave this terminal open.** The model stays loaded while you work.

### Terminal B: open your application in OpenCode

First check the model connection as explained in [Start Swift](#2-start-swift-and-check-the-connection). Then enter your application's folder and open OpenCode:

```bash
cd "$HOME/projects/my-app"
~/.opencode/bin/opencode
```

`$HOME/projects/my-app` is an example. Replace it with the folder containing the application you want to edit. This must be your application folder, not the `sysopt-docs` folder.

In OpenCode, check the role is **orchestrator**. The main model should be an **online model**, such as the free model selected during setup. `/models` shows the available choices.

The local worker is selected separately by the configuration. **Do not select Swift as the main model if you want the online-main/local-worker arrangement.**

Describe your request normally. For example:

> The lesson page displays markdown table characters instead of a table. Read the relevant files, explain the cause briefly, and fix it. Use Swift only for a small, clearly defined part; handle the complex parts yourself. Check the result and tell me what changed. Do not commit anything.

You do not need to write `Task-ID` or `Files` headers yourself. The main agent has instructions to add those when it delegates. You also do not need to paste the whole setup policy into every request.

Seeing the main model implement a change itself is normal. Forcing every change through Swift can cost more time and review work. For a command you already know, such as running an importer, you can run it in your terminal or ask the main model to run it directly; an extra AI worker is not needed just to execute a command.

## 2. Start Swift and check the connection

Run this in Terminal B, while the model is running in Terminal A:

```bash
curl --max-time 5 http://127.0.0.1:18080/health
```

Expected result:

```json
{"status":"ok"}
```

Then run:

```bash
curl --max-time 5 http://127.0.0.1:18080/v1/models
```

This returns a longer response. Look for **`swift-qwen`**. That is the name OpenCode uses for this model.

| What you see | What to do |
|---|---|
| `status: ok` and `swift-qwen` | Continue. |
| Connection refused | Check Terminal A. The server may be stopped or still loading. |
| Loading message | Wait until loading completes, then repeat the check. |
| Different model name | Check the launcher's alias and the OpenCode provider settings using the [reference](09-two-model-reference.md). |

`127.0.0.1` means **this PC**. It works even when the server also accepts connections from your home network. You do not need to change it just because the launcher prints a LAN address.

For OpenCode on a different computer, use the server PC's address instead. Follow the [network guide](05-network-access.md) for that case. Do not use `0.0.0.0` as a destination address.

## 3. Install or update the setup once

Skip this section during normal daily use.

Before proceeding, you should have a working Swift server and OpenCode installed. Check OpenCode with:

```bash
~/.opencode/bin/opencode --version
```

If that executable is missing, follow the [official OpenCode installation instructions](https://opencode.ai/docs/cli/), then return here. If your executable is elsewhere, use its actual path.

### Open a terminal in this repository

Open the `sysopt-docs` repository folder in your editor, then open a terminal there. Check:

```bash
pwd
```

The result should end in `/sysopt-docs`, or the name you gave this repository when cloning it.

Now enter the setup folder:

```bash
cd "[05] Local LLM/common/two-model"
```

Run the preview:

```bash
python install-config.py
```

Expected: it prints the destination, the changes it would make, and **`Preview only. Nothing changed.`** Reading the preview does not install anything.

### Choose one installation command

| Your situation | Run from the setup folder |
|---|---|
| No OpenCode configuration exists yet | `python install-config.py --install` |
| You already use the older two-model JSON configuration | `python install-config.py --upgrade` |
| You already installed the current setup | Neither command is needed. Go to Daily use. |

The installer refuses to use `--install` over an existing configuration. The upgrade keeps your providers, keys, main-model selection, MCP connections and unrelated settings. It updates the two agent policies and installs the guard plugin. Existing JSONC configuration needs a manual merge; the helper will stop and say so.

Expected after a successful install or upgrade: **`Saved.`** An upgrade also prints the backup folder.

### Where it puts the files

| Location | Purpose |
|---|---|
| `~/.config/opencode/opencode.json` | The live settings OpenCode reads. |
| `~/.config/opencode/local/swift-guard/` | The installed reporting fix and task guard. |
| `~/.config/opencode/backups/` | Copies retained before an upgrade. |

`~` means your home folder. The JSON file in this repository is an **example**. Editing that example alone does not update the live settings in your home folder.

The installer does not start or stop Swift. Start a **new OpenCode conversation** after upgrading so the old plan and repeated reasoning do not carry into the new workflow.

## 4. Try one harmless practice task

Use a separate practice folder, not your application. In Terminal B:

```bash
mkdir -p "$HOME/projects/swift-practice"
cd "$HOME/projects/swift-practice"
printf 'local-worker-check\n' > input.txt
~/.opencode/bin/opencode
```

Start with the orchestrator role and an online main model. Paste:

> Use swift-worker exactly once. Give its task the ID `connection-check` and list `input.txt, receipt.txt` as its files, using the required headers. Ask it to read input.txt and create receipt.txt with exactly the same content, including the final newline. Do not run shell commands or change other files. After it finishes, read receipt.txt yourself and report what you actually observed.

Look for **Swift-Worker Subagent** or a `subagent` call selecting `swift-worker`. A message saying “I will delegate” is only a plan; the actual tool call shows that delegation happened.

After it finishes, open another terminal and compare the files:

```bash
cd "$HOME/projects/swift-practice"
cmp input.txt receipt.txt
```

**No output means the files match.** An error means they do not match or one is missing. This proves the connection and simple file tools work. It does not prove Swift can build a whole application reliably.

You can now close the practice OpenCode conversation and open OpenCode from your real application's folder.

## 5. What happens when Swift struggles?

The intended process is:

1. The main model gives Swift one small task.
2. Swift edits or checks the named files and returns a report.
3. The main model reads the actual changes and check results.
4. It may request one focused correction if the evidence shows progress.
5. If the task still fails, the main model implements it directly or explains the blocker.

The guard enforces a 4,000-character prompt limit, one or two **declared** file paths, and two attempts for the same task ID in one main conversation. The declared paths are not a filesystem sandbox. Existing OpenCode permissions still apply.

The main agent decides whether a task is simple enough and whether progress is meaningful. Those decisions are instructions, not an automatic correctness checker. A test run by an agent can still be incomplete or wrong.

If you see an attempt-limit error, you can say:

> Stop retrying this with Swift. Inspect the existing changes and finish the task directly with the main model, or explain the blocker.

Do not change the task ID just to get around the limit.

## 6. Why the model can look finished while OpenCode is waiting

One task can contain several rounds:

```text
Swift generates a command
OpenCode runs the command
Swift reads its output and chooses the next step
The worker reports back
The main model reviews the result
```

`stop processing` in the llama.cpp terminal means **one model response ended**. OpenCode may now be running a test, import or build. It does not mean the entire task is finished.

The importer progress logging added to the application is separate from this OpenCode setup. It prints the current import stage, elapsed time and completed block counts. A ten-second heartbeat shows where it is waiting. That makes the wait visible; it does not make the import faster. See the application's `scripts/README.md` for how to run it and follow its log.

## 7. Common questions

**Do I have to buy another model or install Docker for this guard?**

No. The guard is a few local JavaScript files. It uses the Swift server and OpenCode already configured. SearXNG may use Docker in its own guide, but it is not required for delegation.

**Does the guard use MCP?**

No. It is an OpenCode plugin. MCP tools such as Context7 can provide documentation, but they do not connect the two models in this setup.

**Can I upgrade the online model later?**

Yes. Use `/connect` if authentication is needed, then `/models` to choose the model. The worker stays pinned to Swift. The [reference](09-two-model-reference.md#change-the-online-main-model) explains changing the default for future conversations.

**Is a short or valid-looking report proof that the work is correct?**

No. The main model must inspect the files and real check results. Strict typed result validation and an automatic correctness controller have not been built.

**Does this guarantee token savings?**

No. Local implementation can reduce cloud work, but excessive planning, checking and repeated repairs can cancel that benefit. Measure completed tasks, including the review and repair work.

**How do I stop for the day?**

End your OpenCode session when you are finished. To stop Swift, press Ctrl+C in the terminal running it. Close only your own running model process. Closing OpenCode alone does not necessarily stop the model server.

## 8. More detailed checks, only when needed

The [reference](09-two-model-reference.md) explains the budgets, settings, reporting fix, diagnostic test and backups. You do not need to run the ten-step reporting test before every coding session.

The [setup-folder README](two-model/README.md) explains each bundled file. Start there if you want to inspect the implementation.
