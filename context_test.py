"""Exercise the served context limit with synthetic text and three retrieval keys."""
import datetime
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:8000"
RESULTS = []


def post(path, body, timeout=3600):
    request = urllib.request.Request(BASE + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def save():
    (ROOT / "context-test-results.json").write_text(json.dumps({
        "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "tests": RESULTS,
    }, indent=2) + "\n")


def messages(rows, padding=0):
    split = len(rows) // 2
    return [{"role": "user", "content":
        "Read this synthetic log and remember the three SECRET values.\n"
        "SECRET ALPHA = cedar-7149\n" + "".join(rows[:split]) +
        "SECRET BRAVO = quartz-2836\n" + "".join(rows[split:]) +
        " x" * padding + "\nSECRET CHARLIE = violet-9502\n"
        "Return only the SECRET values for ALPHA, BRAVO, CHARLIE, in that order."
    }]


def count(msgs):
    return post("/tokenize", {"model": "qwen-coder", "messages": msgs})["count"]


def run(limit):
    # Reserve 256 output tokens and fill the remaining budget exactly.
    target = limit - 256
    sample = [f"Log row {i:06d}: sensor reading normal; no action required.\n"
              for i in range(20000)]
    lo, hi = 0, len(sample)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if count(messages(sample[:mid])) <= target:
            lo = mid
        else:
            hi = mid - 1
    rows = sample[:lo]
    padding = target - count(messages(rows))
    msgs = messages(rows, padding)
    actual = count(msgs)
    if actual != target:
        padding += target - actual
        msgs = messages(rows, padding)
        actual = count(msgs)
    if actual != target:
        raise RuntimeError(f"Token count mismatch: {actual} != {target}")
    print(f"START limit={limit} prompt_tokens={actual}", flush=True)
    body = {"model": "qwen-coder", "messages": msgs, "max_tokens": 256,
            "temperature": 0, "stream": True, "stream_options": {"include_usage": True}}
    request = urllib.request.Request(BASE + "/v1/chat/completions",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    started = time.monotonic()
    first = None
    output = ""
    usage = None
    with urllib.request.urlopen(request, timeout=3600) as response:
        for line in response:
            if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                continue
            event = json.loads(line[6:])
            if event.get("error"):
                raise RuntimeError(event)
            if event.get("usage"):
                usage = event["usage"]
            for choice in event.get("choices", []):
                content = choice.get("delta", {}).get("content") or ""
                if content and first is None:
                    first = time.monotonic() - started
                output += content
    result = {"context_limit_tested": limit, "prompt_tokens": actual,
              "time_to_first_token_seconds": first,
              "elapsed_seconds": time.monotonic() - started,
              "output": output, "usage": usage,
              "retrieval_pass": all(key in output for key in
                                    ("cedar-7149", "quartz-2836", "violet-9502"))}
    RESULTS.append(result)
    save()
    print(json.dumps(result), flush=True)
    if not result["retrieval_pass"]:
        raise RuntimeError("Retrieval failed")


if __name__ == "__main__":
    print("Waiting for server readiness", flush=True)
    deadline = time.monotonic() + 1800
    while True:
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=5):
                break
        except (OSError, TimeoutError):
            if time.monotonic() > deadline:
                raise TimeoutError("Server startup timed out")
            time.sleep(10)
    with urllib.request.urlopen(BASE + "/v1/models", timeout=10) as response:
        print(json.dumps(json.load(response)), flush=True)
    try:
        for limit in (65536, 131072, 262144):
            run(limit)
    except Exception as error:
        RESULTS.append({"error": str(error)})
        save()
        raise
    print("ALL CONTEXT TESTS PASSED", flush=True)
