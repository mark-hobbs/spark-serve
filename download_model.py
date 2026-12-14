import json
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download

root = Path(__file__).resolve().parent
repo = "Qwen/Qwen3-Coder-Next-FP8"
info = HfApi().model_info(repo, revision="da6e2ed27304dd39abadd9c82ef50e8de67bdd4c", files_metadata=True)
size = sum(file.size or 0 for file in info.siblings)
print(f"Downloading {repo} revision {info.sha}; {size / 1e9:.1f} GB", flush=True)
(root / "model-revision.json").write_text(
    json.dumps({"repo": repo, "revision": info.sha, "bytes": size}, indent=2) + "\n"
)
path = snapshot_download(
    repo,
    revision=info.sha,
    cache_dir=root / "cache" / "huggingface" / "hub",
    max_workers=4,
)
print(f"Download complete: {path}", flush=True)
