# Mixture-of-experts models

[Local LLM overview](../README.md)

The reference model is **Qwen4-35B-A3B**. Its routed experts activate about 3 billion parameters per token. The build still needs to access all expert weights and the separate n-gram embedding table. Start with **Unsloth `UD-IQ3_XXS`** on the 16 GB RX 9070. [Qwen model card](https://huggingface.co/Qwen/Qwen4-35B-A3B) · [Unsloth local guide](https://unsloth.ai/docs/models/qwen4)

## Download the two GGUF shards

| Part | Size | Contents |
|---|---:|---|
| `Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf` | 17.2 GB | Main model weights |
| `Qwen4-35B-A3B-UD-IQ3_XXS-00002-of-00002.gguf` | 11.5 GB | N-gram embedding table |

Keep the names and place both files in the same folder on an SSD. Open the first file in llama.cpp. The launchers use `C:\llm\models\Qwen4` on Windows and `~/llm/models/Qwen4` on Linux. [Download shards](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ3_XXS)

## Launch and tune

- [Windows ROCm install](windows/README.md) and [measured Windows profiles](windows/tuning.md).
- [Linux ROCm launch and i3 trials](linux/README.md).
