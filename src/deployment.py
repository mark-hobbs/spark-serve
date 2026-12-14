import json
import time
from dataclasses import dataclass

from .config import Config
from .container import ROOT


@dataclass
class Deployment:
    """Serve one model and verify it through the same API clients use."""

    config: Config

    def command(self) -> list[str]:
        # vLLM listens inside Docker. Server.host controls access on the Spark.
        model = self.config.model
        command = [
            "vllm", "serve", model.repository,
            "--served-model-name", model.served_name,
            "--host", "0.0.0.0",
            "--port", str(self.config.server.port),
        ]
        if model.revision:
            command.extend(["--revision", model.revision])
        return command + self.config.inference.arguments()

    def start(self) -> None:
        print("Checking GPU access in the vLLM image...", flush=True)
        self.config.container.check_gpu()
        print(f"Starting {self.config.model.repository}...", flush=True)
        self.config.container.start(self.config.server, self.command())

    def wait_until_ready(self) -> None:
        container = self.config.container
        timeout = self.config.startup_timeout_seconds
        logs = f"docker logs -f {container.name}"
        print(f"Waiting for vLLM. Follow startup with {logs}", flush=True)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not container.running():
                raise RuntimeError(f"The container stopped. See {logs}.")
            if self.config.server.healthy():
                return
            time.sleep(min(5, max(0, deadline - time.monotonic())))
        raise TimeoutError(f"vLLM was not ready after {timeout} seconds. See {logs}.")

    def test(self) -> None:
        model = self.config.model.served_name
        server = self.config.server
        print("Requesting a test completion...", flush=True)
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": "Reply with the word ready."}],
            "max_tokens": 32,
            "temperature": 0,
        }
        with server.post("/v1/chat/completions", payload, timeout=300) as response:
            result = json.load(response)

        choices = result.get("choices") or []
        message = choices[0].get("message") if choices else None
        if not message or not (message.get("content") or "").strip():
            raise RuntimeError("The model returned no generated text.")

        output = ROOT / "runtime" / "results" / "smoke-test.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"{model} is ready at {server.url}/v1")
