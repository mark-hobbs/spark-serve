"""Finish the downloads, start vLLM, and record an API smoke test."""
import datetime
import json
import shlex
import subprocess
import time
import traceback
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGE = "nvcr.io/nvidia/vllm:26.10-py3@sha256:ecd885a6fa671552021eb2bef16773110ebfa4eb5e24e4a2831bf0f4808ddfea"


def status(stage, **details):
    record = {"stage": stage, "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(), **details}
    (ROOT / "status.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record), flush=True)


def docker(*args, capture=False):
    return subprocess.run(
        ["sg", "docker", "-c", shlex.join(["docker", *args])],
        check=True, text=True, stdout=subprocess.PIPE if capture else None,
    )


try:
    status("pulling_image")
    docker("pull", "--platform", "linux/arm64", IMAGE)
    status("checking_gpu")
    docker("run", "--rm", "--gpus", "all", "--entrypoint", "python3", IMAGE,
           "-c", "import torch; print(torch.cuda.get_device_name()); print((torch.ones(4, device='cuda') * 2).cpu())")
    status("downloading_model")
    subprocess.run([str(ROOT / ".venv/bin/python"), str(ROOT / "download_model.py")], check=True)
    status("starting_server")
    docker("compose", "-f", str(ROOT / "compose.yaml"), "up", "-d")
    deadline = time.monotonic() + 7200
    while True:
        state = json.loads(docker("inspect", "qwen-coder", capture=True).stdout)[0]["State"]
        if not state["Running"]:
            raise RuntimeError(f"Container stopped: {state}")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5) as response:
                if response.status == 200:
                    break
        except (OSError, TimeoutError):
            pass
        if time.monotonic() >= deadline:
            raise TimeoutError("Server did not become ready within two hours; inspect docker logs qwen-coder")
        time.sleep(10)
    status("testing_api")
    payload = {
        "model": "qwen-coder",
        "messages": [{"role": "user", "content": "Write a Python function named is_prime(n) that checks whether an integer is prime. Return only the function."}],
        "max_tokens": 256,
        "temperature": 0,
    }
    request = urllib.request.Request(
        "http://127.0.0.1:8000/v1/chat/completions",
        data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        result = json.load(response)
    if not result.get("choices", [{}])[0].get("message", {}).get("content"):
        raise RuntimeError(f"API returned no generated content: {result}")
    (ROOT / "smoke-test.json").write_text(json.dumps(result, indent=2) + "\n")
    status("ready", endpoint="http://127.0.0.1:8000/v1", model="qwen-coder")
except Exception as error:
    status("failed", error=str(error))
    traceback.print_exc()
    raise
