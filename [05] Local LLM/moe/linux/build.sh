#!/usr/bin/env bash
set -euo pipefail
cd -- "${1:?Pass the directory containing src}"
export TMPDIR="$PWD/tmp" XDG_CACHE_HOME="$PWD/cache"
mkdir -p tmp cache logs
export ROCM_PATH=/opt/rocm
export HIP_PATH="$ROCM_PATH"
export HIPCXX="$ROCM_PATH/lib/llvm/bin/clang++"
tag=${2:-b13368}
got=$(git -C src describe --tags --exact-match)
[[ "$got" == "$tag" ]] || { echo "Unexpected llama.cpp release, got $got" >&2; exit 1; }
# Serve the verified release archive with --path. Skip CMake's separate UI download.
cmake -S src -B build-gfx1201 -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_BUILD_RPATH_USE_ORIGIN=ON -DCMAKE_HIP_ARCHITECTURES=gfx1201 \
    -DCMAKE_HIP_FLAGS="--rocm-path=$ROCM_PATH --hip-path=$HIP_PATH" \
    -DCMAKE_HIP_FLAGS_RELEASE="-O3 -DNDEBUG" \
    -DGGML_HIP=ON -DGPU_TARGETS=gfx1201 -DGGML_HIP_GRAPHS=ON \
    -DGGML_NATIVE=ON -DGGML_VULKAN=OFF -DLLAMA_BUILD_NUMBER="${tag#b}" \
    -DLLAMA_BUILD_SERVER=ON -DLLAMA_BUILD_TOOLS=ON \
    -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF \
    -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_APP=OFF
nice -n 8 cmake --build build-gfx1201 --target llama-server --parallel "${JOBS:-6}"
