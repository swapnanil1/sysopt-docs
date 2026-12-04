#!/usr/bin/env bash
set -euo pipefail

server=${LLAMA_SERVER:-"$HOME/llm/src-qwen4/build-rocm/bin/llama-server"}
model_dir=${MODEL_DIR:-"$HOME/llm/models/Qwen4"}
model_name=Qwen4-35B-A3B-UD-IQ3_XXS
context=${CONTEXT:-4096}
cpu_moe_layers=${CPU_MOE_LAYERS:-10}
device=${DEVICE:-ROCm0}

if [[ ! -x "$server" ]]; then
    printf 'Build llama-server first or set LLAMA_SERVER. Expected %s\n' "$server" >&2
    exit 1
fi

for part in 00001 00002; do
    shard="$model_dir/$model_name-$part-of-00002.gguf"
    if [[ ! -s "$shard" ]]; then
        printf 'Missing or empty Qwen4 GGUF shard at %s\n' "$shard" >&2
        exit 1
    fi
done

exec "$server" -m "$model_dir/$model_name-00001-of-00002.gguf" \
    --device "$device" --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU \
    --fit off -ngl 99 --n-cpu-moe "$cpu_moe_layers" -c "$context" -np 1 -b 512 -ub 256 \
    --alias qwen4-35b --host 127.0.0.1 --port 18081 "$@"
