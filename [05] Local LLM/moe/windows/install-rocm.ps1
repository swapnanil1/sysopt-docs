[CmdletBinding()]
param(
    [string]$Root = 'C:\llm\llamacpp',
    [string]$RocmSdk,
    [ValidatePattern('^b[0-9]+$')]
    [string]$BuildTag = 'b12973',
    [ValidatePattern('^gfx[0-9a-f]+$')]
    [string]$GpuTarget = 'gfx1201',
    [ValidatePattern('^[a-zA-Z0-9_-]+$')]
    [string]$CpuTarget = 'znver2',
    [ValidateRange(1, 64)]
    [int]$Jobs = 3,
    [string]$ModelPath = 'C:\llm\models\Qwen4\Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf'
)

$ErrorActionPreference = 'Stop'
$Root = [IO.Path]::GetFullPath($Root)
$ModelPath = [IO.Path]::GetFullPath($ModelPath)
$rocmVersion = '10.2.0'
$repo = 'https://github.com/ggml-org/llama.cpp.git'
$tools = Join-Path $Root 'toolchain'
$downloads = Join-Path $tools 'downloads'
$source = Join-Path $Root 'src'
$build = Join-Path $Root "build-rocm-10.2-$GpuTarget"
$install = Join-Path $Root 'bin-rocm'
$server = Join-Path $install 'llama-server.exe'
$launcherTemplate = Join-Path $PSScriptRoot 'start-qwen4.cmd'
$hipDlls = @('amdhip64_7.dll', 'amd_comgr.dll', 'rocm_kpack.dll')
$sdkFiles = @('.info\version', 'lib\llvm\bin\clang.exe', 'lib\llvm\bin\clang++.exe',
    'lib\cmake\hip\hip-config.cmake', 'bin\hipblas.dll', 'bin\rocblas.dll')
$sdkFiles += $hipDlls | ForEach-Object { "bin\$_" }

function Invoke-Checked {
    param([string]$Command, [string[]]$Arguments)

    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Command exited with code $LASTEXITCODE."
    }
}

function Get-ReleaseArchive {
    param([string]$Url, [string]$Name)

    $archive = Join-Path $downloads $Name
    if (!(Test-Path -LiteralPath $archive -PathType Leaf)) {
        $partial = "$archive.partial"
        Invoke-Checked curl.exe @('--fail', '--location', '--retry', '2', '--output', $partial, $Url) | Out-Host
        Move-Item -LiteralPath $partial -Destination $archive
    }
    return $archive
}

if (Get-Process -Name llama-server -ErrorAction SilentlyContinue) {
    throw 'Close the running llama-server before compiling so the build has enough memory.'
}
Get-Command git.exe, curl.exe, tar.exe -ErrorAction Stop | Out-Null
if (!(Test-Path -LiteralPath $launcherTemplate -PathType Leaf)) {
    throw "Run the installer from the docs checkout so it can read $launcherTemplate."
}

$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (!(Test-Path -LiteralPath $vswhere -PathType Leaf)) {
    throw 'Install Visual Studio 2022 or Build Tools with Desktop development with C++ and a Windows SDK.'
}
$vs = Invoke-Checked $vswhere @('-latest', '-products', '*', '-version', '[17.0,18.0)', '-requires', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64', '-property', 'installationPath')
if (!$vs) {
    throw 'Visual Studio 2022 x64 C++ tools were not found. Install Desktop development with C++ and a Windows SDK.'
}
Import-Module (Join-Path $vs 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64'
$rc = (Get-Command rc.exe -ErrorAction Stop).Source.Replace('\', '/')

New-Item -ItemType Directory -Path $downloads -Force | Out-Null
if (!$RocmSdk) {
    $RocmSdk = Join-Path $tools "rocm-$rocmVersion"
    $missing = $sdkFiles | Where-Object { !(Test-Path -LiteralPath (Join-Path $RocmSdk $_) -PathType Leaf) } | Select-Object -First 1
    if ($missing) {
        if ($GpuTarget -notin 'gfx1200', 'gfx1201') {
            throw 'Supply -RocmSdk with the ROCm 10.2.0 SDK for your GPU family.'
        }
        $name = "therock-dist-windows-gfx120X-all-$rocmVersion.tar.gz"
        $archive = Get-ReleaseArchive "https://stable.repo.amd.com/rocm/core/tarball/$name" $name
        New-Item -ItemType Directory -Path $RocmSdk -Force | Out-Null
        Invoke-Checked tar.exe @('-xf', $archive, '-C', $RocmSdk)
    }
}

$RocmSdk = [IO.Path]::GetFullPath($RocmSdk)
$sdkBin = Join-Path $RocmSdk 'bin'
$llvmBin = Join-Path $RocmSdk 'lib\llvm\bin'
foreach ($file in $sdkFiles) {
    if (!(Test-Path -LiteralPath (Join-Path $RocmSdk $file) -PathType Leaf)) {
        throw "The ROCm SDK at $RocmSdk is missing $file. Supply a complete ROCm $rocmVersion SDK."
    }
}
$sdkVersion = (Get-Content -LiteralPath (Join-Path $RocmSdk '.info\version') -Raw).Trim()
if ($sdkVersion -ne $rocmVersion) {
    throw "Found ROCm $sdkVersion at $RocmSdk. This recipe uses ROCm $rocmVersion."
}

$cmakeFolder = 'cmake-4.2.3-windows-x86_64'
$cmake = Join-Path $tools "$cmakeFolder\bin\cmake.exe"
if (!(Test-Path -LiteralPath $cmake)) {
    $archive = Get-ReleaseArchive "https://github.com/Kitware/CMake/releases/download/v4.2.3/$cmakeFolder.zip" "$cmakeFolder.zip"
    Expand-Archive -LiteralPath $archive -DestinationPath $tools -Force
}
$ninjaDir = Join-Path $tools 'ninja'
$ninja = Join-Path $ninjaDir 'ninja.exe'
if (!(Test-Path -LiteralPath $ninja)) {
    $archive = Get-ReleaseArchive 'https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-win.zip' 'ninja-win-1.13.2.zip'
    Expand-Archive -LiteralPath $archive -DestinationPath $ninjaDir -Force
}

if (!(Test-Path -LiteralPath $source)) {
    Invoke-Checked git.exe @('-c', 'core.autocrlf=false', 'clone', '--depth', '1', '--branch', $BuildTag, $repo, $source)
}
if (!(Test-Path -LiteralPath (Join-Path $source '.git'))) {
    throw "$source exists without Git metadata. Use another -Root."
}
$tag = Invoke-Checked git.exe @('-C', $source, 'describe', '--tags', '--exact-match', '--match', $BuildTag, 'HEAD')
$changes = Invoke-Checked git.exe @('-C', $source, 'status', '--porcelain', '--untracked-files=no')
if ($tag -ne $BuildTag -or $changes) {
    throw "Use a clean checkout of $BuildTag or choose another -Root."
}

$env:ROCM_PATH = $RocmSdk
$env:HIP_PATH = $RocmSdk
$env:HIP_PLATFORM = 'amd'
$env:HIP_DEVICE_LIB_PATH = Join-Path $RocmSdk 'lib\llvm\amdgcn\bitcode'
$env:Path = "$sdkBin;$llvmBin;$env:Path"
$sdkPrefix = $RocmSdk.Replace('\', '/')
$configure = @(
    '-S', $source, '-B', $build, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release',
    "-DCMAKE_MAKE_PROGRAM=$ninja", "-DCMAKE_PREFIX_PATH=$sdkPrefix", "-DHIP_PATH=$sdkPrefix",
    "-DCMAKE_C_COMPILER=$sdkPrefix/lib/llvm/bin/clang.exe",
    "-DCMAKE_CXX_COMPILER=$sdkPrefix/lib/llvm/bin/clang++.exe", "-DCMAKE_RC_COMPILER=$rc",
    "-DCMAKE_C_FLAGS=-march=$CpuTarget", "-DCMAKE_CXX_FLAGS=-march=$CpuTarget",
    "-DLLAMA_BUILD_NUMBER=$($BuildTag.Substring(1))",
    '-DGGML_NATIVE=OFF', '-DGGML_AVX2=ON', '-DGGML_FMA=ON', '-DGGML_F16C=ON',
    '-DGGML_HIP=ON', "-DAMDGPU_TARGETS=$GpuTarget", '-DGGML_VULKAN=OFF', '-DGGML_CUDA=OFF',
    '-DBUILD_SHARED_LIBS=ON', '-DLLAMA_BUILD_SERVER=ON', '-DLLAMA_BUILD_TOOLS=ON',
    '-DLLAMA_BUILD_TESTS=OFF', '-DLLAMA_BUILD_EXAMPLES=OFF', '-DLLAMA_USE_PREBUILT_UI=OFF'
)
Invoke-Checked $cmake $configure
$hipFlags = Select-String -LiteralPath (Join-Path $build 'build.ninja') -Pattern 'FLAGS = .* -x hip ' | Select-Object -First 1
if (!$hipFlags -or $hipFlags.Line -notmatch '(?:^|\s)-O3(?:\s|$)' -or
    $hipFlags.Line -notmatch "--offload-arch=$GpuTarget(?:\s|$)") {
    throw "The generated HIP flags do not show -O3 and --offload-arch=$GpuTarget."
}
Write-Host $hipFlags.Line.Trim()
Invoke-Checked $cmake @('--build', $build, '--config', 'Release', '--parallel', "$Jobs", '--target', 'llama-server', 'llama-bench')

$uiArchiveName = "llama-$BuildTag-ui.tar.gz"
$uiArchive = Get-ReleaseArchive "https://github.com/ggml-org/llama.cpp/releases/download/$BuildTag/$uiArchiveName" $uiArchiveName
$uiRoot = Join-Path $install 'ui'
New-Item -ItemType Directory -Path $uiRoot -Force | Out-Null
Invoke-Checked tar.exe @('-xf', $uiArchive, '-C', $uiRoot)
$uiFolder = Join-Path $uiRoot "llama-$BuildTag"
if (!(Test-Path -LiteralPath (Join-Path $uiFolder 'index.html') -PathType Leaf)) {
    throw "The browser UI archive did not provide index.html in $uiFolder."
}

$builtBin = Join-Path $build 'bin'
Get-ChildItem -LiteralPath $builtBin -File | Where-Object { $_.Extension -in '.exe', '.dll' } |
    Copy-Item -Destination $install -Force
foreach ($dll in $hipDlls) {
    Copy-Item -LiteralPath (Join-Path $sdkBin $dll) -Destination $install -Force
}
$omp = Get-ChildItem -LiteralPath (Join-Path $vs 'VC\Redist\MSVC') -Filter 'libomp140.x86_64.dll' -Recurse -File |
    Select-Object -First 1
if ($omp) {
    Copy-Item -LiteralPath $omp.FullName -Destination $install -Force
}
Invoke-Checked $server @('--version')
$devices = Invoke-Checked $server @('--list-devices')
$devices | Write-Host
if (!($devices -match '^\s*ROCm\d+:')) {
    throw 'llama.cpp did not list a ROCm GPU. Check the installed AMD driver and SDK.'
}

$launcher = Join-Path $install 'start-qwen4.cmd'
$template = Get-Content -LiteralPath $launcherTemplate -Raw
$pending = "$launcher.pending-$PID"
$template.Replace('@ROCM_SDK@', $RocmSdk.Replace('%', '%%')).Replace(
    '@MODEL_PATH@', $ModelPath.Replace('%', '%%')).Replace('@BUILD_TAG@', $BuildTag) |
    Set-Content -LiteralPath $pending -Encoding OEM
if (Test-Path -LiteralPath $launcher) {
    $backup = "$launcher.$(Get-Date -Format yyyyMMdd-HHmmss-fff).bak"
    [IO.File]::Replace($pending, $launcher, $backup)
    Write-Host "Saved the previous launcher to $backup"
} else {
    Move-Item -LiteralPath $pending -Destination $launcher
}
Write-Host "Run $launcher once both model shards are present."
