"""Measure synthetic retrieval at the configured context lengths."""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import Config

config = Config()
MODEL = config.model.served_name

CONTEXT_OUTPUT_TOKENS = 256
KEYS = ("cedar-7149", "quartz-2836", "violet-9502")


def messages(rows: list[str], padding: int = 0) -> list[dict[str, str]]:
    middle = len(rows) // 2
    return [
        {
            "role": "user",
            "content": (
                "Read this synthetic log and remember the three SECRET values.\n"
                f"SECRET ALPHA = {KEYS[0]}\n"
                + "".join(rows[:middle])
                + f"SECRET BRAVO = {KEYS[1]}\n"
                + "".join(rows[middle:])
                + " x" * padding
                + f"\nSECRET CHARLIE = {KEYS[2]}\n"
                "Return only the SECRET values for ALPHA, BRAVO, CHARLIE, in that order."
            ),
        }
    ]


def build_prompt(target: int) -> list[dict[str, str]]:
    def count(prompt: list[dict[str, str]]) -> int:
        payload = {"model": MODEL, "messages": prompt}
        with config.server.post("/tokenize", payload, timeout=120) as response:
            return json.load(response)["count"]

    sample = [
        f"Log row {i:06d}: sensor reading normal; no action required.\n"
        for i in range(20000)
    ]
    low, high = 0, len(sample)
    while low < high:
        middle = (low + high + 1) // 2
        if count(messages(sample[:middle])) <= target:
            low = middle
        else:
            high = middle - 1

    rows = sample[:low]
    padding = target - count(messages(rows))
    if padding < 0:
        raise ValueError(
            f"Prompt budget of {target} tokens is too small for the retrieval keys"
        )
    prompt = messages(rows, padding)
    actual = count(prompt)
    if actual != target:
        prompt = messages(rows, max(0, padding + target - actual))
        actual = count(prompt)
    if actual != target:
        raise RuntimeError(f"Token count mismatch: {actual} != {target}")
    return prompt


def retrieve(limit: int) -> dict:
    target = limit - CONTEXT_OUTPUT_TOKENS
    prompt = build_prompt(target)
    print(f"Testing {limit} tokens with {target} prompt tokens", flush=True)
    payload = {
        "model": MODEL,
        "messages": prompt,
        "max_tokens": CONTEXT_OUTPUT_TOKENS,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    started = time.monotonic()
    first_token = None
    chunks = []
    usage = None
    finished = False
    with config.server.post("/v1/chat/completions", payload, timeout=3600) as response:
        for line in response:
            if not line.startswith(b"data:"):
                continue
            if line[5:].strip() == b"[DONE]":
                finished = True
                break
            event = json.loads(line[5:])
            if event.get("error"):
                raise RuntimeError(event["error"])
            if event.get("usage"):
                usage = event["usage"]
            for choice in event.get("choices", []):
                content = choice.get("delta", {}).get("content") or ""
                if content and first_token is None:
                    first_token = time.monotonic() - started
                chunks.append(content)

    output = "".join(chunks)
    return {
        "context_limit_tested": limit,
        "prompt_tokens": target,
        "time_to_first_token_seconds": first_token,
        "elapsed_seconds": time.monotonic() - started,
        "output": output,
        "usage": usage,
        "stream_finished": finished,
        "retrieval_pass": finished and all(key in output for key in KEYS),
    }


def run_context_tests(lengths: tuple[int, ...], output: Path) -> None:
    results = []
    output.parent.mkdir(parents=True, exist_ok=True)

    def save() -> None:
        record = {
            "updated": datetime.now(timezone.utc).isoformat(),
            "model": MODEL,
            "tests": results,
        }
        output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    for limit in lengths:
        try:
            result = retrieve(limit)
        except (Exception, KeyboardInterrupt) as error:
            results.append(
                {
                    "context_limit_tested": limit,
                    "error": str(error) or type(error).__name__,
                }
            )
            save()
            raise
        results.append(result)
        save()
        print(json.dumps(result), flush=True)
        if not result["retrieval_pass"]:
            raise RuntimeError(
                f"Synthetic retrieval failed at {limit} tokens. See {output}."
            )


if __name__ == "__main__":
    limit = config.inference.context_length
    if limit <= CONTEXT_OUTPUT_TOKENS:
        raise SystemExit("The context must leave space for a prompt and 256 output tokens.")
    lengths = tuple(size for size in (65_536, 131_072) if size < limit) + (limit,)
    run_context_tests(lengths, ROOT / "runtime" / "results" / "context-test-results.json")
