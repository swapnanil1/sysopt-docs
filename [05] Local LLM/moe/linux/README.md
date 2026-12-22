# Qwen4 on Arch Linux and CachyOS

[Model files](../README.md) · [Measurements and parameters](tuning.md) · [Windows results](../windows/tuning.md)

The standalone server runs **Qwen4-35B-A3B UD-IQ4_XS with 65,536 tokens and MTP depth 3**. No editor or agent is required. This text-only setup targets the RX 9070 (`gfx1201`, 16 GB) and Ryzen 5 3600 with 16 GB RAM. It builds llama.cpp [b13414](https://github.com/ggml-org/llama.cpp/releases/tag/b13414) from Git with HIP and native CPU optimization. Vulkan is disabled.

## 1. Install the prerequisites

Use the AMDGPU kernel driver and an SSD with about 40 GiB free. The two weights total 32.04 GB. From a fresh Arch or CachyOS install, run the package command yourself. The scripts run as your regular user.

```bash
sudo pacman -Syu --needed base-devel cmake ninja git openssl curl python tar gzip diffutils hip-runtime-amd hipblas rocblas rocminfo
```

Reboot if the upgrade replaced the running kernel. Check the device from a terminal in the desktop session.

```bash
/opt/rocm/bin/rocm_agent_enumerator
/opt/rocm/bin/rocminfo | grep -E 'Marketing Name|gfx1201'
ls -l /dev/kfd /dev/dri/renderD*
```

Expect `gfx1201`, the Radeon RX 9070, and read/write access to the compute and render devices. The tested packages were ROCm 10.2. Arch is rolling, so record the actual versions with `pacman -Q hip-runtime-amd rocblas hipblas`. The HIP component version printed by `hipconfig` can differ from the ROCm release.

## 2. Restore from a clone

Start at the root of a clone containing this guide. The clone can be named `instructions`, `sysopt-docs`, or anything else.

If your changes are local, save a Git bundle to storage that will survive the reinstall. The bundle contains committed instructions, scripts and results. Back up the weights separately to save a 32 GB download.

```bash
# Before reinstalling, from ~/llms with your backup drive mounted
git -C instructions bundle create /path/to/backup/instructions.bundle HEAD refs/heads/main

# After reinstalling the prerequisites, restore your local copy
git clone /path/to/backup/instructions.bundle ~/llms/instructions
cd ~/llms/instructions
```

**Have a backup?** Before setup, put the [two GGUFs](../README.md#linux-iq4_xs) in `~/llms/models/Qwen4/`. The installer reuses verified files, including the older IQ3_XXS second shard. Otherwise it downloads the two IQ4_XS shards.

```bash
bash '[05] Local LLM/moe/linux/setup.sh'
```

[Setup](setup.sh) checks device access, clones the pinned source, verifies and extracts the matching web UI, installs the scripts and shared coding trial, builds the server and benchmark binary, checks `ROCm0`, then verifies or downloads the weights. A fresh install needs internet access. The server runs offline afterward. No service starts at boot.

The build may warn that it is “building without an embedded UI.” This is expected. The launcher serves the verified release files from `ui/llama-b13414/` with `--path`. This also avoids a second UI download during offline rebuilds.

```text
~/llms/
  instructions/                    optional location of this clone
  models/Qwen4/                    two GGUF files
  llamacpp/
    src/                           llama.cpp Git checkout
    build-gfx1201/bin/             llama-server, llama-bench and libraries
    ui/llama-b13414/               offline Llama Chat
    cache/  tmp/                   release archive and working files
    logs/  benchmarks/             build logs, server logs and trial JSON
    start-qwen4.sh  build.sh
    memory_guard.py  benchmark.py  coding_trial.py
```

To change the installation directory, prefix setup with `LLMS_ROOT=/absolute/path` and use that directory in place of `~/llms` below. Setup copies the helpers so the installed launcher and tests work independently of the clone. Rerunning setup preserves numbered backups of changed helpers and leaves a different source revision alone. Stop any running server before rebuilding.

## 3. Start and verify

The default places routed experts from 18 blocks on the CPU and 22 on the GPU. Both batch sizes are 2,048. This leaves little desktop VRAM on a 16 GB card. The [memory guard](tuning.md#memory-guard) can stop the server if other apps consume the remaining memory. Check desktop load first with `python3 -B ~/llms/llamacpp/memory_guard.py --check`.

```bash
cd ~/llms
./llamacpp/start-qwen4.sh
```

Open [Llama Chat](http://127.0.0.1:18081/) when the model finishes loading. The server runs in the foreground. Use **Ctrl+C** to release the GPU. For an editor, set the OpenAI-compatible base URL to `http://127.0.0.1:18081/v1`, model ID to `qwen4-35b`, and context to `65536`. Use `local` if a key placeholder is required. The server binds only to loopback.

To use the model in Code OSS, [restore the local endpoint and Qwen4 Ask, Plan and Agent profiles](../../common/04-code-oss-setup.md#qwen4-on-this-machine).

In another terminal, check the live server.

```bash
curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/v1/models
curl -fsS http://127.0.0.1:18081/props | python3 -c 'import json,sys; print(json.load(sys.stdin)["default_generation_settings"]["n_ctx"])'
```

Expect `ok`, `qwen4-35b` and `65536`. A 503 during startup can mean the model is still loading.

| Profile | Command from `~/llms` |
|---|---|
| 64K + MTP, default | `./llamacpp/start-qwen4.sh` |
| 64K + MTP, 19 CPU / 21 GPU | `QWEN_PROFILE=wide ./llamacpp/start-qwen4.sh` |
| 64K + MTP, lower VRAM use | `QWEN_PROFILE=balanced ./llamacpp/start-qwen4.sh` |
| 64K, MTP off | `MTP=0 ./llamacpp/start-qwen4.sh` |
| 48K + MTP | `CONTEXT=49152 ./llamacpp/start-qwen4.sh` |
| 48K, MTP off | `CONTEXT=49152 MTP=0 ./llamacpp/start-qwen4.sh` |
| 32K, MTP off | `CONTEXT=32768 MTP=0 ./llamacpp/start-qwen4.sh` |

Run one server at a time. If desktop memory is tight, start with `balanced` (19 CPU blocks, microbatch 1,536 and MTP depth 2). The `wide` option keeps depth 3 and microbatch 2,048 while moving one more expert block to the CPU.

## 4. Test the installation

Stop the interactive server first. The [benchmark runner](benchmark.py) owns port 18081 during the test. It starts a monitored server, checks the API, browser page and live context, runs the [coding trial](../coding_trial.py), then stops its own server.

```bash
cd ~/llms
QWEN_PROFILE=performance python3 -B llamacpp/benchmark.py daily-mtp3 65536 18 --ub 2048 --mtp --coding
```

Look for a passing JSON file in `llamacpp/benchmarks/` and the matching log in `llamacpp/logs/`. Compare the deep edit and memory readings with the [measured profiles](tuning.md). To check an already-running default server without restarting it, run `python3 -B llamacpp/coding_trial.py --context 65536`.

## Recovery

- **Interrupted download** — rerun setup. It resumes `.part` files and checks SHA-256 before renaming them. If verification fails, move the named file aside and rerun. Setup never repairs a mismatched model in place.
- **Offline rebuild** — use `bash '[05] Local LLM/moe/linux/setup.sh' --offline` from the clone with the packages, pinned source, cached UI archive and weights already present. If a build ran out of memory, rerun setup with `JOBS=2` so the remaining steps also finish. For a compile-only retry use `JOBS=2 ~/llms/llamacpp/build.sh`. The tested default is six jobs. After a toolchain change, move the old `build-gfx1201` directory aside first.
- **Memory guard stopped the server** — close GPU-heavy apps. Try `BATCH=1024 ./llamacpp/start-qwen4.sh` to reduce compute buffers, or switch to 48K without MTP to lower host RAM demand. Check `free -m` and `vmstat 1` for swap activity. See the [guard thresholds](tuning.md#memory-guard).
- **Missing or ambiguous GPU** — the guide assumes one RX 9070 on `ROCm0`. The guard discovers its PCI address through sysfs. For multiple matching devices, set `GPU_PCI` to the correct PCI address and use `DEVICE` for the matching llama.cpp device. Confirm the mapping before running a trial.
