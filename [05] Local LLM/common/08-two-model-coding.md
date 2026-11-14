# Two-model coding, explained from the beginning

[Start here](../README.md) · [Linux server](../%5B02%5D%20Linux.md) · [Network addresses](05-network-access.md)

**Start with OpenCode.** This guide covers direct delegation from an online main model to your local Swift worker. It does not require Jev, a custom router, or another model download. Other coding clients have different connection and delegation rules; their configuration files are not interchangeable with this one.

This example targets the **OpenCode V2 configuration format**. Free models and provider login options can change; verify availability in your installed version.

## 1. The idea in ordinary language

You have two models doing different jobs:

- **Main model:** talks with you, understands the request, decides the approach, assigns small tasks, and reviews the result. It runs online through a provider.
- **Local worker:** reads relevant project files, implements one small task, and reports what happened. Swift runs on your GPU through llama.cpp.
- **OpenCode:** the program on your computer that connects them and executes their file and terminal tools.

OpenCode itself is not the stronger model. The model selected for the main conversation determines its capabilities. Paying for a model does not guarantee that every answer is better.

```mermaid
sequenceDiagram
    participant You
    participant App as OpenCode on your PC
    participant Main as Online main model
    participant Swift as Local Swift model
    participant Files as Project files and checks
    You->>App: Request one feature
    App->>Main: Request and relevant context
    Main->>App: Inspect files, then delegate a small task
    App->>Swift: New worker conversation with task and tools
    Swift->>App: Request a read, edit, or check
    App->>Files: Execute permitted operation
    Files-->>App: Actual result
    App-->>Swift: Tool result
    Swift-->>App: Worker report
    App-->>Main: Worker report
    Main->>App: Inspect evidence and decide next step
    App-->>You: Result and remaining work
```

The models do not share a brain. The main model must give the worker a complete task. Fresh worker conversations have separate histories, but they can work on the same files. An independent conversation is not a separate filesystem or a guarantee against mistakes.

## 2. Example layout and names

| Item | Location or value |
|---|---|
| Model files and launcher | `~/llm/` |
| Running-model program | llama.cpp `llama-server` |
| Model alias | `swift-qwen` |
| Model API base address | `http://127.0.0.1:18080/v1` |
| OpenCode executable | `~/.opencode/bin/opencode` |
| OpenCode configuration | `~/.config/opencode/opencode.json` |
| Default primary agent | `orchestrator` |
| Example main model | `opencode/deepseek-v4.1-flash-free` |
| Local worker agent | `swift-worker` |
| Worker model reference | `swift-local/swift-qwen` |

These are example paths and names, not a description of the reader's installed system. Follow the readiness and file-copy checks below to verify your own setup. A file-copy check verifies the connection and simple tools; it does not establish coding quality or a percentage of savings.

**Already configured a similar setup?** Start with sections 4, 6 and 7 to verify it before replacing any configuration.

## 3. Six words worth knowing

| Word | Meaning here |
|---|---|
| Provider | The service/address a model request goes to |
| Endpoint | A URL the program calls, such as the local `/v1` address |
| Model ID | The name the server expects, here `swift-qwen` |
| Agent | Instructions, model choice and permissions for a role |
| Context | The instructions, messages, code and tool results supplied to a model |
| Token | A piece of text used to measure input, output and context size |

`swift-local/swift-qwen` has two parts. `swift-local` is our OpenCode provider name; `swift-qwen` is its model name. The server receives the alias `swift-qwen`, not the GGUF filename.

## 4. First make sure Swift is reachable

Use two terminals. Terminal A runs the model; Terminal B is for checking and then using OpenCode.

If Swift is already running, leave Terminal A alone. Otherwise:

```bash
cd ~/llm
./start-llm.sh
```

The repository's example launcher defaults to LAN access; inspect your own launcher before relying on this. Leave that terminal running. In Terminal B:

```bash
curl --max-time 5 http://127.0.0.1:18080/health
```

Expected when ready:

```json
{"status":"ok"}
```

Then check the advertised model:

```bash
curl --max-time 5 http://127.0.0.1:18080/v1/models
```

Look for `swift-qwen`. A responding port without a healthy model is not enough. If loading is still in progress, wait before debugging OpenCode.

Some ROCm configurations can stall during memory-mapped model loading. In that case, test the runtime's `--load-mode none` option. Do not delete model files or caches to solve a connection error. Do not copy a launcher template over a working configuration without comparing its flags.

### Same PC versus another PC

`127.0.0.1` means **the machine running OpenCode**. When both programs run here, use the loopback address above. For OpenCode on another computer, replace the provider's `baseURL` with `http://SERVER-IP:18080/v1`, using the model server's actual LAN IP. Do not enter `0.0.0.0` as a destination. See the [network guide](05-network-access.md).

## 5. Install the OpenCode configuration only if needed

Check the installed executable:

```bash
~/.opencode/bin/opencode --version
```

If it is absent, install OpenCode using its [official instructions](https://opencode.ai/docs/cli/), then check the version. Do not download another copy of Swift or install Ollama just for this guide. Use the llama.cpp server prepared in the preceding server guide.

The complete, reusable configuration is [two-model/opencode-v2.example.json](two-model/opencode-v2.example.json). It contains the local provider, the two roles, a free main-model default, and Context7. Inspect any existing configuration before installing the example.

Replace `$HOME/path/to/sysopt-docs` with your checkout path in both commands below. For a new installation, preview the bundled helper:

```bash
python "$HOME/path/to/sysopt-docs/[05] Local LLM/common/two-model/install-config.py"
```

If it says the configuration matches, skip installation. If it says the existing file differs, keep that file and merge the example carefully. The helper deliberately refuses to overwrite JSON or JSONC settings, including credentials you may have added.

Only when no configuration exists:

```bash
python "$HOME/path/to/sysopt-docs/[05] Local LLM/common/two-model/install-config.py" --install
```

This creates `~/.config/opencode/opencode.json`. It does not start or stop a service.

### Understand the important settings

| Setting | What it does |
|---|---|
| Top-level `model` | Chooses the default online main model |
| `default_agent: orchestrator` | Selects the planning/delegation role |
| `providers.swift-local.settings.baseURL` | Points to your existing model server |
| `apiKey: local-no-auth` | A placeholder for this unauthenticated local endpoint; not an online credential |
| `agents.swift-worker.model` | Pins the worker to the local provider instead of inheriting the main model |
| Model `body` | Sends medium effort, a 4,096-token thinking budget and no previous-reasoning preservation |
| `mcp.servers.context7` | Makes online documentation tools available; not required for model-to-model communication |

Your Code OSS `mcp.json` does not automatically configure OpenCode. File reads and edits are provided by OpenCode itself; you do not need a filesystem MCP server for this setup.

## 6. Open the correct project and verify the roles

First use the shell to enter your project:

```bash
cd ~/projects/my-app
~/.opencode/bin/opencode
```

If `opencode` works directly in your terminal, you can use that shorter command. The full path avoids a missing-PATH problem.

Use `/models` to inspect or change the main model. For the initial setup, select an available free model. The example names one free model; free choices can change. If a provider requires sign-in, follow `/connect`; do not assume an unrelated chat subscription is an API key.

Your main role should be **orchestrator**. From a regular terminal, these diagnostic commands list the registered models and agents:

```bash
~/.opencode/bin/opencode models --standalone
~/.opencode/bin/opencode debug agents --standalone
```

Look for `swift-local/swift-qwen`, `orchestrator` and `swift-worker`. The agent listing is long; this is normal. `--standalone` uses a private OpenCode server for the diagnostic command. It does not restart llama.cpp.

## 7. Try a harmless task before building an application

Use a practice directory so the first test cannot accidentally become an application rewrite. In a terminal:

```bash
mkdir -p ~/projects/swift-agent-practice
cd ~/projects/swift-agent-practice
printf 'local-worker-connection-check\n' > input.txt
~/.opencode/bin/opencode
```

Paste this request:

> Use swift-worker exactly once. Give it this task: read input.txt and create receipt.txt containing the same text, including the final newline. Touch no other files and run no shell commands. Wait for its result, then read receipt.txt yourself and report the text you actually observed. Do not claim success before the worker finishes.

Look for a real `swift-worker` delegation and actual file tools, not just narration saying it delegated. After it finishes, compare the files yourself in another terminal:

```bash
cd ~/projects/swift-agent-practice
cmp input.txt receipt.txt
```

No output means the files match. A mismatch or missing-file error means the test has not passed. Do not start a larger coding task until you understand the failure.

The main model can read files and request a worker, but this orchestrator profile cannot edit files or run shell commands itself. That helps make the roles visible. The worker's report is still a model-generated report; your comparison supplies independent evidence.

## 8. Use it for a real feature, one task at a time

Start by inspecting what already exists:

```bash
cd ~/projects/my-app
git status --short
~/.opencode/bin/opencode
```

Existing changes are your work; neither role should discard them. A useful first request is:

> Read AGENTS.md, PROJECT_RULES.md, package.json and the directly relevant files. Explain the current behavior. Propose one small next task. Wait for me to review the plan before changing files.

After agreeing on the plan, give a bounded task:

> Delegate only the syllabus-heading parser to swift-worker. Specify its input, returned structure, examples, edge cases and allowed files. Keep database and UI changes out of this task. Ask it to run the relevant existing checks and return their actual outcomes. Review its diff and results after completion.

The main model should settle decisions before assigning implementation. For example, decide whether lesson slugs are global or chapter-scoped before asking Swift to write an importer. The worker should not repeatedly reconsider the whole architecture while writing a function.

| Good initial local task | Keep with the main model and your review |
|---|---|
| One parser with explicit examples | Decide import identity and idempotency rules |
| A small form following an existing pattern | Decide authentication and authorization behavior |
| A mechanical mapping with clear checks | Plan migrations and preservation of learner data |
| One narrow bug with a reproduction | Resolve unclear requirements or cross-cutting design |

These are starting policies, not measured guarantees. The main model can also be wrong.

### What if Swift cannot do the task?

Ask for the actual error and reduce the task once. If it still fails, stop repeating it. The main model can investigate and propose a correction. When you want the online model to implement directly, select the normal **Build** agent and confirm the online model in `/models`; this avoids the orchestrator's direct-edit restriction. Switch back to orchestrator afterward for local delegation.

Use one local worker at a time. A new child conversation is appropriate for an independent task; reuse a child only for a focused correction. Do not ask two workers to edit the same checkout simultaneously.

## 9. Check the work yourself

Read the diff and run the project's real checks. For a TypeScript project with an existing `lint` script, these are useful starting commands from the project directory:

```bash
git diff
npx --no-install tsc --noEmit --incremental false
npm run lint
```

Type checking and linting do not establish correct behavior. Use relevant tests, exercise the feature, and check failure cases. Before writing new checks, inspect the project's existing test commands. At a suitable milestone, run the build too. On a memory-constrained machine, avoid piling large builds, browser sessions and model workloads on top of each other unnecessarily.

The worker might say a check passed. Read the actual tool result or run it yourself. If the worker also wrote the test, inspect whether the expected behavior matches your requirement rather than repeating the implementation's assumptions.

## 10. Short answers when enough, diagnostics when needed

This is the reporting idea discussed in chat. **The example asks for concise reports; it does not yet enforce typed response schemas or run an automatic loop detector.** The following are prompts you can use now, not a claim that a validation system has been installed.

For a simple factual check:

> Check whether the specified file exists. Return completed with answer true or false. If you cannot check, return blocked with answer null and the reason. Do not treat a failed check as false.

For implementation:

> On success, return changed paths, the checks actually run and their outcomes. On failure, include the relevant error and what remains uncertain. Keep a complete log available in a project-local artifact file when needed. Return its exact path so the main agent can read it. Do not suppress diagnostics needed to make the next decision.

An illustrative response contract is:

```json
{
  "status": "completed",
  "answer": true,
  "evidence": {
    "check": "specified test command",
    "artifact": ".ai-artifacts/task-001/test.log"
  }
}
```

That path is an example. A worker must actually create the artifact before returning it. Never invent an evidence file. Use a directory you intend to retain and keep credentials or personal data out of shared logs.

For a blocked check:

```json
{
  "status": "blocked",
  "answer": null,
  "reason": "The required test database was unavailable"
}
```

The main agent can ask to read the full log or a relevant range when the short response is insufficient. The model running online receives the file content through OpenCode's read tool; it cannot read your disk directly. Binding each result to the task and file version prevents later edits from making old results look current.

A strict implementation would add code to validate the result structure, retain artifacts, check real command outcomes and reject unsupported success claims. That is future work. Writing JSON in a prompt does not implement those checks. Jev is optional and is not part of this setup.

## 11. Understand the example memory and reasoning limits

| Budget | Example setting | Meaning |
|---|---|---|
| Example server context | 65,536 total tokens | Runtime allocation shared between input and generated text |
| Example server generation ceiling | 16,384 tokens | Maximum permitted generation, subject to request limits |
| OpenCode worker context | 32,768 total | A deliberately smaller client conversation budget |
| Worker input | 24,576 tokens | Includes instructions, messages, tools, code and results |
| Worker output | 8,192 tokens | Includes reasoning and visible output/tool calls |
| Worker thinking | Up to 4,096 tokens, medium effort | Leaves roughly 4,096 output tokens when the whole thinking budget is used |
| Worker steps | 10 model steps per task | Limits successive model/tool rounds, not just one answer |

These ceilings do not force the model to use every token. The client budget does not reduce the server's existing GPU allocation. The OpenCode model-specific request settings can override launcher defaults for that client's calls.

More reasoning can help some tasks and can also waste time. A cap limits wasted generation; it does not guarantee correctness. Keep the smaller worker tasks compatible with the output budget.

### If it repeats the same plan

Cancel the repeating response. Start a new conversation or new independent worker task, carrying forward only a short factual checkpoint. Do not paste the repeated reasoning into the new prompt. Restarting the server does not erase the history stored and resent by the client.

`--no-reasoning-preserve` excludes earlier reasoning where the template supports it. Ordinary messages, tool results and repetitive text stored as normal content can still remain. A fresh conversation in the same window is fine; you do not need to close the editor.

The OpenCode example requests medium effort and a 4,096-token thinking budget. Check your launcher separately; it may use different defaults. Do not stop a running server to experiment while another client is using it. Confirm that the model is idle before tests that consume its single inference slot.

## 12. Upgrade the main model later

Use `/connect` for the chosen provider/account, then select the exact available model through `/models`. This changes the current session's model. To change the default for future sessions, edit only the top-level `model` string in `~/.config/opencode/opencode.json`.

Keep this worker entry:

```json
"model": "swift-local/swift-qwen"
```

It belongs inside `agents.swift-worker`, not at the top of the file. The main model and worker can therefore be changed independently. Supported authentication, subscriptions, limits and API billing depend on the provider; check before paying. The local worker connection does not make every subscription compatible.

## 13. Common problems

| Symptom | Check next |
|---|---|
| `opencode: command not found` | Use `~/.opencode/bin/opencode`; confirm the executable exists |
| Connection refused | Check the model health URL and port; leave the running server intact if another client is using it |
| Health never becomes ready | Read model logs; if mmap stalls on ROCm, test `--load-mode none` |
| Local model missing | Check the provider URL, alias and installed OpenCode version; inspect `models --standalone` |
| Worker uses the online model | Check the worker's explicit `model` reference; a missing model can inherit the parent |
| Main agent cannot edit or run tests | This orchestrator deliberately cannot; delegate checks or run them yourself |
| Worker sees the wrong directory | Use shell `cd` before launching. Inherited `PWD` can affect project selection; check the directory shown by the client |
| Free model unavailable or limited | Select another currently available main model; keep the Swift worker entry |
| It says it delegated but nothing changed | Inspect actual delegation/tool activity and the diff; narration is not execution |
| Large logs consume the conversation | Request relevant diagnostics plus a real retained artifact; do not discard decision-critical evidence |
| Context7 fails | Inspect its connection/authentication/limit messages; local delegation itself does not depend on Context7 |
| A file import would destroy learner data | Stop, settle the data-preservation design, then assign a smaller task |

## 14. What does this save?

With a free main model, there is no cloud API bill to reduce. With a fixed-price subscription, the fee remains fixed; successful delegation may conserve allowance. With metered billing, count cloud planning, review and repair as well as the local execution cost.

Record a few real tasks: task type, whether Swift passed the required checks, repair attempts, cloud usage, elapsed time and your review time. Compare similar tasks using the same acceptance checks. No percentage saving or high reliability was established by the connection test.

## 15. What does this example provide, and what remains to build?

| Capability | Status |
|---|---|
| Online main model delegates to local Swift | Configuration provided; verify with the file-copy exercise |
| Separate worker context and explicit model selection | Included in the example |
| Context7 documentation connection | Included; availability and authentication require checking |
| Bounded thinking and worker steps | Included; not a guarantee against loops |
| Task-specific short/detailed reporting | Can request through prompts |
| Enforced typed return values | Not implemented |
| Automatic repetition/progress watchdog | Not implemented |
| Independent automated acceptance controller | Not implemented |
| Jev-based task routing | Not installed or required |
| Reliable savings estimate for your coding tasks | Not measured |

The next step is to get comfortable with one small delegated feature, inspect its files and checks, and understand why it works. Add stricter automation after the basic workflow is familiar.

## Official references

These explain the underlying features; the configuration above is a reusable example that must be verified on the reader's system.

- [OpenCode CLI](https://opencode.ai/docs/cli/)
- [Provider connections](https://opencode.ai/docs/providers/)
- [Model selection and session defaults](https://opencode.ai/docs/models/)
- [Agent configuration and model inheritance](https://opencode.ai/docs/agents)
- [Tools, delegation and retained output](https://opencode.ai/docs/tools/)
- [Configuration format](https://opencode.ai/docs/config/)
- [Reported ROCm mmap loading issue](https://github.com/ggml-org/llama.cpp/pull/31886)
