"""Start one isolated local server, measure a fixed prompt or coding trial, then stop it."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from urllib.request import Request, urlopen

from memory_guard import gpu, host_memory, sample

ROOT = Path(__file__).resolve().parent
TRIAL = ROOT / "coding_trial.py"
if not TRIAL.is_file():
    TRIAL = ROOT.parent / "coding_trial.py"
    ROOT = Path(os.environ.get("LLMS_ROOT", Path.home() / "llms")) / "llamacpp"
URL = "http://127.0.0.1:18081"


def api(route, body=None, timeout=180):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(URL + route, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fixed_prompt(count):
    source = "".join(f"export const row{i} = {{ price: {i * 7}, tax: 0.12 }};\n"
                     for i in range(count // 10 + 100))
    tokens = api("/tokenize", {"content": source})["tokens"][:count]
    assert len(tokens) == count
    result = api("/completion", {"prompt": tokens, "temperature": 0, "n_predict": 64,
                                  "ignore_eos": True, "cache_prompt": False})
    return result["timings"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("label", type=str)
    p.add_argument("context", type=int)
    p.add_argument("cpu_layers", type=int)
    p.add_argument("--ub", type=int, help="Microbatch (default: smaller of batch and 1536)")
    p.add_argument("--batch", type=int, default=2048)
    p.add_argument("--tb", type=int, default=6)
    p.add_argument("--load", choices=["mmap", "none"], default="none")
    p.add_argument("--kv", choices=["f16", "q8_0"], default="f16")
    p.add_argument("--runs", type=int, default=0)
    p.add_argument("--coding", action="store_true")
    p.add_argument("--mtp", action="store_true")
    args = p.parse_args()
    if args.ub is None:
        args.ub = min(args.batch, 1536)
    if not args.label.replace("-", "").replace("_", "").isalnum():
        p.error("use a simple label")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 18081)) == 0:
            raise SystemExit("Port 18081 is occupied. Stop the existing server first.")
    stamp = time.strftime("%Y%m%d-%H%M%S-") + args.label
    output = ROOT / "benchmarks" / (stamp + ".json")
    log = ROOT / "logs" / (stamp + ".log")
    env = dict(os.environ, QWEN_BENCHMARK="1", MTP=str(int(args.mtp)),
               CONTEXT=str(args.context), CPU_MOE_LAYERS=str(args.cpu_layers),
               UBATCH=str(args.ub), BATCH=str(args.batch), BATCH_THREADS=str(args.tb),
               THREADS="6", KV=args.kv, LOAD_MODE=args.load, PYTHONDONTWRITEBYTECODE="1")
    ram, swap = host_memory()
    idle = gpu("vram_used")
    record = dict(settings=vars(args), log=log.name, idle_gpu_mib=idle, peak_gpu_mib=idle,
                  idle_gtt_mib=gpu("gtt_used"), peak_gtt_mib=0, min_available_mib=ram,
                  idle_swap_mib=swap, peak_swap_mib=swap, fixed=[])
    print(stamp, "idle GPU MiB", idle, "available RAM MiB", ram, flush=True)
    cmd = [str(ROOT / "start-qwen4.sh"), "-lv", "4"]
    start = time.monotonic()
    with log.open("w") as stream:
        server = subprocess.Popen(cmd, env=env, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    stop = threading.Event()
    monitor = threading.Thread(target=sample, args=(server, stop, record), daemon=True)
    monitor.start()
    try:
        while time.monotonic() - start < 180:
            if server.poll() is not None:
                raise RuntimeError(f"server exited with {server.returncode}, see {log}")
            try:
                if api("/health", timeout=2)["status"] == "ok":
                    break
            except OSError:
                pass
            time.sleep(0.4)
        else:
            raise RuntimeError("server start timed out")
        record["load_s"] = round(time.monotonic() - start, 2)
        record["ready_gpu_mib"] = gpu("vram_used")
        assert api("/props")["default_generation_settings"]["n_ctx"] == args.context
        assert api("/v1/models")["data"][0]["id"] == "qwen4-35b"
        with urlopen(URL + "/", timeout=5) as response:
            assert response.status == 200 and b"html" in response.read().lower()
        print("ready", record["load_s"], "seconds, total GPU MiB", record["ready_gpu_mib"], flush=True)
        if args.runs:
            for _ in range(args.runs):
                t = fixed_prompt(min(args.context - 256, 4096))
                record["fixed"].append(t)
                print("prompt / decode", t["prompt_n"], round(t["prompt_per_second"], 1),
                      round(t["predicted_per_second"], 1), flush=True)
        if args.coding:
            result = subprocess.run([sys.executable, "-B", str(TRIAL), "--context", str(args.context)],
                                    env=env, capture_output=True, text=True, timeout=600)
            if result.returncode:
                raise RuntimeError(result.stderr.strip())
            record["coding"] = json.loads(result.stdout)
            deep = record["coding"]["deep"]
            print("deep task seconds", round(sum(x["seconds"] for x in deep), 2),
                  "edit", deep[1]["timings"], flush=True)
        record["passed"] = True
    except Exception as exc:
        record.update(passed=False, error=str(exc))
        raise
    finally:
        stop.set()
        monitor.join()
        if server.poll() is None:
            if "guard" not in record:
                server.terminate()
            try:
                server.wait(timeout=12)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        record["peak_delta_mib"] = round(record["peak_gpu_mib"] - idle, 1)
        output.write_text(json.dumps(record, indent=2) + "\n")
        print({k: v for k, v in record.items() if k.endswith("_mib") or k == "guard"}, flush=True)


if __name__ == "__main__":
    main()
