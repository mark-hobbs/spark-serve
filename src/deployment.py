"""Start a configured model and check that it can generate text."""

import json
import time
from dataclasses import dataclass

from .config import Config
from .container import ROOT


@dataclass
class Deployment:
    """Serve a model and verify its API.

    Parameters
    ----------
    config : Config
        Model, inference, server and container settings for this deployment.
    """

    config: Config

    def build_command(self) -> list[str]:
        """Build the command that runs inside Docker.

        Returns
        -------
        list of str
            vLLM arguments for all container interfaces. The published address
            on the Spark is controlled by `Server.host`.
        """
        model = self.config.model
        command = [
            "vllm",
            "serve",
            model.repository,
            "--served-model-name",
            model.served_name,
            "--host",
            "0.0.0.0",
            "--port",
            str(self.config.server.port),
        ]
        if model.revision:
            command.extend(["--revision", model.revision])
        return command + self.config.inference.build_arguments()

    def start(self) -> None:
        """Check GPU access before replacing the running service."""
        print(
            "Checking GPU access in the vLLM image...",
            flush=True,
        )
        self.config.container.check_gpu()
        print(
            f"Starting {self.config.model.repository}...",
            flush=True,
        )
        self.config.container.start(
            self.config.server,
            self.build_command(),
        )

    def wait_until_ready(self) -> None:
        """Poll the health endpoint while the container is running.

        Raises
        ------
        RuntimeError
            If the container stops during startup.
        TimeoutError
            If the configured startup timeout expires.
        """
        container = self.config.container
        server = self.config.server
        timeout = self.config.startup_timeout_seconds
        logs = f"docker logs -f {container.name}"
        print(
            f"Waiting for vLLM. Follow startup with {logs}",
            flush=True,
        )
        start = time.monotonic()
        deadline = start + timeout
        while time.monotonic() < deadline:
            if not container.is_running():
                raise RuntimeError(f"The container stopped. See {logs}.")
            elapsed = int(time.monotonic() - start)
            print(
                f"GET {server.health_url} ({elapsed}s elapsed, {timeout}s limit)",
                flush=True,
            )
            if server.is_healthy():
                print(
                    "Health check passed (HTTP 200).",
                    flush=True,
                )
                return
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(5 if remaining > 5 else remaining)
        raise TimeoutError(f"vLLM was not ready after {timeout} seconds. See {logs}.")

    def test(self) -> None:
        """Request a completion and save the response to the results directory.

        Raises
        ------
        RuntimeError
            If the API returns no generated text.
        """
        model = self.config.model.served_name
        server = self.config.server
        path = "/v1/chat/completions"
        timeout = 300
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": "Reply with the word ready."}],
            "max_tokens": 32,
            "temperature": 0,
        }
        print(
            f"Requesting a test completion...\n"
            f"POST {server.url}{path} ({timeout}s timeout)\n{json.dumps(payload)}",
            flush=True,
        )
        with server.post(
            path,
            payload,
            timeout=timeout,
        ) as response:
            result = json.load(response)

        choices = result.get("choices") or []
        message = choices[0].get("message") if choices else None
        if not message or not (message.get("content") or "").strip():
            raise RuntimeError("The model returned no generated text.")

        output = ROOT / "runtime" / "results" / "smoke-test.json"
        output.parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        output.write_text(
            json.dumps(
                result,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"Test reply: {message['content']!r}")
        print(f"Saved the response to {output}")
        print(f"{model} is ready at {server.url}/v1")
