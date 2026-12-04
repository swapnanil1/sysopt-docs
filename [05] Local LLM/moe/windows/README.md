# Install Qwen4 on Windows with ROCm 10.2

[Local LLM overview](../../README.md) · [Model and weights](../README.md) · [Windows tuning and results](tuning.md)

Follow the steps in order for a fresh Windows install. If Qwen4 is already installed, go to [Start and verify](#4-start-and-verify).

## 1. Check prerequisites

- **Windows 11 and a supported AMD GPU.** The defaults are for an RX 9070 (`gfx1201`), a Ryzen 5 3600 (`znver2`), and 16 GB each of VRAM and system RAM. Check the architecture for your card and install a Windows AMD driver that supports ROCm 10.2. [AMD compatibility matrix](https://rocm.docs.amd.com/en/docs-10.2.0/compatibility/compatibility-matrix.html)
- **Git for Windows.** Install the x64 version, then open a fresh PowerShell window and check that `git --version` works. [Git for Windows](https://git-scm.com/downloads/win)
- **Visual Studio 2022 or Build Tools for Visual Studio 2022.** In Visual Studio Installer, select **Desktop development with C++**, including the **MSVC v143 x64/x86 build tools** and a **Windows SDK**. The script finds this installation and uses its linker with AMD's Clang. [Visual Studio 2022 C++ components](https://learn.microsoft.com/en-us/visualstudio/install/workload-component-id-vs-build-tools?view=vs-2022)
- **SSD space.** Allow about 50 GB for the default install and model. The two model files total 28.7 GB. The installer downloads the ROCm SDK, CMake, Ninja, and the browser assets. [AMD SDK installer guide](https://rocm.docs.amd.com/en/docs-10.2.0/install/rocm.html)

## 2. Put both model files in one folder

Create `C:\llm\models\Qwen4` on your SSD. Download both `.gguf` files from the [Unsloth file list](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/UD-IQ3_XXS) into that folder. Wait for both downloads to finish and keep the original names. The launcher opens `00001-of-00002.gguf`, and llama.cpp reads `00002-of-00002.gguf` from the same directory. [Shard sizes and contents](../README.md#download-the-two-gguf-shards)

## 3. Build and install

If llama.cpp is already running, press **Ctrl+C** in its server console before compiling. Open PowerShell in the `sysopt-docs` folder that contains the top-level `README.md`. In VS Code, open this repository and choose **Terminal → New Terminal**.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File '.\[05] Local LLM\moe\windows\install-rocm.ps1'
```

The execution policy applies to this PowerShell process. If PowerShell reports the script was downloaded and is unsigned, review the [installer script](install-rocm.ps1), then run `Unblock-File -LiteralPath '.\[05] Local LLM\moe\windows\install-rocm.ps1'` on your trusted copy before retrying.

Allow time for the SDK download and first build. A successful run prints the llama.cpp version and lists `ROCm0: AMD Radeon RX 9070` on the reference machine. It compiles the `b12973` Git tag in Release mode, verifies `-O3` and `--offload-arch=gfx1201`, and installs the server, benchmark tool, and browser assets in `C:\llm\llamacpp\bin-rocm`. [llama.cpp b12973](https://github.com/ggml-org/llama.cpp/releases/tag/b12973)

### If your hardware or paths differ

| Setting | Default | When to change it |
|---|---|---|
| `-Root` | `C:\llm\llamacpp` | Install elsewhere or keep a separate test build |
| `-RocmSdk` | `<Root>\toolchain\rocm-10.2.0` | Reuse an extracted 10.2.0 SDK, or supply the SDK for a different GPU family |
| `-BuildTag` | `b12973` | Select a Qwen4-capable release with matching published UI assets. Use a separate root if you already have another checkout |
| `-GpuTarget` | `gfx1201` | Compile for your card's architecture. The automatic SDK download covers `gfx1200` and `gfx1201` |
| `-CpuTarget` | `znver2` | Set the Clang `-march` for an AVX2-capable CPU. `x86-64-v3` is the generic AVX2-class option |
| `-Jobs` | `3` | Reduce if compilation exhausts system memory |
| `-ModelPath` | First `UD-IQ3_XXS` shard under `C:\llm\models\Qwen4` | Pass the full path to `00001-of-00002.gguf` if you saved the model elsewhere |

Add parameters at the end of the install command. For example, use `-Jobs 2` if the compiler runs out of system RAM. To reuse a downloaded SDK, give `-RocmSdk` the extracted folder containing `.info\version` and `lib\llvm\bin\clang++.exe`. If the installer reports that `rc.exe` is missing, open Visual Studio Installer and add a Windows SDK to the C++ workload.

## 4. Start and verify

Run the installed launcher in PowerShell. If you used another `-Root`, use that folder in place of `C:\llm\llamacpp`.

```powershell
& 'C:\llm\llamacpp\bin-rocm\start-qwen4.cmd'
```

Keep the server console open. Wait until it prints `model loaded` and `listening on http://127.0.0.1:18081`. Open [local chat](http://127.0.0.1:18081/) and try `What is 2 + 2? Reply with just the number.`

If the page is still loading, check the server from a second PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:18081/health
(Invoke-RestMethod http://127.0.0.1:18081/v1/models).data | Select-Object -ExpandProperty id
```

Expect health status `ok` and model ID `qwen4-35b`. HTTP 503 during startup means the model is loading. If startup ends with a missing-shard message, check the reported path against the two files in step 2. If the port is already in use, stop the prior server from its console or change `PORT` in the installed launcher and use that port in the browser.

## Daily use and tuning

- Start with `start-qwen4.cmd` and stop with **Ctrl+C** in its console. The browser and API share that process. For an editor on the same machine, use API base `http://127.0.0.1:18081/v1` and model ID `qwen4-35b`. [Editor endpoint and context settings](../../README.md#service-addresses)
- A fresh install starts with `CONTEXT=4096` and `CPU_MOE_LAYERS=10`. Edit those lines in the installed launcher and restart to test a change. In a launcher that spells out the flags, edit `-c` and `--n-cpu-moe`. Save a copy of the working launcher first. The 48K result was measured on one RX 9070 setup after tuning. [MoE measurements and rollback](tuning.md#rx-9070-trial-results)
- Rerun the installer when changing the compile settings. It saves a timestamped copy of any existing `start-qwen4.cmd` before writing the new one. Copy across your tested model settings if you want to keep them.

To check the context to enter in your editor, run this while the server is up:

```powershell
(Invoke-RestMethod http://127.0.0.1:18081/props).default_generation_settings.n_ctx
```
