# Repository Guidelines

## Project structure

`main.py` runs the deployment. Keep user settings in `Config` in [src/config.py](src/config.py). The deployment and both optional scripts read this configuration.

- `src/model.py` and `src/inference.py` describe the model and generation settings. When switching models, review the pinned revision, tool parser and context length together.
- `src/server.py` handles API requests. `src/container.py` manages Docker, the pinned image and the model cache.
- `src/deployment.py` builds the vLLM command, starts the container and verifies the API.
- `scripts/` contains the context check and traffic viewer.

## Development and validation

Run commands from the repository root with Python 3.10 or later. The project uses the standard library and requires no build step. There is no dedicated test framework or coverage threshold.

- Run `python -m compileall -q main.py src scripts` locally to check syntax without starting Docker.
- Run `python main.py` on a DGX Spark with Docker and the NVIDIA Container Toolkit. This checks GPU access, starts vLLM, polls `/health` and requests a completion. Inspect `runtime/results/smoke-test.json` for the response.
- Run `python scripts/context_test.py` against a live server after changing context settings. Check `runtime/results/context-test-results.json` for retrieval failures.

Redeployment interrupts active requests by replacing the matching container from this checkout. The default model downloads about 80 GB on first use.

## Repository skills

- Read and follow [`python-style`](skills/python-style/SKILL.md) when writing or editing Python files or notebook code cells.
- Read and follow [`plain-writing`](skills/plain-writing/SKILL.md) when writing or revising prose, including documentation, notebook Markdown, reports, messages and pull request descriptions.

When editing both code and prose in a notebook, apply each skill to the corresponding cells.

## Data and privacy

Keep `cache/huggingface/`, `runtime/` and `traffic.sqlite3` out of Git. The optional viewer on port 8001 records full prompts and responses. Direct requests to port 8000 bypass recording.

## Commits and pull requests

Use short imperative subjects such as “Simplify vLLM deployment with a shared Python configuration”. In pull requests, describe the change, link relevant issues and distinguish local checks from live Spark results. Update [README.md](README.md) when defaults or commands change.
