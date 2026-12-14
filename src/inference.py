"""Translate inference settings into vLLM options."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Inference:
    """Configure vLLM resource limits and tool calling.

    Parameters
    ----------
    context_length : int
        Maximum combined prompt and response length in tokens.
    gpu_memory_utilisation : float
        Fraction of GPU memory available to vLLM, in (0, 1].
    max_concurrent_requests : int
        Maximum number of sequences scheduled per iteration.
    tensor_parallel_size : int
        Number of GPUs across which to split model tensors.
    tool_call_parser : str, optional
        Model-specific parser for automatic tool calls.
    """

    context_length: int = 32_768
    gpu_memory_utilisation: float = 0.85
    max_concurrent_requests: int = 2
    tensor_parallel_size: int = 1
    tool_call_parser: str | None = None

    def __post_init__(self) -> None:
        """Validate the sequence limits and GPU allocation."""
        for name in (
            "context_length",
            "max_concurrent_requests",
            "tensor_parallel_size",
        ):
            value = getattr(
                self,
                name,
            )
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer.")
        if type(self.gpu_memory_utilisation) not in (int, float) or not (
            0 < self.gpu_memory_utilisation <= 1
        ):
            raise ValueError(
                "gpu_memory_utilisation must be greater than 0 and at most 1."
            )

    def build_arguments(self) -> list[str]:
        """Build the inference options for vLLM.

        Returns
        -------
        list of str
            Command arguments, including tool options when a parser is set.
        """
        args = [
            "--max-model-len",
            str(self.context_length),
            "--gpu-memory-utilization",
            str(self.gpu_memory_utilisation),
            "--max-num-seqs",
            str(self.max_concurrent_requests),
            "--tensor-parallel-size",
            str(self.tensor_parallel_size),
        ]
        if self.tool_call_parser:
            args.extend(
                [
                    "--enable-auto-tool-choice",
                    "--tool-call-parser",
                    self.tool_call_parser,
                ]
            )
        return args
