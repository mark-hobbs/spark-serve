"""Deploy the model configured in src/config.py."""

import argparse
import json
from dataclasses import asdict
from subprocess import CalledProcessError

from src import Config, Deployment
from src.output import duration, heading, style


def main() -> None:
    """Launch vLLM, wait for readiness and verify a chat completion."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print the full configuration and every startup check.",
    )
    args = parser.parse_args()
    config = Config()
    heading("Spark Serve")
    if args.verbose:
        print(
            json.dumps(
                asdict(config),
                indent=2,
            )
        )
    else:
        inference = config.inference
        print(f"  Model             {config.model.repository}")
        print(f"  Served name       {config.model.served_name}")
        print(f"  Revision          {(config.model.revision or 'default')[:12]}")
        print(f"  Image             {config.container.image.partition('@')[0]}")
        print(f"  Context length    {inference.context_length:,} tokens")
        print(f"  GPU memory        {inference.gpu_memory_utilisation * 100:g}%")
        print(f"  Concurrency       {inference.max_concurrent_requests}")
        print(f"  Tensor parallel   {inference.tensor_parallel_size}")
        print(f"  Shared memory     {config.container.shared_memory}")
        print(f"  Startup timeout   {duration(config.startup_timeout_seconds)}")

    deployment = Deployment(config)
    deployment.start()
    deployment.wait_until_ready(verbose=args.verbose)
    deployment.test()


if __name__ == "__main__":
    try:
        main()
    except (OSError, CalledProcessError, ValueError, RuntimeError) as error:
        failure = style(
            "✗ Deployment failed",
            "31",
        )
        raise SystemExit(f"\n{failure}. {error}") from error
