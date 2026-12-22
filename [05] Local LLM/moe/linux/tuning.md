# RX 9070 Linux results and launch parameters

[Fresh install](README.md) · [Balanced runs (CSV)](rx9070-2026-12-18.csv) · [Earlier runs (CSV)](rx9070-2026-12-17.csv) · [Windows IQ3 results](../windows/tuning.md)

On December 17, 2026 the test system ran Arch Linux with a CachyOS kernel, i3/Xorg, ROCm 10.2, an RX 9070 with 16,304 MiB usable VRAM, a Ryzen 5 3600, 16 GB system RAM, zram and NVMe storage. The weights were Unsloth UD-IQ4_XS with the updated MTP head. llama.cpp was b13414, commit `ce8635e3eeda898d63529232e5c8da116b92b875`.

The [current defaults](#default-parameters) use MTP depth 3. The measurements below predate that change.

## Balanced profile measured December 18

The balanced profile uses 65,536 tokens, MTP depth 2, FP16 and a 2,048-token batch. Moving one more block of routed experts to the CPU shifted 416 MiB of weights from VRAM to host RAM. Reducing the microbatch to 1,536 cut the reported ROCm compute buffer from 668 to 561 MiB.

| 64K + MTP | CPU blocks | Microbatch | Prefill tok/s | Decode tok/s | Deep task s | Peak server MiB |
|---|---:|---:|---:|---:|---:|---:|
| December 17 reference | 18 | 2,048 | 2,083 | 37.1 | 30.34 | 14,762 |
| Balanced benchmark | 19 | 1,536 | 1,677 | 50.5 | 36.62 | 14,222 |
| Balanced launcher without overrides | 19 | 1,536 | 1,635 | 51.8 | 38.42 | 14,221 |

Both balanced runs passed the same synthetic coding checks. Each long edit processed 53,192 new tokens, generated 66 and accepted 43 of 44 draft tokens. Peak server VRAM fell by about 540 MiB. The first balanced run left 1,219 MiB of VRAM free at peak card usage and at least 2,434 MiB of available RAM. Prefill slowed and the deep task took longer. Decode varies across runs.

The tests did not reproduce the fullscreen video workload. The guard can react late during heavy memory pressure. Stop the server with **Ctrl+C** before starting GPU-heavy work if memory is tight.

## December 17 coding trials with the previous settings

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

## Earlier batch comparisons

| 64K + MTP, 18 CPU expert blocks | Prefill tok/s | Deep task s | Server peak MiB |
|---|---:|---:|---:|
| 2,048 batch and microbatch, repeat | 2,066 | 30.17 | 14,759 |
| 2,560 | 2,144 | 29.79 | 15,087 |
| 3,072 | Guard stopped the server | — | 15,257 |

The 2,560 run saved 0.38 seconds and left only 113 MiB below the former 15,200 MiB guard threshold. Both larger batches exceeded the current 15,000 MiB server limit. In earlier 64K runs without MTP, memory mapping all weights with 512-token batches took 99.00 seconds. Loading the CPU experts in RAM and raising both batches to 2,048 reduced that to 33.57 seconds. Both settings changed between those runs.

## Default parameters

The [launcher](start-qwen4.sh) calculates placement before starting the server. With no profile override, `MTP=0` disables drafting and selects 17 CPU blocks at 64K. Shorter contexts use the balanced profile by default. An explicit `CPU_MOE_LAYERS` overrides the final count.

| Setting | Default and purpose |
|---|---|
| Build | [Release, -O3, gfx1201, native CPU, HIP graphs](build.sh). Vulkan disabled. |
| Model | IQ4_XS, no vision projector, offline operation, local UI. The old second shard uses `--ple`. |
| GPU | `--device ROCm0 --fit off -ngl 99 --n-cpu-moe 18`. Keep attention and shared experts on the GPU. The routed experts from the first 18 of 40 main blocks use host memory. |
| Loading | `--load-mode none --lazy-mode on -ot per_layer_token_embd=CPU`. This build maps the 10.73 GiB embedding table on demand. |
| Context | `-c 65536 -np 1 -ctk f16 -ctv f16 -fa auto`. FP16 caches, one slot. Automatic selection disabled the unsupported Flash Attention operation over K/V rows. |
| Batching | `-b 2048 -ub 2048 -t 6 -tb 6`. `UBATCH` follows `BATCH` on performance and wide. Balanced caps the default at 1,536. |
| MTP | `--spec-type draft-mtp --spec-draft-n-max 3`. The main GGUF contains the head. |
| Prompt history | `--cache-ram 0 --no-cache-idle-slots --ctx-checkpoints 2`. Keep up to two checkpoints per slot with the extra host prompt cache disabled. The December 18 benchmarks used four. |
| Sampling | `--min-p 0`. The coding trial sets its own temperature. |
| Local endpoint | `--host 127.0.0.1 --port 18081 --cors-origins localhost --alias qwen4-35b`. |

## Memory guard

The [monitor](memory_guard.py) samples every 100 ms. It requests shutdown on the first sample above **15,000 MiB** of server VRAM, below **1,024 MiB** of available system RAM or below **384 MiB** of free VRAM across the card. It warns once per dip below **640 MiB** and requests shutdown after **four continuous seconds** below **512 MiB**. Available system RAM below **1,280 MiB** triggers shutdown after **two continuous seconds**. Each timer resets independently upon recovery to its threshold. These thresholds replace the immediate 768 MiB VRAM and 1,536 MiB RAM cutoffs used for the balanced benchmarks. Restart the launcher to load a changed guard. It uses DRM resident memory per client and falls back to the increase in card use when process counters are unavailable. This is a sampled safeguard. A spike can cross the threshold before shutdown.

The previous 18-block 64K MTP run peaked at 15,455 MiB across the whole GPU, leaving 849 MiB free. Available RAM reached a minimum of 3,018 MiB. System swap usage rose by 416 MiB. A larger desktop workload can change those margins. GTT measures GPU-accessible system memory and has different accounting from Windows shared GPU memory.

## December 17 restore verification with the previous settings

We cloned a local Git bundle, built b13414 in a separate directory on the same system and reused the verified source, UI archive and GGUFs. Both shards used their standard IQ4_XS filenames. The benchmark passed with 14,761 MiB of server VRAM. Total card use reached 15,905 MiB, leaving **399 MiB free**. Check desktop use before launching with `python3 -B ~/llms/llamacpp/memory_guard.py --check`.

The first build also fetched an embedded UI. After disabling that download, we repeated setup with `--offline` and ran the launcher without overrides. The browser page, API, 65,536-token context and coding trial passed. The long edit processed 53,192 new tokens at 1,935 tok/s, generated 66 tokens at 49.5 tok/s and accepted 43 of 44 draft tokens. The deep task took 32.70 seconds. This test used the installed ROCm packages and cached model files.

## Run the balanced profiles

Only the 64K MTP preset was re-benchmarked with the balanced settings. The other commands use the revised placement rules.

With port 18081 free, run these from `~/llms`. The benchmark takes a label, context and **final** CPU expert count. It enables MTP only when given `--mtp`, independently of the interactive launcher default. The runner defaults to balanced. Use the [daily test command](README.md#4-test-the-installation) for depth 3 and the larger microbatch.

```bash
python3 -B llamacpp/benchmark.py c32 32768 15 --coding
python3 -B llamacpp/benchmark.py c48 49152 16 --coding
python3 -B llamacpp/benchmark.py c48-mtp 49152 18 --mtp --coding
python3 -B llamacpp/benchmark.py c64 65536 17 --coding
python3 -B llamacpp/benchmark.py c64-mtp 65536 19 --mtp --coding
```

Keep desktop load consistent and repeat a profile before drawing conclusions. In the CSV files, empty cells indicate unavailable counters or a stopped trial. Swap growth is peak system swap usage minus the starting value. `extra_fixed_runs` counts additional prompts sent before the coding fixture. Per-run JSON and server logs stay under the installation directory.
