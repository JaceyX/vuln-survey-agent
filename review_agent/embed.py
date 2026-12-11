"""向量化：默认给一个可离线跑的哈希 embedder，正式指标必须换 bge-m3。

约定：
- HashingEmbedder 只用于跑通链路、写单元测试，**不能**用于报指标。
- BgeEmbedder 懒加载，缺依赖时抛清晰错误，提示装 sentence-transformers。
"""
from __future__ import annotations

import hashlib
import math
import os
import re

import numpy as np

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _l2(mat: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(mat, axis=1, keepdims=True)
    norm[norm == 0] = 1.0
    return mat / norm


class HashingEmbedder:
    """字符 3-gram + 词袋的确定性哈希，零依赖。dim=256 足够跑通。"""

    name = "hashing-256"

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _one(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        words = _TOKEN_RE.findall(text.lower())
        grams = [text[i : i + 3].lower() for i in range(max(0, len(text) - 2))]
        for token in words + grams:
            h = int(hashlib.blake2b(token.encode("utf-8"), digest_size=8).hexdigest(), 16)
            vec[h % self.dim] += 1.0 if token in words else 0.5
        # log 抑制高频词，效果比裸计数稳
        vec = np.log1p(vec)
        return vec

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return _l2(np.vstack([self._one(t) for t in texts]))


class BgeEmbedder:
    """bge 系列，本地加载。CPU 也能跑，但 bge-m3 在纯 CPU 上太慢，见 README 选择说明。

    max_seq_length 默认 256：片段平均 325 token，全量编码时截断到 256 token
    在 8 核 CPU 上从 7.7 texts/s 提到 28 texts/s（22 分钟 vs 80 分钟），
    dense 只当粗筛、关键词由 BM25 兜，实测对本项目的 Recall 影响可接受。
    """

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        device: str | None = None,
        max_seq_length: int | None = None,
        batch_size: int = 32,
        threads: int | None = None,
    ) -> None:
        try:
            import torch
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover - 环境相关
            raise RuntimeError(
                "需要 sentence-transformers：pip install sentence-transformers torch"
            ) from exc
        if threads:
            torch.set_num_threads(threads)
        self.model_name = model_name
        self.name = model_name.split("/")[-1]
        self.batch_size = batch_size
        self.model = SentenceTransformer(model_name, device=device or "cpu")
        if max_seq_length:
            self.model.max_seq_length = max_seq_length
        dim_fn = getattr(self.model, "get_embedding_dimension", None) or getattr(
            self.model, "get_sentence_embedding_dimension"
        )
        self.dim = int(dim_fn())

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        emb = self.model.encode(
            texts, normalize_embeddings=True, batch_size=self.batch_size, show_progress_bar=False
        )
        return np.asarray(emb, dtype=np.float32)


class FastEmbedEmbedder:
    """ONNX 版 bge（fastembed），给"内存不够跑 torch"的机器兜底。

    本机 commit 长期 80/82GB，torch 版 bge-small 在第一次 forward 就 OOM；
    fastembed 用 onnxruntime + int8，常驻 300MB 左右，代价是慢（约 6-10 条/秒）。
    """

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", threads: int = 8) -> None:
        try:
            from fastembed import TextEmbedding
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("需要 fastembed：pip install fastembed") from exc
        self.model_name = model_name
        self.name = "fastembed-" + model_name.split("/")[-1]
        self.model = TextEmbedding(model_name, threads=threads)
        self.dim = 384 if "small" in model_name else 1024

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        # 截断到 800 字符：片段平均 1755 字符，长尾对 dense 粗筛几乎无增益，
        # 但会让 ONNX 推理慢 2-3 倍。
        vecs = list(self.model.embed([t[:800] for t in texts], batch_size=16))
        return _l2(np.asarray(vecs, dtype=np.float32))


_CACHE: dict[str, object] = {}


def get_embedder(name: str | None = None):
    key = name or "hashing"
    if key in _CACHE:
        return _CACHE[key]
    if key in ("hashing", "", None):
        obj = HashingEmbedder()
    elif key.startswith("fastembed"):
        model = key.split(":", 1)[1] if ":" in key else "BAAI/bge-small-en-v1.5"
        obj = FastEmbedEmbedder(
            model if "/" in model else "BAAI/" + model,
            threads=int(os.getenv("RA_EMBED_THREADS", "8")),
        )
    elif key.startswith("bge"):
        full = key if "/" in key else "BAAI/" + key
        obj = BgeEmbedder(
            full,
            max_seq_length=int(os.getenv("RA_EMBED_MAX_TOKENS", "256")),
            batch_size=int(os.getenv("RA_EMBED_BATCH", "32")),
            threads=int(os.getenv("RA_EMBED_THREADS", "0")) or None,
        )
    else:
        raise ValueError(f"未知 embedder: {key}")
    _CACHE[key] = obj
    return obj


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
    return float(np.dot(a, b) / denom)


def entropy_bits(text: str) -> float:
    """粗略衡量文本信息量，用于切块时丢弃目录/致谢这类低信息段。"""
    words = _TOKEN_RE.findall(text.lower())
    if not words:
        return 0.0
    freq: dict[str, int] = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    n = len(words)
    return -sum((c / n) * math.log2(c / n) for c in freq.values())
