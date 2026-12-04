"""Run the same Qwen4 coding workload against a local server on Windows or Linux."""

import argparse
import json
import time
from urllib.request import Request, urlopen


MODEL = "qwen4-35b"
PORT = 18081
URL = f"http://127.0.0.1:{PORT}"
TURN_TIMEOUT = 120


def api(route, data=None, timeout=TURN_TIMEOUT):
    request = Request(
        URL + route,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def tool(name, description, fields):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {field: {"type": "string"} for field in fields},
                "required": fields,
                "additionalProperties": False,
            },
        },
    }


TOOLS = [
    tool("read_file", "Read a UTF-8 fixture by its project-relative path.", ["path"]),
    tool("replace_text", "Replace a single exact substring in the last file read.",
         ["path", "old_text", "new_text"]),
    tool("run_tests", "Check the current fixture against the requested change.", []),
]
SYSTEM = {
    "role": "system",
    "content": (
        "You are editing a project. Call read_file for the named path, then call replace_text "
        "with an exact substring for the smallest change, then call run_tests. Use one tool at "
        "a time. After the tests report success, reply briefly and stop."
    ),
}


def fixture(target_tokens):
    source = (
        "export function formatPrice(value: number): string {\n"
        "  if (!Number.isFinite(value)) return 'N/A';\n"
        "  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 4 }).format(value);\n"
        "}\n"
    )
    sample = "export const item00000 = { sku: 'item-00000', amount: 12345, currency: 'USD' };\n"
    sample_tokens = len(api("/tokenize", {"content": sample * 64})["tokens"]) / 64
    lines = int(target_tokens / sample_tokens)
    prefix = "".join(sample.replace("00000", f"{index:05d}") for index in range(lines))
    contents = prefix + source
    return contents, contents.replace("maximumFractionDigits: 4", "maximumFractionDigits: 2")


def trial(label, target_tokens):
    path = f"src/{label}.ts"
    original, expected = fixture(target_tokens)
    contents = original
    messages = [SYSTEM, {
        "role": "user",
        "content": (
            f"In {path}, set formatPrice to a maximum of two fractional digits. "
            "Keep the locale, non-finite behavior and unrelated fixture code."
        ),
    }]
    metrics = []
    for expected_call in ("read_file", "replace_text", "run_tests", "done"):
        started = time.monotonic()
        response = api("/v1/chat/completions", {
            "model": MODEL,
            "messages": messages,
            "tools": TOOLS,
            "temperature": 0,
            "max_tokens": 650,
            "chat_template_kwargs": {"reasoning_effort": "high", "preserve_thinking": True},
        })
        choice = response["choices"][0]
        message = choice["message"]
        metrics.append({
            "stage": expected_call,
            "seconds": round(time.monotonic() - started, 3),
            "finish": choice["finish_reason"],
            "usage": response.get("usage", {}),
            "timings": response.get("timings", {}),
        })
        calls = message.get("tool_calls") or []
        if expected_call == "done":
            if calls or not message.get("content") or choice["finish_reason"] != "stop":
                raise ValueError(f"{label}: expected a final response after tests")
            return metrics
        if len(calls) != 1 or calls[0]["function"]["name"] != expected_call:
            raise ValueError(f"{label}: expected {expected_call}, received {choice['finish_reason']} "
                             f"{[call['function']['name'] for call in calls]}")
        call = calls[0]
        args = json.loads(call["function"]["arguments"])
        if expected_call == "read_file":
            if args.get("path") != path:
                raise ValueError(f"{label}: wrong read path")
            result = contents
        elif expected_call == "replace_text":
            old = args.get("old_text", "")
            new = args.get("new_text")
            if (args.get("path") != path or not isinstance(old, str) or not old or
                    not isinstance(new, str) or contents.count(old) != 1):
                raise ValueError(f"{label}: edit did not identify one exact source substring")
            contents = contents.replace(old, new, 1)
            if contents != expected:
                raise ValueError(f"{label}: edit differed from the expected minimal change")
            result = "Applied one exact replacement."
        else:
            if contents != expected:
                raise ValueError(f"{label}: exact-edit assertion failed")
            result = "Passed: precision changed to 2, locale and non-finite behavior preserved, unrelated code unchanged."
        messages.extend((message, {"role": "tool", "tool_call_id": call["id"], "content": result}))
    raise AssertionError("trial did not reach its final response")


def run_workloads(context):
    return {"small": trial("small-price", 1400),
            "deep": trial("large-price", int(context * 0.82) - 600)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", type=int, required=True, help="context configured on the server at port 18081")
    args = parser.parse_args()
    if args.context < 4096:
        parser.error("the workload requires at least 4096 context tokens")
    try:
        if api("/health", timeout=5)["status"] != "ok":
            raise RuntimeError("the model is still loading")
        active = api("/props", timeout=5)["default_generation_settings"]["n_ctx"]
        if active != args.context:
            raise RuntimeError(f"server context is {active}; requested {args.context}")
        result = run_workloads(args.context)
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Coding trial failed: {error}") from error
    print(json.dumps({"context": active, **result}, indent=2))


if __name__ == "__main__":
    main()
