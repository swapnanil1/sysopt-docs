# Windows Qwen4 tuning and measurements

[Windows install](README.md) · [Model and weights](../README.md) · [Linux comparison](../linux/README.md)

## Repeat a trial

Copy your working `start-qwen4.cmd` before editing it. Start the server at the context you want to test and run the [shared coding trial](../coding_trial.py) from the repo root. Replace `4096` with the active context:

```powershell
python -B '.\[05] Local LLM\moe\coding_trial.py' --context 4096
```

The script runs a short and a deep read/edit/test sequence with a 120-second limit per request. Compare prompt and generation rates in its JSON and record shared GPU memory in Task Manager after the deep trial. Vary one setting per restart. If a profile fails or exceeds your memory limit, restore the working launcher and restart. The reference runs used 1 GiB of shared GPU memory as their cutoff for daily use.

## RX 9070 trial results

On December 4, 2026, the RX 9070 with 16 GB VRAM and 16 GB system RAM ran the Windows ROCm 10.2 build at commit `59b7165`. The first sweep measured ten CPU expert layers with MTP off.

| Context | Deep prompt | Total time for deep task | Shared GPU memory after task |
|---|---:|---:|---:|
| 4K | 3,243 tokens | 10.4 s | 208 MiB |
| 8K | 6,610 tokens | 15.6 s | 213 MiB |
| 16K | 13,307 tokens | 26.8 s | 214 MiB |
| 32K | 26,738 tokens | 49.2 s | 216 MiB |
| 64K | 53,637 tokens | 119.9 s | 1,496 MiB |
| 128K | Deep prompt processing timed out | 120 s request limit | — |

At 32K, eight CPU expert layers took 83.7 seconds for the same deep workload, and ten layers with MTP depth two took 92.9 seconds. At 64K, eight CPU expert layers improved the deep trial to 105.4 seconds with 1,510 MiB of shared GPU memory. Each row is one run. The deep task grows with context, and the memory readings are snapshots after the task.

The follow-up tested 40K and 48K with the same expert placement and MTP setting. After switching VS Code and Helium to software rendering, **48K (49,152 tokens)** passed below the 1 GiB shared GPU memory cutoff and became the active profile on the reference machine. The 40K configuration is the rollback point.

| Context | Editor and browser rendering | Deep prompt | Deep task time | Shared GPU memory |
|---|---|---:|---:|---:|
| 40K | Before the change | 33,472 tokens | 62.8 s | 217 MiB |
| 48K | Before the change | 40,206 tokens | 89.7 s | 1,174 MiB |
| 48K | Software rendering | 40,206 tokens | 74.7 s | 569 MiB |

The 48K comparison repeats the same workload. These two runs measure the combined desktop settings change.
