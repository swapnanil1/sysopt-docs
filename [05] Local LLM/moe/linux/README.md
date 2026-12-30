# Qwen4 on Arch Linux and CachyOS

[Model files](../README.md) · [Windows](../windows/README.md)

## Install

Run this from the root of a clone as your regular user. The clone can live anywhere. Allow about 40 GiB free on an SSD.

```bash
./install-llm.sh
```

1. Review the printed `sudo pacman -Syu --needed …` command if packages are missing. Confirm to install. Reboot and rerun setup if a kernel upgrade leaves ROCm unavailable.
2. Choose **1** to download 32.04 GB from Unsloth or **2** and paste the directory containing both GGUFs. Setup copies imported files and checks the pinned SHA-256 of each shard. It recognizes the older IQ3_XXS second shard. Leave the original files in place until verification finishes.
3. Setup checks the RX 9070 and ROCm access, resolves the latest **stable (non-prerelease) GitHub release** of llama.cpp (e.g. [v1.2.0](https://github.com/ggml-org/llama.cpp/releases/tag/v1.2.0) → `b13368`, mapped via its `nightly-tag.txt` asset), builds it with HIP for `gfx1201` and native CPU optimization, and verifies the staged server and UI. Vulkan is disabled. Prereleases and drafts are never selected.
4. Open a new Bash terminal and run `ai`. In the current terminal use `~/llms/bin/ai`. Setup backs up a regular `~/.bashrc` before adding the command directory to PATH. For a linked Bash profile add `export PATH="$HOME/llms/bin:$PATH"` yourself.

There is no automatic model startup. Once installed, the checkout can be moved or removed. From an older installation, stop the old server and run `./install-llm.sh --import "$HOME/llms/models/Qwen4"`. This needs space for a second copy. Existing installations are left in place.

## Daily use

| Command | Action |
|---|---|
| `ai` | Start the guarded server in the background |
| `ai status` | Show the managed process and launch settings |
| `ai logs` | Follow the server log. Ctrl+C stops following |
| `ai stop` · `ai restart` | Control only the process started by this installation |
| `ai run` | Run in the foreground until Ctrl+C |
| `ai check` | Check files, memory counters and server version |

Open [Llama Chat](http://127.0.0.1:18081) or use `http://127.0.0.1:18081/v1` with model ID `qwen4-35b`. The port can listen during loading. Wait for `curl -fsS http://127.0.0.1:18081/health` to return `ok`.

The default uses 81,920 tokens, `q8_0` target and draft KV caches, `draft_ubatch: 512`, MTP depth 3, 18 CPU / 22 GPU expert layers, 2,048 batch and microbatch, six CPU threads pinned to cores `0-5` (`cpu_affinity: "0-5"`, set to `null` or `CPU_AFFINITY=` on other CPU layouts) and two checkpoints. Edit `~/llms/config/server.json` and restart for persistent changes. An optional client can supply a verified adapter through `config/harness.json` when `adapter` is `"auto"`. Set it to `null` for the base weights.

For extra VRAM headroom try `QWEN_PROFILE=wide ai restart` (19 CPU / 21 GPU) or `QWEN_PROFILE=balanced ai restart` (also reduces MTP depth and microbatch). Other temporary overrides include `CONTEXT=49152`, `MTP=0` and `BATCH=1024`. Overrides apply to that launch only. The [memory guard](memory_guard.py) warns below 576 MiB free VRAM and stops inference under sustained pressure or at critical thresholds.

## Files and maintenance

Under `~/llms/`, back up `models/Qwen4-35B-A3B/` and `config/`. The installed engine lives in `runtime/llama.cpp/`, commands in `bin/`, and builds, logs, temporary files, cache and the previous engine in `.local/`.

Run these options from a checkout. Stop inference before replacing the engine.

| Option for `./install-llm.sh` | Purpose |
|---|---|
| `--dry-run` | Preview the destination and missing weight size |
| `--download` · `--import DIR` | Skip the model menu |
| `--check` | Rehash both installed files and run `ai check` |
| `--update` | Check and build the latest stable GitHub release, keeping settings |
| `--rollback` | Swap the installed engine and command with the previous copy |
| `--offline` | Rebuild with existing packages, pinned stable source (`v1.2.0` / `b13368`), cached UI and local weights |

Interrupted downloads resume from `.part`. Inspect a mismatched file and move it aside before retrying. If compilation runs out of RAM use `JOBS=2 ./install-llm.sh`. For device errors check `/opt/rocm/bin/rocm_agent_enumerator`, `/dev/kfd` and `/dev/dri/renderD*`. Expect `gfx1201` and read/write access.

## Verified client stack

Last verified on Arch/CachyOS (RX 9070, `llama.cpp v1.2.0` / `b13368`): **Zed `1.34.0`**, **Pi CLI `1.12.0`** and **`pi-acp 0.0.36`** passed all 7 automated compatibility checks (approvals, modes, resume, settings and adapter ownership). Live Zed GUI usage is separate from the mock checks.
