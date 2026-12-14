"""向量存储：本地 numpy 版（零依赖）与 Milvus 版（生产）同一接口。

LocalStore 用于 W1 跑通与单测；MilvusStore 用于 W2 之后的检索家数与规模验证。
两者都返回 [{chunk_id, paper_id, section, text, score, meta}]。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import config
from review_agent.jsonl import read_jsonl
from review_agent import embed as embed_mod


class LocalStore:
    """向量和元数据放内存，落盘为 .npy + .jsonl。百万级以内够用。"""

    kind = "local"

    def __init__(self, name: str = "local"):
        self.dir = config.INDEX / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.vectors: np.ndarray = np.zeros((0, 0), dtype=np.float32)
        self.records: list[dict] = []

    def build(self, records: list[dict], embedder=None, slice_size: int = 256) -> dict:
        """分批编码 + 断点续跑。

        这台机器实际只有 0.5GB 空闲内存（同时开着浏览器/IDE），一次性 encode 36668 条
        会在 forward 里 OOM（DefaultCPUAllocator 分配 48MB 失败）。所以：
        每 slice_size 条编码一次，每 2048 条落一次盘，崩了重跑能从断点接上。
        """
        embedder = embedder or embed_mod.get_embedder(config.EMBED_MODEL)
        part_vec = self.dir / "vectors.partial.npy"

        done = 0
        pieces: list[np.ndarray] = []
        if part_vec.exists():
            old = np.load(part_vec)
            want_dim = getattr(embedder, "dim", None)
            if want_dim and len(old) and old.shape[1] != want_dim:
                print(f"断点向量维度 {old.shape[1]} 与 embedder {want_dim} 不符，丢弃重来")
                part_vec.unlink()
            elif 0 < len(old) <= len(records):
                pieces.append(old)
                done = len(old)
                print(f"从断点续跑：已有 {done}/{len(records)} 条向量")

        import gc

        cur = done
        next_mark = (done // 2048 + 1) * 2048
        for start in range(done, len(records), slice_size):
            batch = [r["text"] for r in records[start : start + slice_size]]
            pieces.append(embedder.encode(batch))
            cur += len(batch)
            if cur >= next_mark or cur == len(records):
                np.save(part_vec, np.vstack(pieces))
                print(f"  {cur}/{len(records)} 已编码（{cur * 100 // len(records)}%）", flush=True)
                next_mark += 2048
            gc.collect()

        self.vectors = np.vstack(pieces) if pieces else np.zeros((0, 0), dtype=np.float32)
        self.records = records
        self.save()
        part_vec.unlink(missing_ok=True)
        return {"chunks": len(records), "dim": int(self.vectors.shape[1]) if len(records) else 0}

    def save(self) -> None:
        np.save(self.dir / "vectors.npy", self.vectors)
        (self.dir / "records.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in self.records), encoding="utf-8"
        )

    def load(self) -> "LocalStore":
        vec_path = self.dir / "vectors.npy"
        rec_path = self.dir / "records.jsonl"
        if not vec_path.exists():
            raise FileNotFoundError(f"索引不存在：{self.dir}，先跑 scripts/build_index.py")
        self.vectors = np.load(vec_path)
        self.records = read_jsonl(rec_path)
        return self

    def search(self, query_vec: np.ndarray, k: int = 20) -> list[dict]:
        if not len(self.records):
            return []
        scores = self.vectors @ query_vec.reshape(-1)
        top = np.argsort(-scores)[:k]
        out = []
        for idx in top:
            rec = dict(self.records[int(idx)])
            rec["score"] = float(scores[int(idx)])
            out.append(rec)
        return out


class MilvusStore:
    kind = "milvus"

    def __init__(self, collection: str | None = None, dim: int = 1024):
        try:
            import pymilvus
            from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, connections, utility
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("需要 pymilvus：pip install pymilvus") from exc
        self.pymilvus = pymilvus
        self.Collection = Collection
        self.CollectionSchema = CollectionSchema
        self.DataType = DataType
        self.FieldSchema = FieldSchema
        self.utility = utility
        connections.connect(alias="default", uri=config.MILVUS_URI)
        self.name = collection or config.COLLECTION
        self.dim = dim
        self.collection = None

    def _ensure(self) -> None:
        if self.collection is not None:
            return
        if self.utility.has_collection(self.name):
            self.collection = self.Collection(self.name)
            return
        F, D = self.FieldSchema, self.DataType
        fields = [
            F("chunk_id", D.VARCHAR, is_primary=True, max_length=256),
            F("paper_id", D.VARCHAR, max_length=128),
            F("section", D.VARCHAR, max_length=64),
            F("text", D.VARCHAR, max_length=65535),
            F("year", D.INT16),
            F("is_survey", D.BOOL),
            F("vector", D.FLOAT_VECTOR, dim=self.dim),
        ]
        self.collection = self.Collection(self.name, schema=self.CollectionSchema(fields))
        self.collection.create_index(
            "vector",
            {"index_type": "HNSW", "metric_type": "COSINE", "params": {"M": 16, "efConstruction": 200}},
        )

    def build(self, records: list[dict], embedder=None) -> dict:
        embedder = embedder or embed_mod.get_embedder(config.EMBED_MODEL)
        vectors = embedder.encode([r["text"] for r in records])
        self.dim = int(vectors.shape[1])
        self.load()
        # pymilvus 3.x 的 insert 走**列式**：外面是 7 个字段列表，不是一个行列表。
        # 按行传会报 "expect 7 list, got N"——这个分支以前从没跑过，第一次实跑就撞上了。
        cols = [
            [r["chunk_id"] for r in records],
            [r["paper_id"] for r in records],
            [r["section"] for r in records],
            [r["text"][:60000] for r in records],
            [int(r.get("year") or 0) for r in records],
            [bool(r.get("is_survey", False)) for r in records],
            [vec.tolist() for vec in vectors],
        ]
        self.collection.insert(cols)
        self.collection.flush()
        self.collection.load()
        return {"chunks": len(records), "dim": self.dim, "collection": self.name}

    def load(self) -> "MilvusStore":
        self._ensure()
        self.collection.load()
        return self

    def search(self, query_vec: np.ndarray, k: int = 20) -> list[dict]:
        self._ensure()
        res = self.collection.search(
            [query_vec.tolist()], "vector",
            {"metric_type": "COSINE", "params": {"ef": 64}},
            limit=k,
            output_fields=["chunk_id", "paper_id", "section", "text", "year", "is_survey"],
        )
        out = []
        for hit in res[0]:
            entity = hit.entity
            out.append({
                "chunk_id": entity.get("chunk_id"),
                "paper_id": entity.get("paper_id"),
                "section": entity.get("section"),
                "text": entity.get("text"),
                "year": entity.get("year"),
                "is_survey": entity.get("is_survey"),
                "score": float(hit.score),
            })
        return out


_CACHE: dict[str, object] = {}


def get_store(kind: str | None = None):
    kind = kind or config.STORE
    if kind in _CACHE:
        return _CACHE[kind]
    store = MilvusStore() if kind == "milvus" else LocalStore(config.INDEX_NAME)
    _CACHE[kind] = store
    return store
