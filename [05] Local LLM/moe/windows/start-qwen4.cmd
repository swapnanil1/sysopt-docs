@echo off
setlocal DisableDelayedExpansion
set "HIP_PATH=@ROCM_SDK@"
set "PATH=%HIP_PATH%\bin;%PATH%"
set "MODEL=@MODEL_PATH@"
set "DEVICE=ROCm0"
set "CONTEXT=4096"
set "CPU_MOE_LAYERS=10"
set "PORT=18081"

if not exist "%MODEL%" (
    echo Qwen4 first GGUF shard was not found at "%MODEL%".
    exit /b 1
)
set "SECOND_SHARD=%MODEL:-00001-of-00002.gguf=-00002-of-00002.gguf%"
if /i not "%SECOND_SHARD%"=="%MODEL%" if not exist "%SECOND_SHARD%" (
    echo Qwen4 second GGUF shard was not found at "%SECOND_SHARD%".
    exit /b 1
)
if not exist "%~dp0llama-server.exe" (
    echo Run the Windows ROCm installer to put llama-server.exe next to this launcher.
    exit /b 1
)
if not exist "%~dp0ui\llama-@BUILD_TAG@\index.html" (
    echo The browser assets are missing. Rerun the Windows ROCm installer.
    exit /b 1
)

"%~dp0llama-server.exe" -m "%MODEL%" --device %DEVICE% ^
    --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU ^
    --fit off -ngl 99 --n-cpu-moe %CPU_MOE_LAYERS% -c %CONTEXT% -np 1 -b 512 -ub 256 ^
    --alias qwen4-35b --host 127.0.0.1 --port %PORT% --path "%~dp0ui\llama-@BUILD_TAG@"
exit /b %ERRORLEVEL%
