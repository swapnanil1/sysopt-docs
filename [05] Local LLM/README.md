# Local LLM: server and clients

| Model | Weights and measurements | Setup |
|---|---|---|
| Qwen4-35B-A3B MoE | [Model and GGUF shards](moe/README.md) | [Linux fresh install, 64K + MTP](moe/linux/README.md) · [RX 9070 results](moe/linux/tuning.md) · [Windows ROCm](moe/windows/README.md) |
| Swift 1.5 / Qwen3.8-27B dense | [Dense model and benchmark reference](dense/README.md) | [Linux Swift server](linux/README.md) |

The Swift server can serve a trusted LAN. The Qwen4 launchers bind to loopback for editors on the same machine.

## Service addresses

Replace `SERVER-IP` with the server's LAN address. `0.0.0.0` is a bind address, not a client destination. Loopback URLs in diagnostic commands refer to tests on the server itself and do not change its LAN binding.

| Service / client field | Linux Swift server | Local Qwen4 server |
|---|---|---|
| Model browser UI | `http://SERVER-IP:18080` | `http://127.0.0.1:18081` |
| Code model request URL | `http://SERVER-IP:18080/v1/chat/completions` | `http://127.0.0.1:18081/v1/chat/completions` |
| OpenAI-compatible base URL | `http://SERVER-IP:18080/v1` | `http://127.0.0.1:18081/v1` |
| Model ID | `swift-qwen` | `qwen4-35b` |
| Zed `api_url` | `http://SERVER-IP:18080` | `http://127.0.0.1:18081` |
| Search browser UI / MCP `SEARXNG_URL` | `http://SERVER-IP:8888` | See [search setup](common/06-search-server.md) |

Use `local` if an editor requires an API-key placeholder. The model and search services start and stop independently.

## Clients and search

- [Network checks](common/05-network-access.md)
- [Code OSS](common/04-code-oss-setup.md) and [Zed](common/03-zed-setup.md)
- [OpenCode with a local Swift worker](common/08-two-model-coding.md) and [Swift agent profiles](common/07-swift-agents.md)
- [Optional SearXNG server](common/06-search-server.md)
