"""Define the shared settings for a DGX Spark deployment."""

from dataclasses import dataclass

from .container import IMAGE, Container
from .inference import Inference
from .model import Model
from .server import Server


@dataclass(frozen=True)
class Config:
    """Configure the deployment and its optional clients.

    Attributes
    ----------
    model : Model
        Repository, revision and name exposed through the API.
    inference : Inference
        Context length, GPU allocation and concurrency settings.
    server : Server
        Address published on the Spark.
    container : Container
        Docker image and runtime settings.
    startup_timeout_seconds : int
        Maximum wait for the health endpoint, in seconds.
    """

    model: Model = Model(
        repository="Qwen/Qwen3-Coder-Next-FP8",
        name="qwen-coder",
        revision="da6e2ed27304dd39abadd9c82ef50e8de67bdd4c",
    )

    inference: Inference = Inference(
        context_length=262_144,
        gpu_memory_utilisation=0.85,
        max_concurrent_requests=2,
        tensor_parallel_size=1,
        tool_call_parser="qwen3_coder",
    )

    server: Server = Server(
        host="127.0.0.1",
        port=8000,
    )

    container: Container = Container(
        name="spark-serve",
        image=IMAGE,
        shared_memory="16gb",
    )

    startup_timeout_seconds: int = 7_200

    def __post_init__(self) -> None:
        """Reject non-positive or fractional startup timeouts."""
        if (
            type(self.startup_timeout_seconds) is not int
            or self.startup_timeout_seconds < 1
        ):
            raise ValueError("startup_timeout_seconds must be a positive integer.")
