"""Monitor the RX 9070, terminating only the server we started."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time


def find_gpu():
    candidates = []
    for device in Path("/sys/class/drm").glob("card[0-9]*/device"):
        if (device / "mem_info_vram_used").is_file() and (device / "device").read_text().strip() == "0x7550":
            candidates.append(device.resolve())
    address = os.environ.get("GPU_PCI")
    if address:
        candidates = [p for p in candidates if p.name == address]
    if len(candidates) != 1:
        raise SystemExit(f"Expected one Navi 48 GPU. Check GPU_PCI and /sys/class/drm. Found {candidates}")
    return candidates[0]


GPU = find_gpu()
MAX_SERVER_MIB = 15250
WARN_FREE_GPU_MIB = 576
LOW_FREE_GPU_MIB = 448
LOW_GPU_SECONDS = 4.0
MIN_FREE_GPU_MIB = 320
LOW_RAM_MIB = 1152
LOW_RAM_SECONDS = 2.0
MIN_AVAILABLE_RAM_MIB = 896
IDLE_POLL_SECONDS = 0.5
BUSY_POLL_SECONDS = 0.1


def gpu(counter):
    return round(int((GPU / ("mem_info_" + counter)).read_text()) / 1048576, 1)


def host_memory():
    mem = {k: int(v.split()[0]) for k, v in
           (line.split(":") for line in Path("/proc/meminfo").read_text().splitlines())}
    return mem["MemAvailable"] // 1024, (mem["SwapTotal"] - mem["SwapFree"]) // 1024


def server_memory(pid):
    clients = {}
    for fd in Path(f"/proc/{pid}/fdinfo").glob("*"):
        try:
            info = dict(line.split(":", 1) for line in fd.read_text().splitlines() if ":" in line)
        except OSError:
            continue
        if info.get("drm-pdev", "").strip() == GPU.name and "drm-resident-vram" in info:
            clients[info["drm-client-id"]] = int(info["drm-resident-vram"].split()[0])
    return round(sum(clients.values()) / 1024, 1)


def sample(server, stop, record):
    total = gpu("vram_total")
    low_gpu_since = low_ram_since = None
    warned = False
    interval = BUSY_POLL_SECONDS
    while not stop.wait(interval) and server.poll() is None:
        used, gtt = gpu("vram_used"), gpu("gtt_used")
        resident = server_memory(server.pid)
        record["peak_server_mib"] = max(record.get("peak_server_mib", 0), resident)
        ram, swap = host_memory()
        record["peak_gpu_mib"] = max(record["peak_gpu_mib"], used)
        record["peak_gtt_mib"] = max(record["peak_gtt_mib"], gtt)
        record["min_available_mib"] = min(record["min_available_mib"], ram)
        record["peak_swap_mib"] = max(record["peak_swap_mib"], swap)
        server_mib = resident or used - record["idle_gpu_mib"]
        free_gpu = round(total - used, 1)
        now = time.monotonic()
        if ram >= LOW_RAM_MIB:
            low_ram_since = None
        elif low_ram_since is None:
            low_ram_since = now
        if free_gpu >= LOW_FREE_GPU_MIB:
            low_gpu_since = None
        elif low_gpu_since is None:
            low_gpu_since = now

        reason = None
        if server_mib > MAX_SERVER_MIB:
            reason = "server VRAM limit exceeded"
        elif ram < MIN_AVAILABLE_RAM_MIB:
            reason = "low available system RAM"
        elif free_gpu < MIN_FREE_GPU_MIB:
            reason = "critically low free VRAM"
        elif low_gpu_since is not None and now - low_gpu_since >= LOW_GPU_SECONDS:
            reason = f"free VRAM below {LOW_FREE_GPU_MIB} MiB for {LOW_GPU_SECONDS:g}s"
        elif low_ram_since is not None and now - low_ram_since >= LOW_RAM_SECONDS:
            reason = f"available RAM below {LOW_RAM_MIB} MiB for {LOW_RAM_SECONDS:g}s"
        if reason:
            record["guard"] = (
                f"Memory guard stopping server ({reason}). Server VRAM {server_mib} MiB (max {MAX_SERVER_MIB}), "
                f"free VRAM {free_gpu} MiB (min {MIN_FREE_GPU_MIB}), "
                f"available RAM {ram} MiB (min {MIN_AVAILABLE_RAM_MIB})"
            )
            server.terminate()
            return
        if free_gpu < WARN_FREE_GPU_MIB and not warned:
            print(f"Memory guard warning: {free_gpu} MiB free VRAM. "
                  "Close GPU-heavy apps to avoid shutdown.", file=sys.stderr, flush=True)
            warned = True
        elif free_gpu >= WARN_FREE_GPU_MIB:
            warned = False
        interval = IDLE_POLL_SECONDS if free_gpu >= WARN_FREE_GPU_MIB and ram >= LOW_RAM_MIB else BUSY_POLL_SECONDS


def main():
    idle = gpu("vram_used")
    ram, swap = host_memory()
    if sys.argv[1:] == ["--check"]:
        print(f"{GPU.name}  VRAM {idle}/{gpu('vram_total')} MiB used, RAM {ram} MiB available")
        return 0
    record = dict(idle_gpu_mib=idle, peak_gpu_mib=idle, peak_gtt_mib=0,
                  min_available_mib=ram, peak_swap_mib=swap)
    stop = threading.Event()
    server = subprocess.Popen(sys.argv[1:], start_new_session=True)

    def forward(signum, frame):
        server.send_signal(signal.SIGTERM if signum == signal.SIGHUP else signum)

    signal.signal(signal.SIGHUP, forward)
    signal.signal(signal.SIGTERM, forward)
    signal.signal(signal.SIGINT, forward)
    try:
        sample(server, stop, record)
        if "guard" in record:
            print(record["guard"], file=sys.stderr)
            return 1
        return server.wait()
    finally:
        if server.poll() is None:
            if "guard" not in record:
                server.terminate()
            try:
                server.wait(timeout=8)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        print(f"Peak sampled server VRAM: {record.get('peak_server_mib', 0)} MiB", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
