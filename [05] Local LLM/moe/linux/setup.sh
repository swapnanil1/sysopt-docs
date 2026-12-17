#!/usr/bin/env bash
# User-space install for Arch/CachyOS. See README.md for the pacman command.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
base=${LLMS_ROOT:-"$HOME/llms"}
[[ $base = /* ]] || { echo 'LLMS_ROOT must be an absolute path.' >&2; exit 2; }
runtime="$base/llamacpp"
models="$base/models/Qwen4"
tag=b13414
commit=ce8635e3eeda898d63529232e5c8da116b92b875
revision=3260a77d6f04ad2a5b227b1915b6a1d148140fad
hf="https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/$revision/UD-IQ4_XS"
repo=https://github.com/ggml-org/llama.cpp
offline=0

die() { printf '%s\n' "$*" >&2; exit 1; }
if [[ ${1:-} == --offline ]]; then offline=1; shift; fi
(( $# == 0 )) || die 'Usage: bash setup.sh [--offline]'

verify() {
    printf 'Checking %s\n' "$1"
    local actual
    actual=$(sha256sum < "$1")
    [[ ${actual%% *} == "$2" ]] || die "Wrong SHA-256 for $1. Move it aside and rerun setup."
}

fetch() {
    local url=$1 file=$2 digest=$3 size=$4
    if [[ -f $file ]]; then
        verify "$file" "$digest"
        return
    fi
    (( ! offline )) || die "Offline setup needs $file"
    if [[ ! -f $file.part || $(stat -c %s "$file.part") != "$size" ]]; then
        printf 'Downloading %s\n' "$file"
        curl --fail --location --retry 4 --continue-at - --output "$file.part" "$url"
    fi
    verify "$file.part" "$digest"
    mv -- "$file.part" "$file"
}

for tool in git curl cmake ninja gcc g++ python3 tar gzip sha256sum cmp; do
    command -v "$tool" >/dev/null || die "Missing $tool. Install the packages in README.md first."
done
for tool in /opt/rocm/bin/{hipconfig,rocm_agent_enumerator} /opt/rocm/lib/llvm/bin/clang++; do
    [[ -x $tool ]] || die "Missing $tool. Check the ROCm packages."
done
kfd=
render=
for device in /dev/kfd /dev/dri/renderD*; do
    [[ -r $device && -w $device ]] || continue
    if [[ $device == /dev/kfd ]]; then kfd=yes; else render=yes; fi
done
[[ $kfd && $render ]] || die 'Check read/write access to /dev/kfd and an AMD render node.'
mkdir -p "$runtime"/{tmp,cache,logs,benchmarks,ui} "$models"
cd "$runtime"
export TMPDIR="$runtime/tmp" XDG_CACHE_HOME="$runtime/cache"
targets=$(/opt/rocm/bin/rocm_agent_enumerator)
grep -qx gfx1201 <<< "$targets" || die "Expected gfx1201. ROCm reported: $targets"
python3 -B "$here/memory_guard.py" --check

if [[ ! -e src ]]; then
    (( ! offline )) || die "Offline setup needs $runtime/src"
    git clone --branch "$tag" --depth 1 "$repo.git" src
fi
[[ -d src/.git && $(git -C src rev-parse HEAD) == "$commit" ]] ||
    die "Expected llama.cpp $tag at $runtime/src. Existing checkout left alone."
git -C src diff --quiet HEAD -- || die 'Local source edits found. Check src before rebuilding.'

archive="cache/llama-$tag-ui.tar.gz"
fetch "$repo/releases/download/$tag/llama-$tag-ui.tar.gz" "$archive" \
    59c9f965b4f0939c4a6be29c0868e1d793b87b7e64d04b2f8eb5f00e312c665b 2776701
tar -xzf "$archive" -C ui
[[ -s ui/llama-$tag/index.html ]] || die 'The browser UI is missing index.html.'

# Back up changed local helpers on an upgrade. The installed trial is self-contained.
for path in "$here"/{build.sh,start-qwen4.sh,benchmark.py,memory_guard.py} "$here/../coding_trial.py"; do
    name=${path##*/}
    if ! cmp -s "$path" "$name"; then
        mode=644
        if [[ $name == *.sh ]]; then mode=755; fi
        install --backup=numbered -m "$mode" "$path" "$name"
    elif [[ $name == *.sh && ! -x $name ]]; then
        chmod u+x "$name"
    fi
done

bash ./build.sh 2>&1 | tee logs/build-qwen4.log
server=build-gfx1201/bin/llama-server
"$server" --version
devices=$("$server" --list-devices 2>&1)
printf '%s\n' "$devices"
grep -q 'ROCm0:.*RX 9070' <<< "$devices" || die 'Expected the RX 9070 on ROCm0. Check the device list.'

main=Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf
table=Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf
legacy=Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf
fetch "$hf/$main" "$models/$main" \
    9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832 20516282464
dest=$table
if [[ ! -f $models/$table && -f $models/$legacy ]]; then dest=$legacy; fi
fetch "$hf/$table" "$models/$dest" \
    419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4 11520258240
printf 'Ready. Start with %q\n' "$runtime/start-qwen4.sh"
