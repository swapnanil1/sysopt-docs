# Qwen4-35B-A3B model files

[Local LLM overview](../README.md) · [Qwen model card](https://huggingface.co/Qwen/Qwen4-35B-A3B) · [Unsloth guide](https://unsloth.ai/docs/models/qwen4)

About three billion parameters activate per token. All expert weights and the separate n-gram embedding table still need to be accessible. Keep both shards on an SSD.

| System | Tested setup | Results |
|---|---|---|
| [Linux with ROCm](linux/README.md) | IQ4_XS, b13414, 64K with MTP by default | [RX 9070 Linux trials](linux/tuning.md) |
| [Windows with ROCm](windows/README.md) | IQ3_XXS, b12973, 4K initial launch, 48K tuned | [RX 9070 Windows trials](windows/tuning.md) |

## Linux IQ4_XS

The [Linux installer](linux/setup.sh) downloads both [pinned Unsloth shards](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-IQ4_XS) into `~/llms/models/Qwen4/` and checks their SHA-256 hashes. You can restore these files before setup to avoid downloading them.

| Filename | Size | Contents |
|---|---:|---|
| `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` | 20.52 GB | Weights with updated MTP head |
| `Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf` | 11.52 GB | IQ4_NL n-gram table |

The Windows **second** shard below has the same SHA-256 as the Linux second shard. If it is already present, the installer verifies it and the launcher passes its original filename with `--ple`. Only the IQ4_XS first shard needs downloading in that case. No renaming, copying or separate MTP file is necessary.

## Download the two GGUF shards

For the [Windows installer](windows/README.md), use [Unsloth UD-IQ3_XXS](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ3_XXS). Keep the original filenames together in `C:\llm\models\Qwen4` and open the first file.

| Filename | Size | Contents |
|---|---:|---|
| `Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf` | 17.2 GB | Windows reference weights |
| `Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf` | 11.52 GB | Same IQ4_NL n-gram table |
