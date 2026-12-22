"""Start a configured model and check that it can generate text."""

import json
import time
from datetime import datetime
from dataclasses import dataclass

from .config import Config
from .container import ROOT
from .output import duration, heading, interactive, style, success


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
        heading("Check GPU access in the vLLM image")
        self.config.container.check_gpu()
        self.config.container.start(
            self.config.server,
            self.build_command(),
        )

    def wait_until_ready(self, *, verbose: bool = False) -> None:
        """Poll the health endpoint while the container is running.

        Parameters
        ----------
        verbose : bool
            Show every inspection and health request.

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
        heading("Wait for vLLM")
        print(f"  Follow startup with {logs}")
        live = interactive() and not verbose
        start = time.monotonic()
        deadline = start + timeout
        attempt = 0
        next_report = 0
        width = 0
        try:
            while time.monotonic() < deadline:
                show = verbose or attempt == 0
                if not container.is_running(show=show):
                    raise RuntimeError(f"The container stopped. See {logs}.")
                if show:
                    print(
                        f"  GET {server.health_url}",
                        flush=True,
                    )
                if server.is_healthy():
                    break
                elapsed = int(time.monotonic() - start)
                status = (
                    f"Waiting for vLLM    {duration(elapsed)} / {duration(timeout)}"
                )
                if live:
                    spinner = style(
                        "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"[attempt % 10],
                        "36",
                    )
                    if len(status) > width:
                        width = len(status)
                    print(
                        f"\r  {spinner} {status:<{width}}",
                        end="",
                        flush=True,
                    )
                elif verbose or elapsed >= next_report:
                    print(
                        f"  {datetime.now():%H:%M:%S}  {status}",
                        flush=True,
                    )
                    next_report = elapsed + 60
                attempt += 1
                remaining = deadline - time.monotonic()
                if remaining > 0:
                    time.sleep(5 if remaining > 5 else remaining)
            else:
                raise TimeoutError(
                    f"vLLM was not ready after {duration(timeout)}. See {logs}."
                )
        finally:
            if width:
                print(
                    "\r" + " " * (width + 4) + "\r",
                    end="",
                    flush=True,
                )
        elapsed = int(time.monotonic() - start)
        success(f"Server healthy    HTTP 200 ({duration(elapsed)})")

    def test(self) -> None:
        """Request a completion and save the response to the results directory.

        Raises
        ------
        RuntimeError
            If the API returns no generated text.
        """
        api_model_name = self.config.model.served_name
        server = self.config.server
        path = "/v1/chat/completions"
        timeout = 300
        payload = {
            "model": api_model_name,
            "messages": [{"role": "user", "content": "Reply with the word ready."}],
            "max_tokens": 32,
            "temperature": 0,
        }
        heading("Request a test completion")
        print(f"  POST {server.url}{path} ({duration(timeout)} timeout)")
        print(
            json.dumps(
                payload,
                indent=2,
            ),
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
        success(f"Smoke test passed    {message['content']!r}")
        heading("Server ready")
        endpoint = style(
            f"{server.url}/v1",
            "1;36",
        )
        print(f"  API endpoint    {endpoint}")
        print(f"  API model name  {api_model_name}")
        print(f"  Test results    {output.relative_to(ROOT)}")
        print(f"  Logs            docker logs -f {self.config.container.name}")
