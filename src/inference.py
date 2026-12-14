from dataclasses import dataclass


@dataclass(frozen=True)
class Inference:
    """vLLM settings. The context length includes the prompt and the response."""

    context_length: int = 32_768
    gpu_memory_utilisation: float = 0.85
    max_concurrent_requests: int = 2
    tensor_parallel_size: int = 1
    tool_call_parser: str | None = None

    def __post_init__(self) -> None:
        for name in ("context_length", "max_concurrent_requests", "tensor_parallel_size"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer.")
        if type(self.gpu_memory_utilisation) not in (int, float) or not (
            0 < self.gpu_memory_utilisation <= 1
        ):
            raise ValueError("gpu_memory_utilisation must be greater than 0 and at most 1.")

    def arguments(self) -> list[str]:
        args = [
            "--max-model-len", str(self.context_length),
            "--gpu-memory-utilization", str(self.gpu_memory_utilisation),
            "--max-num-seqs", str(self.max_concurrent_requests),
            "--tensor-parallel-size", str(self.tensor_parallel_size),
        ]
        if self.tool_call_parser:
            args.extend(["--enable-auto-tool-choice", "--tool-call-parser", self.tool_call_parser])
        return args
