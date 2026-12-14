"""评测指标：全部可复算，不许出现"平均分 4.2"这种没法追的口径。

指标：
- recall_at_k      关键论文召回率（按主题平均）
- mrr              平均倒数排名，衡量"关键论文排多前"
- must_coverage    成品级：最终文章里覆盖了几成 must（与 recall@k 差三道环节）
- citation_stats   引用存在性通过率（只判 chunk_id 在不在库里）
- grounded_rate    引用落没落在本次提供给模型的那批 chunk 里
- coverage         覆盖度：每个子问题的 claim 数

引用有两个不同的错，别混：
- 不存在（编造）：`citation_stats` 判，判据是整库 `all_chunk_ids`
- 存在但没给出处：`grounded_rate` / `pipeline.review` 判，判据是本轮证据
CITE_RE 是全项目唯一的引用正则在定义处，pipeline 直接引用它。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CITE_RE = re.compile(r"\[([A-Za-z0-9_.:\-/]+#[a-z]+#\d+)\]")


def recall_at_k(retrieved_ids: list[str], must_cite: list[str], k: int = 20) -> float:
    if not must_cite:
        return 0.0
    top = set(retrieved_ids[:k])
    hit = sum(1 for pid in must_cite if pid in top)
    return round(hit / len(must_cite), 4)


def mrr(retrieved_ids: list[str], must_cite: list[str]) -> float:
    if not must_cite:
        return 0.0
    must = set(must_cite)
    for rank, pid in enumerate(retrieved_ids, start=1):
        if pid in must:
            return round(1.0 / rank, 4)
    return 0.0


def dedupe_ids(ids: list[str]) -> list[str]:
    """检索结果按 paper 级去重，保留首次出现顺序。"""
    seen, out = set(), []
    for pid in ids:
        if pid not in seen:
            seen.add(pid)
            out.append(pid)
    return out


def citation_stats(draft: str, valid_chunk_ids: set[str]) -> dict:
    cited = CITE_RE.findall(draft)
    total = len(cited)
    if total == 0:
        # 一条引用都没写 ≠ 引用全错。这里必须给 None：早先返回 0.0，
        # 把"模型根本没挂引用"算成"核验通过率 0%"，聚合时会把真实通过率往下拽。
        return {"total": 0, "invalid": 0, "pass_rate": None, "invalid_ids": []}
    invalid = [c for c in cited if c not in valid_chunk_ids]
    return {
        "total": total,
        "invalid": len(invalid),
        "pass_rate": round(1 - len(invalid) / total, 4),
        "invalid_ids": invalid[:10],
    }


def grounded_rate(draft: str, provided_chunk_ids: set[str]) -> float | None:
    """引用里有多大比例落在"本轮给模型看过的那批 chunk"内。

    与 citation_stats 互补：那里判"是不是编的"，这里判"是不是凭空挂的"。
    一条引用都没写时返回 None——没写不等于全错，跟 citation_stats 保持一致。
    """
    cited = CITE_RE.findall(draft)
    if not cited:
        return None
    hits = sum(1 for c in cited if c in provided_chunk_ids)
    return round(hits / len(cited), 4)


def paper_id_of(chunk_id: str) -> str:
    """chunk_id = paper_id#section#i —— 取回论文 id，用于"论文级"统计。"""
    return chunk_id.split("#", 1)[0]


def must_coverage(draft: str, must_cite: list[str]) -> float | None:
    """最终文章里覆盖了几成"必须引用"的论文——成品级指标，不是检索级。

    `recall_at_k` 问的是"检索 top-k 里有没有"，这里问的是"写进正文了没有"：
    两者中间还隔着 reader 抽 claim、synthesizer 合并、writer 落笔三道可能丢论文的环节。
    一条引用都没有时返回 None：没写不等于全没覆盖，跟 citation_stats 保持一致。
    """
    if not must_cite:
        return None
    cited = {paper_id_of(c) for c in CITE_RE.findall(draft)}
    if not cited:
        return None
    hit = sum(1 for pid in must_cite if pid in cited)
    return round(hit / len(must_cite), 4)


def evaluate_topic(topic: dict, retrieved_ids: list[str], draft: str, valid_chunk_ids: set[str]) -> dict:
    ids = dedupe_ids(retrieved_ids)
    return {
        "topic_id": topic["topic_id"],
        "recall@10": recall_at_k(ids, topic.get("must_cite", []), 10),
        "recall@20": recall_at_k(ids, topic.get("must_cite", []), 20),
        "mrr": mrr(ids, topic.get("must_cite", [])),
        "citations": citation_stats(draft, valid_chunk_ids),
        "must_coverage": must_coverage(draft, topic.get("must_cite", [])),
        "must_cite": len(topic.get("must_cite", [])),
    }


def aggregate(rows: list[dict]) -> dict:
    if not rows:
        return {}
    n = len(rows)
    with_cites = [r for r in rows if r["citations"]["total"] and r["citations"]["pass_rate"] is not None]
    covered = [r["must_coverage"] for r in rows if r.get("must_coverage") is not None]
    return {
        "topics": n,
        "recall@10": round(sum(r["recall@10"] for r in rows) / n, 4),
        "recall@20": round(sum(r["recall@20"] for r in rows) / n, 4),
        "mrr": round(sum(r["mrr"] for r in rows) / n, 4),
        # 没跑生成时不该显示 0.0，那是"没测"不是"全错"；一条引用都没挂的草稿也不参与平均
        "citation_pass_rate": (
            round(sum(r["citations"]["pass_rate"] for r in with_cites) / len(with_cites), 4)
            if with_cites else None
        ),
        "must_coverage": round(sum(covered) / len(covered), 4) if covered else None,
        "topics_with_citations": len(with_cites),
    }


def load_goldenset(path: str | Path) -> list[dict]:
    """goldenset 目录下每条一个 JSON：{topic_id, name, must_cite[], evidence[], note}"""
    path = Path(path)
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(path.glob("*.json"))]


def to_markdown(report: dict, path: str | Path) -> Path:
    path = Path(path)
    lines = ["# 评测报告", "", "| 指标 | 值 |", "|---|---|"]
    for key, value in report.items():
        lines.append(f"| {key} | {value} |")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
