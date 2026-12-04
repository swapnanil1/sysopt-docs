# Dense models

[Local LLM overview](../README.md)

The reference model is **Swift 1.5 on Qwen3.8-27B**, using the **GSQ-RCO IQ3_S** GGUF with its MTP head. The October 2026 Windows results are kept as a benchmark reference. The Linux Swift guide remains the setup for the existing editor and two-model workflow. [Swift weights](https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-27B-GSQ-RCO-GGUF)

- [Model and quantization choice, context, and speculation](02-model-choice-and-speculation.md)
- [Reference measurements and hardware assumptions](01-reality-check.md)
- [Linux launch and tuning](../linux/03-launch-and-tuning.md)

Use a single server slot and compare prefill, decode, and peak GPU memory separately. Record the quant and whether it contains the MTP head, the task, the prompt length, and the depth at which you measured. The historical Windows launcher used 32K context and the Linux Swift example uses 64K. Both budgets describe the configurations documented in those guides.
