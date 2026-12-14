"""Deploy the model configured in src/config.py."""

from subprocess import CalledProcessError

from src import Config, Deployment


def main() -> None:
    """Launch vLLM, wait for readiness and verify a chat completion."""
    deployment = Deployment(Config())
    deployment.start()
    deployment.wait_until_ready()
    deployment.test()


if __name__ == "__main__":
    try:
        main()
    except (OSError, CalledProcessError, ValueError, RuntimeError) as error:
        raise SystemExit(f"Deployment failed. {error}") from error
