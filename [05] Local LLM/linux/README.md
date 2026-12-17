# Linux ROCm and local models

[Local LLM overview](../README.md)

- [Qwen4-35B-A3B fresh install](../moe/linux/README.md) includes the pinned ROCm build, IQ4_XS weights and a local 64K + MTP launcher. See the [measured profiles](../moe/linux/tuning.md).
- [Swift / Qwen3.8-27B](01-setup.md) uses the packaged or source-built server. [Launch and tune Swift](03-launch-and-tuning.md) for the 64K context profile, the optional systemd unit, and Sway shortcuts.
- [Build llama.cpp with ROCm](02-build-rocm.md) on CachyOS or Arch.

Optional workflows include [system tuning](04-system-tuning.md), [local image generation](05-image-generation.md), and [trusted-LAN editor access](../common/05-network-access.md).
