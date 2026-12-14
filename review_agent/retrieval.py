"""混合检索：BM25（自实现，零依赖）+ dense + RRF 融合 + 可选重排。

W2 的三行对比表就是靠 baseline / hybrid / hybrid+rerank 三种配置跑出来的。
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter

import numpy as np

import config
from review_agent import embed as embed_mod
from review_agent.store import get_store

_TOKEN = re.compile(r"[a-z0-9_]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class BM25:
    """Okapi BM25，k1/b 用学术检索常见默认值。"""

    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = docs
        self.n = len(docs)
        self.avgdl = sum(len(d) for d in docs) / max(1, self.n)
        self.tf = [Counter(d) for d in docs]
        df: Counter = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log(1 + (self.n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for i, tf in enumerate(self.tf):
            dl = len(self.docs[i])
            s = 0.0
            for q in query:
                if q not in tf:
                    continue
                idf = self.idf.get(q, 0.0)
                freq = tf[q]
                s += idf * freq * (self.k1 + 1) / (freq + self.k1 * (1 - self.b + self.b * dl / max(1e-9, self.avgdl)))
            out.append(s)
        return out


def rrf(rank_lists: list[list[str]], k: int = 60) -> dict[str, float]:
    """Reciprocal Rank Fusion：只吃排名，不吃分数，天生免疫量纲问题。"""
    fused: dict[str, float] = {}
    for ranks in rank_lists:
        for pos, doc_id in enumerate(ranks):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + pos + 1)
    return fused


class Retriever:
    def __init__(self, store=None, embedder=None, reranker=None, title_boost: float = 6.0):
        self.store = store or get_store()
        self.store.load()
        self.embedder = embedder or embed_mod.get_embedder(config.EMBED_MODEL)
        self.records = list(getattr(self.store, "records", []))
        if not self.records:
            raise RuntimeError("本地索引为空；Milvus 模式请改用 dense_only=True 或先导出 records")
        # 轻量 BM25F：正文 BM25 + 标题整串命中的硬加成。
        # 加成只加在"查询词全部出现在标题里"的那些片段上，量级无关紧要、加不加很要紧：
        # 6 / 10 / 14 三档一位小数不差，但**关掉**会让 T01-F0 从 0.5 掉到 0.0
        # （全卷 @20 掉 0.0091）——那个 facet 唯独靠这条机制把标题全命中的 must 抬进 top20。
        # 所以保留默认开启，参数只用于消融复现。
        self.title_tokens = [set(tokenize(r.get("title", ""))) for r in self.records]
        self.bm25 = BM25([tokenize(r["text"]) for r in self.records])
        self.title_index: dict[str, set[int]] = {}
        for idx, toks in enumerate(self.title_tokens):
            for t in toks:
                self.title_index.setdefault(t, set()).add(idx)
        self.title_boost = title_boost
        self.reranker = reranker
        # 论文级稀疏索引（title + abstract）。片段级研究的是"这个 300 词的窗口像不像问题"，
        # 而评测问的是"这篇论文该不该出现"，两者粒度不同：摘要被切成 6 个片段后，
        # 每个片段只承载 1/6 的语义，稠密召回经常把整篇主题对的论文排到 30–100 名。
        # 补一层论文级 BM25 再融合，是唯一不增加延迟、不动索引的做法。
        self.paper_ids, self.paper_docs, self.paper_meta_by_id = self._build_paper_docs()
        self.paper_bm25 = BM25([tokenize(d) for d in self.paper_docs]) if self.paper_docs else None

    @property
    def all_chunk_ids(self) -> set[str]:
        """库里所有可被合法引用的 chunk_id。

        引用核验的"存在性"必须按整库判，不能按本次检索的 top20 判——
        后者会把"引用了库里真实存在、但不在本次 top20 的片段"算成编造，指标被系统性压低。
        """
        ids = {r.get("chunk_id") for r in self.records if r.get("chunk_id")}
        ids.update(f"{pid}#abstract" for pid in self.paper_ids)
        return ids

    def _build_paper_docs(self) -> tuple[list[str], list[str], dict[str, dict]]:
        """一篇论文一个文档：标题 + 摘要。摘要从语料 jsonl 读，读不到就退回片段首段。"""
        meta: dict[str, dict] = {}
        path = config.CORPUS / "papers.jsonl"
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    p = json.loads(line)
                except json.JSONDecodeError:
                    continue  # 语料里有损坏行，跳过即可（历史遗留）
                if p.get("paper_id"):
                    meta[p["paper_id"]] = p
        ids, docs, by_id = [], [], {}
        seen: set[str] = set()
        for rec in self.records:
            pid = rec.get("paper_id")
            if not pid or pid in seen:
                continue
            seen.add(pid)
            p = meta.get(pid, {})
            title = p.get("title") or rec.get("title") or ""
            abstract = p.get("abstract") or rec.get("text", "")[:1200]
            ids.append(pid)
            docs.append(f"{title} {abstract}")
            by_id[pid] = p or {"paper_id": pid, "title": title}
        return ids, docs, by_id

    # ---- 单路 ----
    def dense(self, query: str, k: int | None = None) -> list[dict]:
        k = k or config.TOP_K
        vec = self.embedder.encode([query])[0]
        return self.store.search(vec, k=k)

    def sparse(self, query: str, k: int | None = None) -> list[dict]:
        k = k or config.TOP_K
        q = tokenize(query)
        scores = np.asarray(self.bm25.scores(q), dtype=np.float32)
        if q and self.title_boost:
            # 查询词全部出现在标题里的片段，按这些词的 idf 之和给加成
            pools = [self.title_index.get(t, set()) for t in set(q)]
            covered = set.intersection(*pools) if pools else set()
            if covered:
                idf_sum = sum(self.bm25.idf.get(t, 0.0) for t in set(q))
                for idx in covered:
                    scores[idx] += self.title_boost * idf_sum
        order = np.argsort(-scores)[:k]
        out = []
        for idx in order:
            rec = dict(self.records[int(idx)])
            rec["score"] = float(scores[int(idx)])
            out.append(rec)
        return out

    # ---- 融合 ----
    def hybrid(self, query: str, k: int | None = None, pool: int | None = None) -> list[dict]:
        k = k or config.TOP_K
        # 修过一个静默 bug：原来 pool 默认 RERANK_TOP_N(50)，k 传 6000 也只融合 50 个片段，
        # 于是"加深候选池"这件事一直是空转（Recall 数字一模一样）。现在 pool 至少等于 k。
        pool = pool or max(config.RERANK_TOP_N, k)
        dense_hits = self.dense(query, k=pool)
        sparse_hits = self.sparse(query, k=pool)
        by_id = {h["chunk_id"]: h for h in dense_hits + sparse_hits}
        fused = rrf([[h["chunk_id"] for h in dense_hits], [h["chunk_id"] for h in sparse_hits]])
        ranked = sorted(fused.items(), key=lambda kv: -kv[1])[:pool]
        out = []
        for chunk_id, score in ranked:
            rec = dict(by_id[chunk_id])
            rec["score"] = score
            rec["score_kind"] = "rrf"
            out.append(rec)
        if self.reranker:
            out = self.reranker.rerank(query, out)
        return out[:k]

    def search_papers_multi(
        self,
        queries: list[str],
        k: int = 20,
        mode: str = "hybrid",
        chunk_pool: int = 600,
        rerank_pool: int = 0,
    ) -> list[dict]:
        """多查询版 paper 级检索：每个查询各召回一批论文，再按 RRF 融合。

        一个类目名（如 "LLM-based vulnerability detection"）在 1000 篇语料里
        能命中 180+ 篇同质论文，单查询的 top20 必然被"最新最像"的一批占满，
        覆盖不到 prompt / 微调 / RAG / 基准 这些不同路线。拆成子查询再融合，
        是让不同路线各有代表进 top-k 的唯一低成本办法。
        """
        lists: list[list[str]] = []
        by_pid: dict[str, dict] = {}
        for q in queries:
            papers = self.search_papers(q, k=max(k, 20), mode=mode, chunk_pool=chunk_pool)
            lists.append([p["paper_id"] for p in papers])
            for p in papers:
                by_pid.setdefault(p["paper_id"], p)
        fused = rrf(lists)
        ranked = sorted(fused.items(), key=lambda kv: -kv[1])
        out = []
        for pid, score in ranked[: max(k, rerank_pool or k)]:
            rec = dict(by_pid[pid])
            rec["score"] = score
            rec["score_kind"] = "rrf-multi"
            out.append(rec)
        if rerank_pool and self.reranker:
            head = self.reranker.rerank(queries[0], out[:rerank_pool])
            out = head + out[len(head):]
        return out[:k]

    def search(self, query: str, mode: str = "hybrid", k: int | None = None) -> list[dict]:
        if mode == "dense":
            return self.dense(query, k)
        if mode == "sparse":
            return self.sparse(query, k)
        return self.hybrid(query, k)

    def search_papers(
        self,
        query: str,
        k: int = 20,
        mode: str = "hybrid",
        pool_mult: int = 8,
        chunk_pool: int | None = None,
        rerank_pool: int = 0,
        agg: str = "max",
        paper_fuse: bool = True,
        paper_pool: int = 100,
    ) -> list[dict]:
        """论文级检索：片段召回 → 按 paper 聚合 →（可选）精排到 k 篇。

        直接取 k 个片段会被同一篇论文的相邻片段吃满：20 个片段可能只覆盖 5 篇论文，
        Recall@20 被结构性压低。所以先深挖 chunk_pool 个片段，按论文聚合，
        再交给 cross-encoder 精排（rerank_pool>0 时）。

        agg="max" 只看最高分片段（老口径，一篇长论文只有一个片段能说话）；
        agg="top3" 用前 3 个片段加权（1 / 0.5 / 0.25），让"多处命中"的论文浮上来。

        paper_fuse=True 时再叠一层论文级 BM25（title+abstract）做 RRF：片段级排序保留"局部
        最像"，论文级排序补"整篇主题对"，两者只吃排名不吃分数，不用调权重。
        """
        pool = chunk_pool or k * pool_mult
        hits = self.search(query, mode=mode, k=pool)

        # 论文级聚合：同一篇论文只留最高分片段当代表
        best: dict[str, dict] = {}
        order: list[str] = []
        for hit in hits:
            pid = hit["paper_id"]
            if pid not in best:
                best[pid] = hit
                order.append(pid)
            elif hit["score"] > best[pid]["score"]:
                best[pid] = hit
        papers = [best[pid] for pid in order]

        if agg == "top3" and hits:
            weights = (1.0, 0.5, 0.25)
            # 逐论文收集前 3 个片段分数（hits 已按分数降序）
            top: dict[str, list[float]] = {}
            for hit in hits:
                lst = top.setdefault(hit["paper_id"], [])
                if len(lst) < 3:
                    lst.append(hit["score"])
            for p in papers:
                lst = top.get(p["paper_id"], [])
                p["score"] = sum(s * w for s, w in zip(lst, weights))
            papers.sort(key=lambda p: -p["score"])

        if paper_fuse and self.paper_bm25 is not None and papers:
            depth = max(paper_pool, k)
            q_tokens = tokenize(query)
            sc = np.asarray(self.paper_bm25.scores(q_tokens), dtype=np.float32)
            if sc.size and float(sc.max()) > 0:
                order_i = np.argsort(-sc)[:depth]
                paper_hits = [self.paper_ids[int(i)] for i in order_i]
                chunk_rank = [p["paper_id"] for p in papers][:depth]
                fused_p = sorted(rrf([chunk_rank, paper_hits]).items(), key=lambda kv: -kv[1])
                by_pid = {p["paper_id"]: p for p in papers}
                merged: list[dict] = []
                for pid, score in fused_p:
                    rec = by_pid.get(pid)
                    if rec is None:
                        # 只有论文级召回命中、片段级没进榜：用摘要造一条最小记录，
                        # 保证下游拿得到 title/text，citation 走 #abstract 后缀。
                        meta = self.paper_meta_by_id.get(pid, {})
                        rec = {
                            "paper_id": pid,
                            "chunk_id": f"{pid}#abstract",
                            "title": meta.get("title", ""),
                            "year": meta.get("year"),
                            "section": "abstract",
                            "text": (meta.get("abstract") or "")[:1200],
                        }
                    else:
                        rec = dict(rec)
                    rec["score"] = score
                    rec["score_kind"] = "rrf-paper"
                    merged.append(rec)
                papers = merged

        if rerank_pool and self.reranker and papers:
            head = self.reranker.rerank(query, papers[: max(rerank_pool, k)])
            rest = papers[len(head):]
            papers = head + rest
        return papers[:k]


class CrossEncoderReranker:
    """bge-reranker-v2-m3。没装依赖时不要实例化，Retriever 会跳过重排。"""

    def __init__(self, model_name: str = "BAAI/bge-reranker-v2-m3"):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model_name)

    def rerank(self, query: str, hits: list[dict]) -> list[dict]:
        if not hits:
            return hits
        pairs = [(query, h["text"]) for h in hits]
        scores = self.model.predict(pairs)
        for hit, score in zip(hits, scores):
            hit["rerank_score"] = float(score)
        return sorted(hits, key=lambda h: -h["rerank_score"])


def get_reranker(model_name: str | None = None):
    name = model_name if model_name is not None else config.RERANK_MODEL
    if not name:
        return None
    if name.startswith("fastembed"):
        model = name.split(":", 1)[1] if ":" in name else "BAAI/bge-reranker-base"
        return FastEmbedReranker(model if "/" in model else "BAAI/" + model)
    return CrossEncoderReranker(name)


class FastEmbedReranker:
    """ONNX 版 cross-encoder（fastembed），本机 torch 跑不动时的替代。"""

    def __init__(self, model_name: str = "BAAI/bge-reranker-base", threads: int = 8, batch_size: int = 4):
        try:
            from fastembed.rerank.cross_encoder import TextCrossEncoder
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("需要 fastembed：pip install fastembed") from exc
        self.model = TextCrossEncoder(model_name, threads=threads)
        self.batch_size = batch_size

    def rerank(self, query: str, hits: list[dict]) -> list[dict]:
        if not hits:
            return hits
        # 本机 commit 吃紧：batch=4 + 600 字符截断，默认 batch=64/1500 字符会申请 800MB 连续缓冲区直接 OOM
        doc_texts = [h["text"][:600] for h in hits]
        scores = list(self.model.rerank(query, doc_texts, batch_size=self.batch_size))
        for hit, score in zip(hits, scores):
            hit["rerank_score"] = float(score)
        return sorted(hits, key=lambda h: -h["rerank_score"])
