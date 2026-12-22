# spark-serve

Deploy a chat model on a DGX Spark with vLLM. Edit [src/config.py](src/config.py), then run the following on the Spark.

```bash
python main.py
```

You need Python 3.10 or later, Docker access and the NVIDIA Container Toolkit. Use `python3` if that is the Python 3 command on your Spark. The scripts use the Python standard library.

The default model is Qwen3-Coder-Next-FP8. Allow about 80 GB for its weights, plus space for the container image. If the previous Compose deployment still occupies port 8000, stop it once with `docker stop qwen-coder`.

## Choose a model and context length

The deployment and both optional scripts read the same `Config` in [src/config.py](src/config.py).

| Object | What to change |
| --- | --- |
| [Model](src/model.py) | Set the Hugging Face repository, optional API name and revision. Without a name, clients use the repository ID. |
| [Inference](src/inference.py) | Set the token budget for input and output combined, GPU memory fraction, concurrency, tensor parallelism and optional tool parser. |
| [Server](src/server.py) | Choose the host IPv4 address and port. The default is `127.0.0.1:8000`. |
| [Container](src/container.py) | Set the Docker image, container name and shared memory. The default image is pinned by digest. |

To keep Qwen and reduce its context, change only `context_length` to `65_536`. To switch models, replace the entire `Model` and `Inference` blocks so the previous revision and tool parser do not carry over. For example, substitute a compatible chat model for the placeholder below.

```python
model: Model = Model(repository="organisation/model", name="assistant")
inference: Inference = Inference(context_length=32_768)
```

Run `python main.py` again to apply changes. This stops and removes the previous container with the same name from this checkout, interrupting active requests. Downloaded weights remain in `cache/huggingface/`.

## What happens on startup

`python main.py` summarises the configuration and prints the Docker commands before running them. The full `vllm serve` arguments appear in the launch command. You can copy a multiline command by omitting the leading `$` and keeping the trailing backslashes.

During startup, the script shows `docker inspect` and `GET /health` once, then updates the elapsed time in place. Redirected output records progress about once a minute. Run `python main.py --verbose` to see the full JSON configuration and every check. Both modes show the test request, reply and saved response path.

1. `deployment.start()` checks GPU access in the selected image and launches vLLM. Docker pulls the image if needed. vLLM downloads missing weights.
2. `deployment.wait_until_ready()` checks that the container is running and polls `/health` for up to `startup_timeout_seconds` (two hours by default).
3. `deployment.test()` requests a chat completion and saves it to `runtime/results/smoke-test.json`. The script exits and the container continues serving.

For the default configuration, use these commands on the Spark to follow startup or stop the server.

```bash
docker logs -f spark-serve
docker stop spark-serve
```

If Docker needs GPU runtime configuration, run `sudo nvidia-ctk runtime configure --runtime=docker` and then `sudo systemctl restart docker`. Restarting Docker can interrupt other containers.

## Connect from a workstation

Keep this SSH tunnel open on the workstation. Replace `user@spark-host` with your Spark login.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8000:127.0.0.1:8000 user@spark-host
```

Set the client's base URL to `http://127.0.0.1:8000/v1` and model to `qwen-coder`. If you changed the port or served name, adjust the tunnel and client accordingly.

## Optional scripts

- `python scripts/context_test.py` checks retrieval at the configured context limit and at 65,536 and 131,072 tokens when those lengths are smaller. It reserves 256 tokens for output and saves results in `runtime/results/context-test-results.json`.
- `python scripts/traffic_viewer.py` starts a dashboard on the Spark at `http://127.0.0.1:8001`. Forward port 8001 over SSH and use `http://127.0.0.1:8001/v1` to record requests. The viewer stores full prompts and responses in `traffic.sqlite3`. Direct requests to vLLM bypass recording.

On 13 November 2026, Qwen3-Coder-Next-FP8 on DGX Spark retrieved all three values from the beginning, middle and end of synthetic logs at each length below. These historical results used one request at a time and may have benefited from prefix caching.

| Context (tokens) | Input (tokens) | Time to first generated text |
| ---: | ---: | ---: |
| 65,536 | 65,280 | ~24 s |
| 131,072 | 130,816 | ~59 s |
| 262,144 | 261,888 | ~152 s |

## Remote access

| Network access method | Suitable use case | Key considerations |
| --- | --- | --- |
| **SSH tunnel** | Individual access where SSH connectivity to the remote machine (DGX Spark) is established. | Keeps the model API private but requires an active SSH tunnel. |
| **Direct LAN access** | Workstation and remote machine (DGX Spark) connected to the same trusted local network. | Simplifies connectivity but requires appropriate network access controls. |
| **Private VPN** | Remote access across different networks. | Provides secure, private connectivity, supporting either SSH tunnelling or direct API access. |
| **Authenticated HTTPS gateway** | Multiple users or applications requiring a common API endpoint. | Provides centralised authentication and access control but introduces additional infrastructure and maintenance requirements. |

For a single workstation, an **SSH tunnel** is generally the simplest approach. A **private VPN** is preferable for remote access across different networks, optionally combined with SSH tunnelling. An **authenticated HTTPS gateway** is appropriate for multi-user environments requiring a shared endpoint and centralised access management.
