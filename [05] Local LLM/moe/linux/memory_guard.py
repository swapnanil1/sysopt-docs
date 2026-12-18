"""Monitor the RX 9070, terminating only the server we started."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading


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
MAX_SERVER_MIB = 14400
MIN_FREE_GPU_MIB = 768
MIN_AVAILABLE_RAM_MIB = 1536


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
    while not stop.wait(0.1) and server.poll() is None:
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
        if server_mib > MAX_SERVER_MIB or free_gpu < MIN_FREE_GPU_MIB or ram < MIN_AVAILABLE_RAM_MIB:
            record["guard"] = (
                f"Memory guard stopping server. Server VRAM {server_mib} MiB (max {MAX_SERVER_MIB}), "
                f"free VRAM {free_gpu} MiB (min {MIN_FREE_GPU_MIB}), "
                f"available RAM {ram} MiB (min {MIN_AVAILABLE_RAM_MIB})"
            )
            server.terminate()
            return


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
