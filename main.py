"""Deploy the model configured in src/config.py."""

import json
from dataclasses import asdict
from subprocess import CalledProcessError

from src import Config, Deployment


def main() -> None:
    """Launch vLLM, wait for readiness and verify a chat completion."""
    config = Config()
    settings = json.dumps(
        asdict(config),
        indent=2,
    )
    print(
        f"Deployment configuration\n{settings}\n",
        flush=True,
    )
    deployment = Deployment(config)
    deployment.start()
    deployment.wait_until_ready()
    deployment.test()


if __name__ == "__main__":
    try:
        main()
    except (OSError, CalledProcessError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Deployment failed. {error}") from error
