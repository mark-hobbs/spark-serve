"""Measure synthetic retrieval at the configured context lengths."""

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[1]
sys.path.insert(
    0,
    str(ROOT),
)
from src import Config

config: Config = Config()
MODEL: str = config.model.served_name

CONTEXT_OUTPUT_TOKENS: int = 256
KEYS: tuple[str, ...] = ("cedar-7149", "quartz-2836", "violet-9502")


def build_messages(rows: list[str], padding: int = 0) -> list[dict[str, str]]:
    """Place retrieval keys at the beginning, middle and end of a log.

    Parameters
    ----------
    rows : list of str
        Synthetic log entries.
    padding : int
        Number of filler words to insert before the last key.

    Returns
    -------
    list of dict
        Chat messages containing the log and the retrieval instructions.
    """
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
                "Return only the SECRET values for ALPHA, BRAVO, CHARLIE, "
                "in that order."
            ),
        }
    ]


def build_prompt(target: int) -> list[dict[str, str]]:
    """Fit a synthetic log to an exact token budget using the server tokenizer.

    Parameters
    ----------
    target : int
        Number of prompt tokens, including the chat template.

    Returns
    -------
    list of dict
        Messages with the verified token count.
    """

    def count_tokens(prompt: list[dict[str, str]]) -> int:
        """Tokenise a candidate prompt on the server.

        Parameters
        ----------
        prompt : list of dict
            Messages to tokenise.

        Returns
        -------
        int
            Length of the formatted prompt in tokens.
        """
        payload: dict[str, object] = {"model": MODEL, "messages": prompt}
        with config.server.post(
            "/tokenize",
            payload,
            timeout=120,
        ) as response:
            return json.load(response)["count"]

    sample = [
        f"Log row {i:06d}: sensor reading normal; no action required.\n"
        for i in range(20000)
    ]
    low, high = 0, len(sample)
    while low < high:
        middle = (low + high + 1) // 2
        if count_tokens(build_messages(sample[:middle])) <= target:
            low = middle
        else:
            high = middle - 1

    rows = sample[:low]
    padding = target - count_tokens(build_messages(rows))
    if padding < 0:
        raise ValueError(
            f"Prompt budget of {target} tokens is too small for the retrieval keys"
        )
    prompt = build_messages(
        rows,
        padding,
    )
    actual = count_tokens(prompt)
    if actual != target:
        prompt = build_messages(
            rows,
            max(
                0,
                padding + target - actual,
            ),
        )
        actual = count_tokens(prompt)
    if actual != target:
        raise RuntimeError(f"Token count mismatch: {actual} != {target}")
    return prompt


def retrieve(limit: int) -> dict[str, object]:
    """Measure retrieval accuracy and streaming latency for one request.

    Parameters
    ----------
    limit : int
        Token budget for the prompt and generated output combined.

    Returns
    -------
    dict
        Token counts, timings in seconds, output and retrieval status.
    """
    target = limit - CONTEXT_OUTPUT_TOKENS
    prompt = build_prompt(target)
    print(
        f"Testing {limit} tokens with {target} prompt tokens",
        flush=True,
    )
    payload: dict[str, object] = {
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
    with config.server.post(
        "/v1/chat/completions",
        payload,
        timeout=3600,
    ) as response:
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
            for choice in event.get("choices") or []:
                delta = choice.get("delta") or {}
                content = delta.get("content") or ""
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
    """Run retrieval checks in order and save each result before continuing.

    Parameters
    ----------
    lengths : tuple of int
        Total context lengths in tokens.
    output : Path
        Destination for the JSON results.
    """
    results: list[dict[str, object]] = []
    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    def save_results() -> None:
        """Persist all completed and failed checks for the current run."""
        record = {
            "updated": datetime.now(timezone.utc).isoformat(),
            "model": MODEL,
            "tests": results,
        }
        output.write_text(
            json.dumps(
                record,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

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
            save_results()
            raise
        results.append(result)
        save_results()
        print(
            json.dumps(result),
            flush=True,
        )
        if not result["retrieval_pass"]:
            raise RuntimeError(
                f"Synthetic retrieval failed at {limit} tokens. See {output}."
            )


def main() -> None:
    """Check the configured context limit and smaller reference lengths."""
    limit = config.inference.context_length
    if limit <= CONTEXT_OUTPUT_TOKENS:
        raise SystemExit(
            "The context must leave space for a prompt and 256 output tokens."
        )
    lengths = tuple(size for size in (65_536, 131_072) if size < limit) + (limit,)
    run_context_tests(
        lengths,
        ROOT / "runtime" / "results" / "context-test-results.json",
    )


if __name__ == "__main__":
    main()
