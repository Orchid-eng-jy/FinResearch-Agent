"""CPU inference for the 4-layer BERT encoder in BAAI/bge-small-zh-v1.5."""

from pathlib import Path

import numpy as np
from safetensors.numpy import load_file
from scipy.special import ndtr, softmax
from tokenizers import Tokenizer


class BGE:
    def __init__(self, path: Path):
        self.w = load_file(path / "model.safetensors")
        self.tok = Tokenizer.from_file(str(path / "tokenizer.json"))
        self.tok.enable_truncation(max_length=512)

    def encode(self, text: str) -> np.ndarray:
        ids = self.tok.encode(text).ids
        w = self.w

        def norm(x, p):
            z = x - x.mean(-1, keepdims=True)
            return (
                z / np.sqrt((z * z).mean(-1, keepdims=True) + 1e-12) * w[p + ".weight"] + w[p + ".bias"]
            )

        def linear(x, p):
            return x @ w[p + ".weight"].T + w[p + ".bias"]

        x = norm(
            w["embeddings.word_embeddings.weight"][ids]
            + w["embeddings.position_embeddings.weight"][: len(ids)]
            + w["embeddings.token_type_embeddings.weight"][0],
            "embeddings.LayerNorm",
        )
        for i in range(4):
            p = f"encoder.layer.{i}."
            q, k, v = [
                linear(x, p + "attention.self." + name).reshape(len(ids), 8, 64).transpose(1, 0, 2)
                for name in ("query", "key", "value")
            ]
            out = (
                (softmax(q @ k.transpose(0, 2, 1) / 8, axis=-1) @ v)
                .transpose(1, 0, 2)
                .reshape(len(ids), 512)
            )
            x = norm(x + linear(out, p + "attention.output.dense"), p + "attention.output.LayerNorm")
            h = linear(x, p + "intermediate.dense")
            x = norm(x + linear(h * ndtr(h), p + "output.dense"), p + "output.LayerNorm")
        return x[0] / np.linalg.norm(x[0])
