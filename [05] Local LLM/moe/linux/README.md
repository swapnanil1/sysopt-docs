# Qwen4 on Linux with ROCm

[Model and weights](../README.md) · [Shared Linux setup](../../linux/README.md) · [Windows results](../windows/tuning.md)

Use this path to compare Qwen4-35B-A3B under i3 with the Windows ROCm run. It uses the same GGUF, llama.cpp source tag, and synthetic coding tasks. The Linux RX 9070 context limit and throughput still need to be measured.

## 1. Build the runtime

On CachyOS or Arch, install the dependencies in the [Linux ROCm build guide](../../linux/02-build-rocm.md#1-install-the-dependencies-you-need). Run the blocks below in Bash from the root of the `sysopt-docs` checkout. The RX 9070 target is `gfx1201`.

```bash
LLM_DOCS="$PWD/[05] Local LLM"
mkdir -p "$HOME/llm"
git clone --depth 1 --branch b12973 https://github.com/ggml-org/llama.cpp.git "$HOME/llm/src-qwen4"
SRC="$HOME/llm/src-qwen4" GPU=gfx1201 JOBS=2 bash "$LLM_DOCS/linux/scripts/build-rocm.sh"
```

Reuse `~/llm/src-qwen4` on later builds and run the build line again. Confirm that device detection lists the RX 9070 as `ROCm0`. Record the Linux runtime with `/opt/rocm/bin/hipconfig --version` when comparing results. The build uses its own checkout and build directory. [Matching llama.cpp tag](https://github.com/ggml-org/llama.cpp/releases/tag/b12973)

## 2. Put the model in place and start

Copy or download [both UD-IQ3_XXS GGUF shards](../README.md#download-the-two-gguf-shards) into `~/llm/models/Qwen4`, keeping their filenames. To use both files from an existing mounted SSD, set `MODEL_DIR` to that folder when launching. Stop any other instance using the RX 9070 before collecting the baseline.

```bash
LLM_DOCS="$PWD/[05] Local LLM"
bash "$LLM_DOCS/moe/linux/start-qwen4.sh"
```

Wait for the model to load. From a second terminal, verify the API:

```bash
curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/v1/models
```

Expect `ok` and model ID `qwen4-35b`. An editor on the same machine can use `http://127.0.0.1:18081/v1`. The launcher starts at 4,096 tokens, ten CPU expert layers, and MTP off. Press **Ctrl+C** in its terminal to stop it. Set `LLAMA_SERVER` if using a different Qwen4-capable binary or `DEVICE` if the RX 9070 has a different ROCm ID.

## 3. Measure and raise context

Install Python if `python3 --version` is unavailable (`sudo pacman -S --needed python` on Arch or CachyOS). Start with i3 idle and record which editor, browser, and compositor processes are open. Keep those conditions consistent across runs. In a second Bash terminal at the repo root, save the first result:

```bash
LLM_DOCS="$PWD/[05] Local LLM"
mkdir -p "$HOME/llm/trials"
python3 -B "$LLM_DOCS/moe/coding_trial.py" --context 4096 > "$HOME/llm/trials/i3-4096.json"
```

The trial checks a file read, an exact edit, and a test call. In the JSON, the deep `replace_text` turn shows the long prompt size and its `prompt_per_second` and `predicted_per_second` rates. To test the next context, stop the launcher, restart it with `CONTEXT=8192` before `bash`, then run the trial with `--context 8192` and a new output filename. Repeat at `16384`, `32768`, `49152`, and `65536` while results remain usable. The trial rejects a mismatch with the live context and gives each request 120 seconds.

Take memory snapshots before starting the server and after the long workload:

```bash
free -m
for device in /sys/class/drm/card[0-9]*/device; do
    [[ -r "$device/mem_info_vram_used" ]] || continue
    awk '{printf "%s %.0f MiB\n", FILENAME, $1 / 1048576}' \
        "$device/mem_info_vram_used" "$device/mem_info_gtt_used"
done
```

Use the RX 9070 readings. Linux GTT accounts for GPU-accessible system memory. Compare its growth across Linux runs and check swap activity with `vmstat 1` if latency rises. The Windows shared GPU number uses different accounting. [AMDGPU memory counters](https://kernel.org/doc/html/latest/gpu/amdgpu/driver-misc.html)

After an allocation failure, timeout, or unreliable tool sequence, restart with the last passing context and verify it again. Once context is stable, vary `CPU_MOE_LAYERS` or test `--spec-type draft-mtp --spec-draft-n-max 2` as a launcher argument in separate runs. When comparing Windows and Linux speed, use the same context and workload size.
