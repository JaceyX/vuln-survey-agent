"""六阶段编排：分解 → 并行精读 → 聚合 → 写作 → 审稿回环。

这一步先用纯 Python 串起来（可单测、可离线），W3 再换成 A2A 远程 Agent：
每个阶段函数就是未来一个 Agent 的边界，签名不要改。
"""
from __future__ import annotations

import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import config
from review_agent import llm, metrics
from review_agent.retrieval import Retriever

PLAN_TEMPLATE = [
    "{topic} 的检测方法与代表性工作",
    "{topic} 常用数据集与评测口径",
    "{topic} 的修复与缓解策略",
    "{topic} 现有方法的局限与失效场景",
]


@dataclass
class Trace:
    steps: list[dict] = field(default_factory=list)
    tokens: int = 0

    def add(self, stage: str, ms: float, tokens: int = 0, note: str = "") -> None:
        self.steps.append({"stage": stage, "ms": round(ms, 1), "tokens": tokens, "note": note})
        self.tokens += tokens

    def dump(self) -> dict:
        return {"steps": self.steps, "tokens": self.tokens, "total_ms": round(sum(s["ms"] for s in self.steps), 1)}


def plan_queries(topic: str, trace: Trace) -> list[str]:
    """把主题拆成 3–5 个可独立检索的子问题。"""
    t0 = time.time()
    if llm.is_online():
        reply = llm.chat([
            {"role": "system", "content": "你是研究规划助手，只输出 JSON。"},
            {"role": "user", "content": (
                f"主题：{topic}\n拆成 4 个互不依赖、可各自检索的子问题，"
                '输出 {"queries": ["...", "..."]}。每个不超过 15 个英文词。'
            )},
        ])
        data = llm.as_json(reply["text"], {"queries": []})
        queries = [q for q in data.get("queries", []) if q]
        trace.add("plan", (time.time() - t0) * 1000, reply["tokens"], f"{len(queries)} queries")
        if queries:
            return queries
    queries = [t.format(topic=topic) for t in PLAN_TEMPLATE]
    trace.add("plan", (time.time() - t0) * 1000, 0, "template fallback")
    return queries


_LEAD_NOISE = re.compile(r"^\s*(\d+(\.\d+)*\.?|[ivxIVX]+\.)\s*")
_HEAD_WORDS = re.compile(r"^\s*(abstract|introduction|related work|background|method|approach|results|evaluation|experiments?|discussion|conclusion)\b[\s:.\-]*", re.I)


def _first_claim(text: str, min_chars: int = 70) -> str:
    """从片段里挑一句能当结论的话：去掉编号和章节名开头，太短就顺延到下一句。"""
    body = re.sub(r"\s+", " ", text).strip()
    body = _HEAD_WORDS.sub("", _LEAD_NOISE.sub("", body))
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", body) if len(s) >= min_chars]
    return (sentences[0] if sentences else body)[:240]


def read_one(query: str, retriever: Retriever, k: int = 6) -> dict:
    """单个子问题的精读：检索 → 去重到论文级 → 抽结论。"""
    t0 = time.time()
    hits = retriever.search(query, mode="hybrid", k=k * 3)
    seen, picked = set(), []
    for hit in hits:
        if hit["paper_id"] in seen:
            continue
        seen.add(hit["paper_id"])
        picked.append(hit)
        if len(picked) >= k:
            break

    if llm.is_online():
        context_text = "\n\n".join(
            f"[{h['chunk_id']}] {h['text'][:1200]}" for h in picked
        )
        reply = llm.chat([
            {"role": "system", "content": "你是论文精读助手。只根据给定片段作答，不得引入外部知识。"},
            {"role": "user", "content": (
                f"子问题：{query}\n片段：\n{context_text}\n\n"
                '输出 JSON {"claims": [{"claim": "...", "evidence": "chunk_id", "polarity": "positive|negative"}]}，'
                "最多 4 条，每条必须挂 evidence。"
            )},
        ])
        data = llm.as_json(reply["text"], {"claims": []})
        return {
            "query": query,
            "claims": data.get("claims", []),
            "ms": (time.time() - t0) * 1000,
            "tokens": reply["tokens"],
            "papers": [h["paper_id"] for h in picked],
        }

    # 离线：用片段里第一句完整话当 claim，保证流水线与引用核验可测
    claims = []
    for hit in picked[:3]:
        claims.append({"claim": _first_claim(hit["text"]), "evidence": hit["chunk_id"], "polarity": "positive"})
    return {
        "query": query,
        "claims": claims,
        "ms": (time.time() - t0) * 1000,
        "tokens": 0,
        "papers": [h["paper_id"] for h in picked],
    }


_SEM: threading.BoundedSemaphore | None = None


def _semaphore() -> threading.BoundedSemaphore:
    global _SEM
    if _SEM is None:
        _SEM = threading.BoundedSemaphore(max(1, config.LLM_CONCURRENCY))
    return _SEM


def read_parallel(queries: list[str], retriever: Retriever, trace: Trace, workers: int | None = None) -> list[dict]:
    """并行精读，但在 LLM 调用外挂一个信号量。

    早先只限线程数（4），一跑 55 个 facet 就零星 429：线程数和 API 的并发配额不是一回事，
    重试退避在 llm 层，并发上限必须在这一层。离线（MockLLM）不走网络，信号量只会让它变慢，
    所以只在在线时生效。
    """
    t0 = time.time()
    workers = workers or max(1, config.LLM_CONCURRENCY)
    gate = _semaphore() if llm.is_online() else None

    def one(query: str) -> dict:
        if gate is None:
            return read_one(query, retriever)
        with gate:
            return read_one(query, retriever)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, queries))
    trace.add(
        "read", (time.time() - t0) * 1000,
        sum(r["tokens"] for r in results),
        f"{len(queries)} sub-questions, {sum(len(r['claims']) for r in results)} claims",
    )
    return results


_NEG = re.compile(r"\b(no improvement|fail(s|ed)? to|does not|cannot|limited|degrad|worse)\b", re.I)
_POS = re.compile(r"\b(outperform|improve[sd]?|effective|better|achiev)\b", re.I)


def synthesize(readings: list[dict], trace: Trace) -> dict:
    """合并证据、去重、标冲突。冲突不消解，并列呈现——这本身就是结论。"""
    t0 = time.time()
    claims: list[dict] = []
    seen = set()
    for reading in readings:
        for claim in reading.get("claims", []):
            key = (claim.get("evidence"), re.sub(r"\W+", "", claim.get("claim", "").lower())[:80])
            if key in seen:
                continue
            seen.add(key)
            polarity = claim.get("polarity")
            if polarity not in ("positive", "negative"):
                text = claim.get("claim", "")
                polarity = "negative" if _NEG.search(text) else "positive" if _POS.search(text) else "neutral"
            claims.append({**claim, "polarity": polarity, "query": reading["query"]})

    # 先把"问过的子问题"全部建好键，再往里填。早先只按 claim 反建 by_topic，
    # 一个子问题如果一条 claim 都没捞到，它连名字都不会出现——审稿器算覆盖度时
    # 只看得见有证据的那些，thin_coverage 里的"具体子问题"永远空，补检索等于没写。
    by_topic: dict[str, list[dict]] = {}
    for reading in readings:
        by_topic.setdefault(reading.get("query", ""), [])
    for claim in claims:
        by_topic.setdefault(claim["query"], []).append(claim)

    conflicts = []
    for topic, group in by_topic.items():
        pos = [c for c in group if c["polarity"] == "positive"]
        neg = [c for c in group if c["polarity"] == "negative"]
        if pos and neg:
            conflicts.append({"topic": topic, "positive": pos[:2], "negative": neg[:2]})

    trace.add("synthesize", (time.time() - t0) * 1000, 0, f"{len(claims)} claims, {len(conflicts)} conflicts")
    return {"claims": claims, "by_topic": by_topic, "conflicts": conflicts, "papers": sorted({r for rd in readings for r in rd.get("papers", [])})}


def _evidence_payload(claims: list[dict], budget: int | None = None) -> tuple[str, int]:
    """按整条 claim 组装证据 JSON，返回（文本，被丢弃的条数）。

    早先是 `json.dumps(claims)[:12000]`——那段 JSON 一旦被切断就是坏的，模型照样往下写，
    而截断点之后的证据（常常是后几个子问题）等于不存在。现在只送 claim / evidence / query /
    polarity 四个字段，能装多少装多少，装不下的整条丢弃并显式告诉模型，JSON 永远可解析。
    """
    budget = config.WRITE_EVIDENCE_CHARS if budget is None else budget
    picked: list[dict] = []
    size = 0
    for claim in claims:
        item = {
            "claim": (claim.get("claim") or "")[:400],
            "evidence": claim.get("evidence", ""),
            "query": claim.get("query", ""),
            "polarity": claim.get("polarity", ""),
        }
        piece = len(json.dumps(item, ensure_ascii=False)) + 1
        if picked and size + piece > budget:
            continue  # 装不下的整条丢弃，绝不把 JSON 从中间切断
        picked.append(item)
        size += piece
    dropped = len(claims) - len(picked)
    return json.dumps({"claims": picked}, ensure_ascii=False), dropped


def write_review(topic: str, synthesis: dict, trace: Trace) -> dict:
    """按子问题组织章节；每条结论后强制挂引用。"""
    t0 = time.time()
    evidence_text, dropped = _evidence_payload(synthesis["claims"])
    if llm.is_online():
        outline = "\n".join(f"- {t}" for t in synthesis["by_topic"])
        reply = llm.chat([
            {"role": "system", "content": "你是综述写作助手。每条结论后必须原样保留 [chunk_id] 引用，不得编造。"},
            {"role": "user", "content": (
                f"主题：{topic}\n结构：\n{outline}\n证据：\n"
                + evidence_text
                + (f"\n（另有 {dropped} 条证据因篇幅未列出，不要凭印象补写。）" if dropped else "")
                + "\n写 600–900 字中文综述，按子问题分节，保留引用标记。"
                + "\n硬性要求：每个分节至少 2 处 [chunk_id] 引用，直接抄证据里的 id；"
                  "不允许出现没有任何引用的结论句；没有证据支撑的话不要写。"
                + (
                    "\n另有一条硬性要求：本轮检测到相互矛盾的结论，正文必须单列一节标题含“结论冲突”，"
                    "把正反结论并列写出来（各自挂引用），不要替它们下判断。冲突如下：\n"
                    + json.dumps(synthesis["conflicts"], ensure_ascii=False)[:3000]
                    if synthesis.get("conflicts") else ""
                )
            )},
        ])
        text, tokens = reply["text"], reply["tokens"]
    else:
        parts = [f"# {topic} 研究综述（草稿）\n"]
        for sub, group in synthesis["by_topic"].items():
            parts.append(f"## {sub}")
            for claim in group[:3]:
                parts.append(f"- {claim['claim']} [{claim['evidence']}]")
            parts.append("")
        if synthesis["conflicts"]:
            parts.append("## 结论冲突")
            for item in synthesis["conflicts"]:
                parts.append(f"- {item['topic']}：存在不一致结论，需按数据集与设定分别看待。")
        text, tokens = "\n".join(parts), 0

    trace.add("write", (time.time() - t0) * 1000, tokens, f"{len(text)} chars, evidence {len(evidence_text)} chars, dropped {dropped}")
    return {"draft": text, "tokens": tokens, "dropped_evidence": dropped}


def review(draft: str, synthesis: dict, trace: Trace, valid_chunk_ids: set[str] | None = None) -> dict:
    """审稿：引用是否真实、是否有出处的、覆盖是否够、是否漏了冲突。返回问题清单。

    两种"引用不对"必须分开，早先它们共用一个名字 invalid_citation，于是审稿器和
    评测报告说的不是同一件事：

    - invalid_citation：chunk_id 在库里根本不存在（编造）。判据是整库（`all_chunk_ids`），
      与 `metrics.citation_stats` 完全同一口径——这是评测报告里 pass_rate 1.000 那个指标。
    - ungrounded_citation：chunk_id 存在，但不是本轮喂给 writer 的证据。它不算编造，
      却说明这条结论没有本次检索的支撑。只能在这里判，评测侧看不到"给过什么"。

    valid_chunk_ids 传 None 时（远程 reviewer 服务拿不到整库）只判 grounded，不报 invalid——
    宁可不判，也不能把"没检查"说成"检查通过"。
    """
    t0 = time.time()
    cited = metrics.CITE_RE.findall(draft)
    evidence = {c["evidence"] for c in synthesis.get("claims", [])}
    exists = (lambda c: c in valid_chunk_ids) if valid_chunk_ids is not None else (lambda c: True)
    invalid = [c for c in cited if not exists(c)]
    ungrounded = [c for c in cited if exists(c) and c not in evidence]
    coverage = {sub: len(group) for sub, group in synthesis.get("by_topic", {}).items()}
    # 门槛定在"有证据"而不是"证据多"：mock/首轮常见 1 条，硬要 2 条会让降级变成常态，
    # 降级一多就没人看降级标记了。真要加严，改这里并在报告里写清口径。
    thin = [sub for sub, n in coverage.items() if n == 0]
    if len(synthesis.get("claims", [])) < 4:
        thin.append("全部子问题（总证据 <4 条）")
    missing_conflict = bool(synthesis.get("conflicts")) and "冲突" not in draft

    issues = []
    if not cited:
        # 真实模型实测出来的失败模式：整篇没挂一个引用。这比"引用错"更隐蔽——
        # 通过率会被算成"没测"而不是"0"，读者也看不出结论没有出处。
        issues.append({"type": "no_citations", "detail": f"{len(draft)} chars, 0 citations"})
    if invalid:
        issues.append({"type": "invalid_citation", "detail": invalid[:5]})
    if ungrounded:
        issues.append({"type": "ungrounded_citation", "detail": ungrounded[:5]})
    if thin:
        issues.append({"type": "thin_coverage", "detail": thin})
    if missing_conflict:
        issues.append({"type": "missing_conflict", "detail": "存在冲突结论但正文未呈现"})

    trace.add("review", (time.time() - t0) * 1000, 0, f"{len(issues)} issues")
    return {
        "issues": issues,
        "cited": cited,
        "invalid": invalid,
        "ungrounded": ungrounded,
        "existence_checked": valid_chunk_ids is not None,
        "coverage": coverage,
    }


_SENTINEL_PREFIX = "全部子问题"


def supplement_queries(thin_detail: list[str], known: set[str]) -> list[str]:
    """把"证据太薄"的子问题变成补检索查询，最多两条且必须是真子问题。

    早先直接 `q + " (survey)"`，两个坑：`thin_detail` 里有一条是哨兵文案
    "全部子问题（总证据 <4 条）"，拿它当查询去检索只会捞回噪声；
    补进来的名字又混进 `queries`，下一轮把旧查询整批重跑。
    """
    out = []
    for name in thin_detail:
        if not name or name.startswith(_SENTINEL_PREFIX) or name + " (survey)" in known:
            continue
        out.append(f"{name} (survey)")
        if len(out) == 2:
            break
    return out


def run(topic: str, retriever: Retriever, k_per_query: int = 6) -> dict:
    """跑完整条链路，最多两轮审稿回环（第三轮降级并标记证据不足）。"""
    trace = Trace()
    queries = plan_queries(topic, trace)

    draft, review_result, rounds = "", {}, 0
    readings: list[dict] = []
    extra: list[str] = []
    for rounds in range(1, 3):
        todo = [q for q in queries + extra if q not in {r["query"] for r in readings}]
        if todo:
            readings += read_parallel(todo, retriever, trace)
        synthesis = synthesize(readings, trace)
        draft = write_review(topic, synthesis, trace)["draft"]
        review_result = review(draft, synthesis, trace, retriever.all_chunk_ids)
        if not review_result["issues"]:
            break
        # 有缺口：只补"覆盖不足"的那一两个子问题，且只读新查询。
        # 早先是把补的名字拼进 queries 再整批重跑，第二轮成本翻倍、旧证据原样重算一遍。
        # 最后一轮不再排新查询：排了也读不到，只会让 supplemented 里出现没跑过的名字。
        thin = [i for i in review_result["issues"] if i["type"] == "thin_coverage"]
        if thin and rounds < 2:
            known = set(queries + extra)
            extra += [q for q in supplement_queries(thin[0]["detail"], known) if q not in known]

    degraded = bool(review_result.get("issues"))
    if degraded:
        draft += "\n\n> 审稿未通过：以上结论证据不足，仅作方向参考。\n"

    return {
        "topic": topic,
        "draft": draft,
        "queries": queries + extra,
        "planned": queries,
        "supplemented": extra,
        "synthesis": synthesis,
        "review": review_result,
        "rounds": rounds,
        "degraded": degraded,
        "trace": trace.dump(),
    }
