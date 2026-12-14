import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .server import Server

ROOT = Path(__file__).resolve().parents[1]
IMAGE = (
    "nvcr.io/nvidia/vllm:26.10-py3"
    "@sha256:ecd885a6fa671552021eb2bef16773110ebfa4eb5e24e4a2831bf0f4808ddfea"
)


def docker(*args: str) -> str:
    result = subprocess.run(
        ["docker", *args], check=True, text=True, stdout=subprocess.PIPE
    )
    return result.stdout.strip()


@dataclass(frozen=True)
class Container:
    """Run one GPU container and keep downloaded weights across deployments."""

    image: str = IMAGE
    shared_memory: str = "16gb"
    name: str = "spark-serve"

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]+", self.name):
            raise ValueError("Invalid Docker container name.")
        if not self.image.strip() or self.image.startswith("-"):
            raise ValueError("Specify a Docker image.")
        if not re.fullmatch(r"[1-9][0-9]*(?:[kmgt]b?|b)?", self.shared_memory, re.I):
            raise ValueError("Specify a shared memory size such as '16gb'.")

    def check_gpu(self) -> None:
        device = docker(
            "run", "--rm", "--gpus", "all", "--entrypoint", "python3", self.image,
            "-c", "import torch; print(torch.cuda.get_device_name())",
        )
        print(device, flush=True)

    def start(self, server: Server, command: list[str]) -> None:
        cache = ROOT / "cache" / "huggingface"
        cache.mkdir(parents=True, exist_ok=True)

        # Only replace a container started by this checkout.
        label = f"spark-serve.project={ROOT}"
        previous = docker(
            "ps", "--all", "--quiet",
            "--filter", f"label={label}",
            "--filter", f"name=^/{re.escape(self.name)}$",
        )
        if previous:
            print(f"Replacing {self.name}...", flush=True)
            docker("stop", previous)
            docker("rm", previous)

        docker(
            "run", "--detach",
            "--name", self.name,
            "--label", label,
            "--gpus", "all",
            "--shm-size", self.shared_memory,
            "--publish", f"{server.host}:{server.port}:{server.port}",
            "--volume", f"{cache}:/root/.cache/huggingface",
            self.image,
            *command,
        )

    def running(self) -> bool:
        return docker("inspect", "--format", "{{.State.Running}}", self.name) == "true"
