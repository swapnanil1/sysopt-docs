# RX 9070 Linux results and launch parameters

[Fresh install](README.md) · [Measured runs (CSV)](rx9070-2026-12-17.csv) · [Windows IQ3 results](../windows/tuning.md)

On December 17, 2026 the test system ran Arch Linux with a CachyOS kernel, i3/Xorg, ROCm 10.2, an RX 9070 with 16,304 MiB usable VRAM, a Ryzen 5 3600, 16 GB system RAM, zram and NVMe storage. The weights were Unsloth UD-IQ4_XS with the updated MTP head. llama.cpp was b13414, commit `ce8635e3eeda898d63529232e5c8da116b92b875`.

## Coding trial

The [shared fixture](../coding_trial.py) checks a file read, an exact minimal replacement, a simulated test call and a final reply. It uses temperature zero, high reasoning effort and preserved thinking. Each request has a 120-second timeout. Prompt and generation rates come from the deep `replace_text` turn. Task time sums the four deep turns and excludes startup and the short fixture.

| Context | MTP | CPU expert blocks | New prompt tokens | Prefill tok/s | Decode tok/s | Deep task s | Server peak MiB |
|---|---|---:|---:|---:|---:|---:|---:|
| 32K | Off | 14 | 26,293 | 2,456 | 32.2 | 18.06 | 14,545 |
| 48K | Off | 15 | 39,761 | 2,302 | 30.0 | 25.26 | 14,560 |
| 48K | Depth 2 | 17 | 39,761 | 2,186 | 52.1 | 22.76 | 14,625 |
| 64K | Off | 16 | 53,192 | 2,117 | 29.4 | 33.57 | 14,654 |
| **64K** | **Depth 2** | **18** | **53,192** | **2,083** | **37.1** | **30.34** | **14,762** |
| 64K repeat | Depth 2 | 18 | 53,192 | 2,066 | 56.0 | 30.17 | 14,759 |

All rows passed. At 64K, the long edit used 53,636 prompt tokens including 444 cached tokens. The workload exercised about 82% of the configured window. The two MTP runs each accepted 43 of 44 draft tokens in that edit. The repetitive fixture and varying output lengths limit comparisons. The results do not establish general coding accuracy, sustained full-window reliability or a typical decode rate for free-form responses.

The earlier Windows trials used IQ3_XXS and b12973. The different model, runtime, desktop and launch parameters prevent attributing the difference to the OS alone.

## Why 2,048 tokens per batch

| 64K + MTP, 18 CPU expert blocks | Prefill tok/s | Deep task s | Server peak MiB |
|---|---:|---:|---:|
| 2,048 batch and microbatch, repeat | 2,066 | 30.17 | 14,759 |
| 2,560 | 2,144 | 29.79 | 15,087 |
| 3,072 | Guard stopped the server | — | 15,257 |

The 2,560 run saved 0.38 seconds and left only 113 MiB below the server guard threshold. Keep both sizes at 2,048. In earlier 64K runs without MTP, memory mapping all weights with 512-token batches took 99.00 seconds. Loading the CPU experts in RAM and raising both batches to 2,048 reduced that to 33.57 seconds. Both settings changed between those runs.

## Default parameters

The [launcher](start-qwen4.sh) calculates placement before starting the server. Setting `MTP=0` removes the draft flags and reduces the number of CPU expert blocks by two. An explicit `CPU_MOE_LAYERS` overrides the final count.

| Setting | Default and purpose |
|---|---|
| Build | [Release, -O3, gfx1201, native CPU, HIP graphs](build.sh). Vulkan disabled. |
| Model | IQ4_XS, no vision projector, offline operation, local UI. The old second shard uses `--ple`. |
| GPU | `--device ROCm0 --fit off -ngl 99 --n-cpu-moe 18`. Keep attention and shared experts on the GPU. The routed experts from the first 18 of 40 main blocks use host memory. |
| Loading | `--load-mode none --lazy-mode on -ot per_layer_token_embd=CPU`. This build maps the 10.73 GiB embedding table on demand and keeps 7,821 MiB of weights in ROCm host memory. |
| Context | `-c 65536 -np 1 -ctk f16 -ctv f16 -fa auto`. FP16 caches, one slot. Automatic selection disabled the unsupported Flash Attention operation over K/V rows. |
| Batching | `-b 2048 -ub 2048 -t 6 -tb 6`. `UBATCH` follows `BATCH` unless overridden. |
| MTP | `--spec-type draft-mtp --spec-draft-n-max 2`. The main GGUF contains the head. |
| Prompt history | `--cache-ram 0 --no-cache-idle-slots --ctx-checkpoints 4`. Disable the extra host prompt cache while retaining four context checkpoints. |
| Sampling | `--min-p 0`. The coding trial sets its own temperature. |
| Local endpoint | `--host 127.0.0.1 --port 18081 --cors-origins localhost --alias qwen4-35b`. |

## Memory guard

The [monitor](memory_guard.py) samples every 100 ms. It requests shutdown if the server exceeds **15,200 MiB**, total free VRAM drops below **256 MiB**, or available system RAM drops below **384 MiB**. It uses DRM resident memory per client and falls back to the increase in card use when process counters are unavailable. This is a sampled safeguard. A spike can cross the threshold before shutdown.

The first 64K MTP run peaked at 15,455 MiB across the whole GPU, leaving 849 MiB free. Available RAM reached a minimum of 3,018 MiB. System swap usage rose by 416 MiB. A larger desktop workload can change those margins. GTT measures GPU-accessible system memory and has different accounting from Windows shared GPU memory.

## Restore verification

We cloned a local Git bundle, built b13414 in a separate directory on the same system and reused the verified source, UI archive and GGUFs. Both shards used their standard IQ4_XS filenames. The benchmark passed with 14,761 MiB of server VRAM. Total card use reached 15,905 MiB, leaving **399 MiB free**. Check desktop use before launching with `python3 -B ~/llms/llamacpp/memory_guard.py --check`.

The first build also fetched an embedded UI. After disabling that download, we repeated setup with `--offline` and ran the launcher without overrides. The browser page, API, 65,536-token context and coding trial passed. The long edit processed 53,192 new tokens at 1,935 tok/s, generated 66 tokens at 49.5 tok/s and accepted 43 of 44 draft tokens. The deep task took 32.70 seconds. This test used the installed ROCm packages and cached model files.

## Repeat a comparison

With port 18081 free, run these from `~/llms`. The benchmark takes a label, context and **final** CPU expert count. It enables MTP only when given `--mtp`, independently of the interactive launcher default.

```bash
python3 -B llamacpp/benchmark.py c32 32768 14 --coding
python3 -B llamacpp/benchmark.py c48 49152 15 --coding
python3 -B llamacpp/benchmark.py c48-mtp 49152 17 --mtp --coding
python3 -B llamacpp/benchmark.py c64 65536 16 --coding
python3 -B llamacpp/benchmark.py c64-mtp 65536 18 --mtp --coding
```

Keep desktop load consistent and repeat a profile before drawing conclusions. In the [CSV](rx9070-2026-12-17.csv), empty cells indicate unavailable counters or a stopped trial. Swap growth is peak system swap usage minus the starting value. `extra_fixed_runs` counts additional prompts sent before the coding fixture. Per-run JSON and server logs stay under the installation directory.
