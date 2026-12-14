from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    """A Hugging Face repository, an optional API alias and an optional revision."""

    repository: str
    name: str | None = None
    revision: str | None = None

    def __post_init__(self) -> None:
        if not self.repository.strip() or self.repository.startswith("-"):
            raise ValueError("Specify a model repository.")
        if self.name is not None and not self.name.strip():
            raise ValueError("Specify a model name or omit it to use the repository.")
        if self.revision is not None and not self.revision.strip():
            raise ValueError("Specify a model revision or omit it to use the default.")

    @property
    def served_name(self) -> str:
        return self.name or self.repository
