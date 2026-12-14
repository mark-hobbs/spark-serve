"""Identify a model served by vLLM."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    """Identify the model weights and their name in the API.

    Parameters
    ----------
    repository : str
        Hugging Face repository ID.
    name : str, optional
        API alias. Defaults to the repository ID.
    revision : str, optional
        Commit, tag or branch to load from the repository.
    """

    repository: str
    name: str | None = None
    revision: str | None = None

    def __post_init__(self) -> None:
        """Validate the repository and any explicit name or revision."""
        if not self.repository.strip() or self.repository.startswith("-"):
            raise ValueError("Specify a model repository.")
        if self.name is not None and not self.name.strip():
            raise ValueError("Specify a model name or omit it to use the repository.")
        if self.revision is not None and not self.revision.strip():
            raise ValueError("Specify a model revision or omit it to use the default.")

    @property
    def served_name(self) -> str:
        """str: Model identifier clients send in API requests."""
        return self.name or self.repository
