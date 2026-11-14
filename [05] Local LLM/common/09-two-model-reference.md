# Two-model coding: settings, checks and troubleshooting

Start with the [beginner walkthrough](08-two-model-coding.md) for daily use and installation. This page is the reference for changing settings, diagnosing failures, and understanding the limits of the setup. It describes the repository example, not any particular reader's hardware.

[Local LLM index](../README.md) | [Files in this setup](two-model/README.md) | [Plugin source](two-model/swift-guard/index.js)

## Names and file locations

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

For daily startup, installation and the first practice task, use the [beginner walkthrough](08-two-model-coding.md).


## Terms used in the settings

| Word | Meaning here |
|---|---|
| Provider | The service/address a model request goes to |
| Endpoint | A URL the program calls, such as the local `/v1` address |
| Model ID | The name the server expects, here `swift-qwen` |
| Agent | Instructions, model choice and permissions for a role |
| Context | The instructions, messages, code and tool results supplied to a model |
| Token | A piece of text used to measure input, output and context size |

`swift-local/swift-qwen` has two parts. `swift-local` is our OpenCode provider name; `swift-qwen` is its model name. The server receives the alias `swift-qwen`, not the GGUF filename.


## Verify an application change

Read the diff and run the project's real checks. For a TypeScript project with an existing `lint` script, these are useful starting commands from the project directory:

```bash
git diff
npx --no-install tsc --noEmit --incremental false
npm run lint
```

Type checking and linting do not establish correct behavior. Use relevant tests, exercise the feature, and check failure cases. Before writing new checks, inspect the project's existing test commands. At a suitable milestone, run the build too. On a memory-constrained machine, avoid piling large builds, browser sessions and model workloads on top of each other unnecessarily.

The worker might say a check passed. Read the actual tool result or run it yourself. If the worker also wrote the test, inspect whether the expected behavior matches your requirement rather than repeating the implementation's assumptions.


## Short reports and detailed diagnostics

The main model needs different amounts of detail for different tasks. **The example enforces task admission limits and repairs final-step reporting. It does not enforce typed response schemas or run an automatic semantic loop detector.** The following are prompts you can use now, not a claim that a validation system has been installed.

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

A strict result validator would still need to validate the result structure, retain artifacts, check real command outcomes and reject unsupported success claims. That is future work. Writing JSON in a prompt does not implement those checks. Jev is optional and is not part of this setup.


## Memory, reasoning and task limits

| Budget | Example setting | Meaning |
|---|---|---|
| Example server context | 65,536 total tokens | Runtime allocation shared between input and generated text |
| Example server generation ceiling | 16,384 tokens | Maximum permitted generation, subject to request limits |
| OpenCode worker context | 32,768 total | A deliberately smaller client conversation budget |
| Worker input | 24,576 tokens | Includes instructions, messages, tools, code and results |
| Worker output | 8,192 tokens | Includes reasoning and visible output/tool calls |
| Worker thinking | Up to 4,096 tokens, medium effort | Leaves roughly 4,096 output tokens when the whole thinking budget is used |
| Worker steps | 10 model steps per round | Final step has tools disabled; finish normal work earlier |
| Delegation prompt | At most 4,000 characters, one or two named files | Enforced by the local plugin |
| Attempts | At most 2 per Task-ID per parent session | Original attempt plus one focused correction |

These ceilings do not force the model to use every token. The client budget does not reduce the server's existing GPU allocation. The OpenCode model-specific request settings can override launcher defaults for that client's calls.

More reasoning can help some tasks and can also waste time. A cap limits wasted generation; it does not guarantee correctness. Keep the smaller worker tasks compatible with the output budget.

### If it repeats the same plan

Cancel the repeating response. Start a new conversation or new independent worker task, carrying forward only a short factual checkpoint. Do not paste the repeated reasoning into the new prompt. Restarting the server does not erase the history stored and resent by the client.

`--no-reasoning-preserve` excludes earlier reasoning where the template supports it. Ordinary messages, tool results and repetitive text stored as normal content can still remain. A fresh conversation in the same window is fine; you do not need to close the editor.

The OpenCode example requests medium effort and a 4,096-token thinking budget. Check your launcher separately; it may use different defaults. Do not stop a running server to experiment while another client is using it. Confirm that the model is idle before tests that consume its single inference slot.


## Change the online main model

Use `/connect` for the chosen provider/account, then select the exact available model through `/models`. This changes the current session's model. To change the default for future sessions, edit only the top-level `model` string in `~/.config/opencode/opencode.json`.

Keep this worker entry:

```json
"model": "swift-local/swift-qwen"
```

It belongs inside `agents.swift-worker`, not at the top of the file. The main model and worker can therefore be changed independently. Supported authentication, subscriptions, limits and API billing depend on the provider; check before paying. The local worker connection does not make every subscription compatible.


## Troubleshooting

| Symptom | Check next |
|---|---|
| `opencode: command not found` | Use `~/.opencode/bin/opencode`; confirm the executable exists |
| Connection refused | Check the model health URL and port; leave the running server intact if another client is using it |
| Health never becomes ready | Read model logs; if mmap stalls on ROCm, test `--load-mode none` |
| Local model missing | Check the provider URL, alias and installed OpenCode version; inspect `models --standalone` |
| Worker uses the online model | Check the worker's explicit `model` reference; a missing model can inherit the parent |
| Main agent cannot edit or run tests | Upgrade the original restricted profile; inspect project and global permissions too |
| Worker returns empty at its step limit | Verify `local.swift-guard` is loaded; use the isolated test below |
| Task rejected by guard | Use the required headers, reduce scope, or implement directly; do not evade the cap |
| Worker sees the wrong directory | Use shell `cd` before launching. Inherited `PWD` can affect project selection; check the directory shown by the client |
| Free model unavailable or limited | Select another currently available main model; keep the Swift worker entry |
| It says it delegated but nothing changed | Inspect actual delegation/tool activity and the diff; narration is not execution |
| Large logs consume the conversation | Request relevant diagnostics plus a real retained artifact; do not discard decision-critical evidence |
| Context7 fails | Inspect its connection/authentication/limit messages; local delegation itself does not depend on Context7 |
| A file import would destroy learner data | Stop, settle the data-preservation design, then assign a smaller task |


## Measure savings

With a free main model, there is no cloud API bill to reduce. With a fixed-price subscription, the fee remains fixed; successful delegation may conserve allowance. With metered billing, count cloud planning, review and repair as well as the local execution cost.

Record a few real tasks: task type, whether Swift passed the required checks, repair attempts, cloud usage, elapsed time and your review time. Compare similar tasks using the same acceptance checks. No percentage saving or high reliability was established by the connection test.


## Implemented features and remaining limits

| Capability | Status |
|---|---|
| Online main model delegates to local Swift | Configuration provided; verify with the file-copy exercise |
| Separate worker context and explicit model selection | Included in the example |
| Context7 documentation connection | Included; availability and authentication require checking |
| Bounded thinking and worker steps | Included; not a guarantee against loops |
| Task-specific short/detailed reporting | Can request through prompts |
| Final-step reporting compatibility fix | Implemented for the Swift/OpenAI-compatible request boundary |
| Prompt size, declared file count and attempt caps | Enforced by the local plugin |
| Main-model direct implementation | Enabled; complex work need not pass through Swift |
| Enforced typed return values | Not implemented |
| Automatic repetition/progress watchdog | Not implemented |
| Independent automated acceptance controller | Not implemented |
| Jev-based task routing | Not installed or required |
| Reliable savings estimate for your coding tasks | Not measured |

### Test reporting without touching your application

Run this only while Swift is idle. It uses temporary files, separate OpenCode settings/history, and the local model only. It retains diagnostic logs under the printed temporary path.

```bash
python "$HOME/path/to/sysopt-docs/[05] Local LLM/common/two-model/check-reporting.py" --steps 10
```

Expect `passed: true`, ten observed model steps, and a final report containing all nine fixture values. `--steps 3` provides a quicker boundary check. `--baseline` deliberately disables the compatibility repair and may return a nonzero exit code when reproducing the failure. No application files or database are used. This verifies reporting, not coding quality or token savings.

The failure reproduced on OpenCode 2.2.6: the last-step instruction arrived as an assistant message, and Swift stopped without a useful report. Changing only that known instruction to a user message restored reporting while keeping `tool_choice: none`. The plugin targets only primary requests through `swift-local` and that exact boundary marker. Ordinary assistant messages and other providers are unchanged. Recheck after client upgrades.

Reporting checks passed at ten steps with MTP enabled and disabled. The plugin uses supported V2 hooks without an SDK dependency, a proxy or an extra model call. Unit checks are available with `node swift-guard/guard.test.mjs` from the `two-model` folder. A task cap does not establish correctness; review files and real checks.


## Official references

These explain the underlying features; the configuration above is a reusable example that must be verified on the reader's system.

- [OpenCode CLI](https://opencode.ai/docs/cli/)
- [Provider connections](https://opencode.ai/docs/providers/)
- [Model selection and session defaults](https://opencode.ai/docs/models/)
- [Agent configuration and model inheritance](https://opencode.ai/docs/agents)
- [Tools, delegation and retained output](https://opencode.ai/docs/tools/)
- [Configuration format](https://opencode.ai/docs/config/)
- [V2 plugin hooks](https://opencode.ai/docs/build/plugins/server/)
- [Reported ROCm mmap loading issue](https://github.com/ggml-org/llama.cpp/pull/31886)
