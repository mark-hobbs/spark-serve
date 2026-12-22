"""Manage the Docker container and persistent Hugging Face cache."""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .output import heading, show_command, success
from .server import Server

ROOT: Path = Path(__file__).resolve().parents[1]
IMAGE: str = (
    "nvcr.io/nvidia/vllm:26.10-py3"
    "@sha256:ecd885a6fa671552021eb2bef16773110ebfa4eb5e24e4a2831bf0f4808ddfea"
)


def run_docker(*args: str, show: bool = True) -> str:
    """Print the shell-quoted command, run Docker and return its standard output.

    Parameters
    ----------
    *args : str
        Docker subcommand and arguments.
    show : bool
        Print the command before execution.

    Returns
    -------
    str
        Standard output without surrounding whitespace.
    """
    command = ["docker", *args]
    if show:
        show_command(command)
    result = subprocess.run(
        command,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    return result.stdout.strip()


@dataclass(frozen=True)
class Container:
    """Run vLLM in a GPU container with a persistent model cache.

    Parameters
    ----------
    image : str
        Docker image containing vLLM and PyTorch.
    shared_memory : str
        Size of the container's shared memory filesystem, such as `16gb`.
    name : str
        Docker container name used for inspection and replacement.
    """

    image: str = IMAGE
    shared_memory: str = "16gb"
    name: str = "spark-serve"

    def __post_init__(self) -> None:
        """Validate the Docker name, image and shared memory size."""
        if not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9_.-]+",
            self.name,
        ):
            raise ValueError("Invalid Docker container name.")
        if not self.image.strip() or self.image.startswith("-"):
            raise ValueError("Specify a Docker image.")
        if not re.fullmatch(
            r"[1-9][0-9]*(?:[kmgt]b?|b)?",
            self.shared_memory,
            re.I,
        ):
            raise ValueError("Specify a shared memory size such as '16gb'.")

    def check_gpu(self) -> None:
        """Print the CUDA device name from a temporary container."""
        device = run_docker(
            "run",
            "--rm",
            "--gpus",
            "all",
            "--entrypoint",
            "python3",
            self.image,
            "-c",
            "import torch; print(torch.cuda.get_device_name())",
        )
        success(f"GPU detected    {device}")

    def start(self, server: Server, command: list[str]) -> None:
        """Start vLLM and replace any matching container from this checkout.

        Parameters
        ----------
        server : Server
            IPv4 address and port to publish.
        command : list of str
            Executable and arguments to run inside the container.
        """
        cache = ROOT / "cache" / "huggingface"
        cache.mkdir(
            parents=True,
            exist_ok=True,
        )

        # Only replace a container started by this checkout.
        label = f"spark-serve.project={ROOT}"
        heading(f"Check for an existing {self.name} container")
        previous = run_docker(
            "ps",
            "--all",
            "--quiet",
            "--filter",
            f"label={label}",
            "--filter",
            f"name=^/{re.escape(self.name)}$",
        )
        if previous:
            heading(f"Stop and remove {self.name}")
            run_docker(
                "stop",
                previous,
            )
            run_docker(
                "rm",
                previous,
            )

            success(f"Previous container removed    {previous[:12]}")

        heading("Start the vLLM server")
        container_id = run_docker(
            "run",
            "--detach",
            "--name",
            self.name,
            "--label",
            label,
            "--gpus",
            "all",
            "--shm-size",
            self.shared_memory,
            "--publish",
            f"{server.host}:{server.port}:{server.port}",
            "--volume",
            f"{cache}:/root/.cache/huggingface",
            self.image,
            *command,
        )
        success(f"Container started    {self.name} ({container_id[:12]})")

    def is_running(self, *, show: bool = True) -> bool:
        """Check whether the named container is running.

        Returns
        -------
        bool
            Running state reported by Docker.
        """
        running = run_docker(
            "inspect",
            "--format",
            "{{.State.Running}}",
            self.name,
            show=show,
        )
        return running == "true"
