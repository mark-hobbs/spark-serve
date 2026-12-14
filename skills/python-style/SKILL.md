---
name: python-style
description: Apply spark-serve's Python conventions when editing the deployment, model download, context test or traffic viewer scripts.
---

# Python style

Use four-space indentation and follow the surrounding script's formatting. Use `snake_case` for functions and `PascalCase` for classes. Add type annotations to new function signatures where they clarify inputs or results.

Keep scripts runnable from any working directory by resolving local paths from the script location with `pathlib.Path`. Use the standard library for deployment, the context test and the traffic viewer. vLLM downloads model weights into the mounted Hugging Face cache.

## Deployment and API changes

- Keep the pinned vLLM image and cache mount in [container.py](../../src/container.py). Set the model repository and revision in [src/config.py](../../src/config.py).
- The default served model is `qwen-coder` and the default container is `spark-serve`. If the served model name, ports or context limit change, check the corresponding client calls, checks and [startup instructions](../../README.md).
- In [traffic_viewer.py](../../scripts/traffic_viewer.py), preserve incremental forwarding for streaming responses and SQLite updates for in-progress, completed and interrupted requests. The proxy listens on loopback port 8001 and forwards `/v1/` requests to vLLM on port 8000.

## Validation

Check Python syntax locally without executing the scripts. For live validation on DGX Spark, [README.md](../../README.md) documents the health and completion checks. [context_test.py](../../scripts/context_test.py) requires a running vLLM server and exercises synthetic retrieval at the configured context lengths. Running [main.py](../../main.py) starts the Docker container and can download model weights.
