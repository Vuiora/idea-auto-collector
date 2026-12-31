"""Prepare the pinned RepoSim4Py encoder for Idea Auto Collector."""

from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = "Henry65/RepoSim4Py/resolve/7b667186d4813d93067bba58cdc1b3a533850d22"
WEIGHTS = "Lazyhope/unixcoder-nine-advtest/resolve/143ebbe2c09b92d48ff203d4e69beb7d078f4231"
FILES = {
    "config.json": (PIPELINE, 1084, "84a74112c78253e98a2888948006892e922e0969d9e3fe1d92179f0f197de5f4"),
    "tokenizer.json": (PIPELINE, 2140419, "db6474d4d88ece8d3bd5b088372ffc40e7e0d05a5df1e0f96f47135b8a424388"),
    "model.safetensors": (WEIGHTS, 503749592, "76a8e1f0649454299df349d700ae09990c178cd1488a6314fcab9548eed4e010"),
}


def stage_inputs(folder: Path, source: Path | None):
    """Copy only the three reviewed inputs, verifying the exact bytes used for export."""
    for name, (repo, size, expected) in FILES.items():
        digest = hashlib.sha256()
        if source is None:
            print(f"Downloading {name} ({size:,} bytes)", flush=True)
            stream = urlopen(f"https://huggingface.co/{repo}/{name}", timeout=90)
        else:
            stream = (source / name).open("rb")
        with stream, (folder / name).open("xb") as target:
            remaining = size
            while block := stream.read(min(1024 * 1024, remaining + 1)):
                remaining -= len(block)
                if remaining < 0:
                    raise ValueError(f"Unexpected size for {name}")
                target.write(block)
                digest.update(block)
            if remaining or digest.hexdigest() != expected:
                raise ValueError(f"SHA-256 check failed for {name}")


def export_encoder(folder: Path, output: Path):
    # Use the built-in architecture directly. No Hub client or custom pipeline runs.
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1")
    import numpy as np
    import onnxruntime as ort
    import torch
    from safetensors.torch import load_file
    from transformers import RobertaConfig, RobertaModel

    class PooledEncoder(torch.nn.Module):
        def __init__(self):
            super().__init__()
            config = RobertaConfig.from_json_file(str(folder / "config.json"))
            config._attn_implementation = "eager"
            self.encoder = RobertaModel(config)
            weights = load_file(str(folder / "model.safetensors"))
            weights.pop("embeddings.position_ids", None)
            self.encoder.load_state_dict(weights, strict=True)

        def forward(self, ids, mask):
            states = self.encoder(input_ids=ids, attention_mask=mask, return_dict=False)[0]
            return (states * mask.unsqueeze(-1)).sum(1) / mask.sum(1).unsqueeze(-1)

    torch.set_num_threads(min(4, os.cpu_count() or 1))
    model = PooledEncoder().eval()
    with torch.no_grad():
        ids = torch.tensor([[0, 6, 2, 7425, 2, 1], [0, 6, 2, 15, 210, 2]])
        mask = (ids != 1).long()
        torch.onnx.export(
            model, (ids, mask), str(output), dynamo=False, opset_version=17,
            input_names=["ids", "mask"], output_names=["vectors"],
            dynamic_axes={
                "ids": {0: "n", 1: "length"}, "mask": {0: "n", 1: "length"},
                "vectors": {0: "n"},
            },
        )
        expected = model(ids, mask).numpy()
    del model
    session = ort.InferenceSession(str(output), providers=["CPUExecutionProvider"])
    actual = session.run(None, {"ids": ids.numpy(), "mask": mask.numpy()})[0]
    if actual.shape != (2, 768) or not np.allclose(actual, expected, atol=1e-4, rtol=1e-5):
        raise ValueError("ONNX output differs from the source encoder")


def setup(root: Path, source: Path | None):
    target = root / "encoder"
    if target.exists() or target.is_symlink():
        if all((target / name).is_file() for name in ("roberta.onnx", "tokenizer.json")):
            print(f"Keeping existing encoder files in {target}. No changes made.")
            return
        raise FileExistsError(f"Encoder directory already exists at {target}. Choose a new root.")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        folder = Path(temporary)
        stage_inputs(folder, source)
        print("Exporting and checking the local ONNX encoder", flush=True)
        assets = folder / "encoder"
        assets.mkdir()
        export_encoder(folder, assets / "roberta.onnx")
        (folder / "tokenizer.json").rename(assets / "tokenizer.json")
        (folder / "config.json").rename(assets / "config.json")
        assets.rename(target)
    print(f"RepoSim4Py encoder installed in {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path,
        help="Use a local folder of pinned config.json, tokenizer.json and model.safetensors offline",
    )
    args = parser.parse_args()
    root = os.getenv("IDEA_COLLECTOR_REPOSIM_ROOT", "").strip()
    try:
        setup(Path(root).expanduser() if root else ROOT / "data" / "reposim", args.source)
    except ImportError as exc:
        parser.error(f"Install the RepoSim4Py export dependencies first. {exc}")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
