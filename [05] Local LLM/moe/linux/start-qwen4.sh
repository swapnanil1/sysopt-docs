#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$root/setup.sh" ]]; then root="${LLMS_ROOT:-$HOME/llms}/llamacpp"; fi
model_dir="${MODEL_DIR:-$root/../models/Qwen4}"
main="$model_dir/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
table="$model_dir/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf"
extra=()
# llama.cpp finds the normal second shard by name. Supply the legacy name explicitly.
legacy="$model_dir/Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf"
if [[ ! -f $table && -f $legacy ]]; then
    table=$legacy
    extra=(--ple "$table")
fi
server="${LLAMA_SERVER:-$root/build-gfx1201/bin/llama-server}"
for file in "$main" "$table" "$server" "$root/ui/llama-b13414/index.html"; do
    if [[ ! -s "$file" ]]; then
        printf 'Missing %s\n' "$file" >&2
        exit 1
    fi
done
export TMPDIR="$root/tmp" XDG_CACHE_HOME="$root/cache" LLAMA_CACHE="$root/cache/llama"
mkdir -p "$TMPDIR" "$LLAMA_CACHE"
context=${CONTEXT:-65536}
case "$context" in
    32768) cpu_layers=15 ;;
    49152) cpu_layers=16 ;;
    65536) cpu_layers=17 ;;
    *) cpu_layers=17 ;;
esac
# Keep shorter contexts and the historical benchmark on the smaller microbatch.
profile=${QWEN_PROFILE:-}
if [[ -z $profile ]]; then
    profile=balanced
    if [[ $context == 65536 && ${MTP:-1} == 1 && ${QWEN_BENCHMARK:-0} != 1 ]]; then
        profile=performance
    fi
fi
batch=${BATCH:-2048}
if [[ ! $batch =~ ^[1-9][0-9]*$ ]]; then
    echo "BATCH must be a positive integer" >&2
    exit 2
fi
case $profile in
    performance) cpu_layers=$((cpu_layers - 1)); depth=3; ubatch=$batch ;;
    wide) depth=3; ubatch=$batch ;;
    balanced) depth=2; ubatch=$((batch < 1536 ? batch : 1536)) ;;
    *) echo "Choose QWEN_PROFILE=performance, wide or balanced" >&2; exit 2 ;;
esac
ubatch=${UBATCH:-$ubatch}
spec=()
if [[ ${MTP:-1} == 1 ]]; then
    depth=${MTP_DEPTH:-$depth}
    if [[ ! $depth =~ ^[1-3]$ ]]; then
        echo "MTP_DEPTH must be 1, 2 or 3" >&2
        exit 2
    fi
    cpu_layers=$((cpu_layers + 2))
    spec=(--spec-type draft-mtp --spec-draft-n-max "$depth")
fi
# The benchmark runs the same monitor itself to record peaks in JSON.
guard=(python3 -B "$root/memory_guard.py")
if [[ ${QWEN_BENCHMARK:-0} == 1 ]]; then
    guard=()
fi
exec "${guard[@]}" "$server" -m "$main" "${extra[@]}" --no-mmproj --offline \
    --path "$root/ui/llama-b13414" --host 127.0.0.1 --port 18081 --cors-origins localhost --alias qwen4-35b \
    --device "${DEVICE:-ROCm0}" --load-mode "${LOAD_MODE:-none}" --lazy-mode on -ot per_layer_token_embd=CPU \
    --fit off -ngl 99 --n-cpu-moe "${CPU_MOE_LAYERS:-$cpu_layers}" -np 1 \
    -c "$context" -b "$batch" -ub "$ubatch" --min-p 0 \
    -t "${THREADS:-6}" -tb "${BATCH_THREADS:-6}" -fa auto \
    -ctk "${KV:-f16}" -ctv "${KV:-f16}" --cache-ram 0 --no-cache-idle-slots --ctx-checkpoints 2 \
    "${spec[@]}" "$@"
