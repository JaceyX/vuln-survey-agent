"""论文挑选打分：把 goldenset/_SELECTION.md 的 10 项 QA 拆成"可自动算的 7 项 + 必须人判的 3 项"。

用途不是自动裁决（启发式当判据在本项目已经翻过车：三次自动清洗规则分别命中 18/2/0 处，全部不可靠），
而是给标注者一个**排序**和一个**边界集**：分高的先看、分低的抽检、边界样本双人复核。

可自动的部分：
  QA1 主题聚焦、QA3 方法描述、QA4 模型细节、QA5 指标定义、QA6 评测对象、QA8 可复现、QA10 发表形态
必须人判：QA2 目标对齐、QA7 实践贡献、QA9 新颖性
另加一列语料内被引入度（in_corpus_cites）：别的论文全文里引用了它的 arXiv/DOI 的次数。
这是全库可复算的"代表性"代理量，不受标注者主观影响。

用法：
  python scripts/selection_score.py
  python scripts/selection_score.py --out data/outputs/selection_scores.jsonl \
      --report data/outputs/selection_report.md
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402

PAPERS = config.CORPUS / "papers.jsonl"

RX_ARXIV = re.compile(r"arxiv[:\s]*([0-9]{4}\.[0-9]{4,5})", re.I)
RX_DOI = re.compile(r"10\.[0-9]{4,9}/[^\s\)\]\},;]+", re.I)

TOPIC_WORDS = (
    "vulnerab", "cve", "cwe", "patch", "fuzz", "bug", "sanitiz", "exploit",
    "memory safety", "program repair", "secure code", "defect",
)
MODEL_WORDS = (
    "codebert", "graphcodebert", "codet5", "gpt", "llama", "deepseek", "qwen",
    "mistral", "transformer", "bert", "rnn", "lstm", "gnn", "llm",
)
METRIC_WORDS = (
    "f1", "precision", "recall", "accuracy", "mrr", "map@", "pass@", "auc",
    "top-10", "top-1", "bleu", "recall@",
)
METHOD_PHRASES = (
    "we propose", "we present", "we introduce", "this paper presents",
    "we design", "we develop", "in this paper, we",
)
VENUE_HINTS = ("doi", "journal", "conference", "proceedings", "symposium", "transactions")


def load_papers(path: Path = PAPERS) -> list[dict]:
    """读语料。按 b"\\n" 切，不用 str.splitlines()——摘要里偶有 U+2028 等分隔符会把一行切成两半；
    坏行直接跳过（papers.jsonl 历史上出现过 Unterminated string）。"""
    out = []
    for raw in path.read_bytes().split(b"\n"):
        raw = raw.strip()
        if not raw:
            continue
        try:
            out.append(json.loads(raw.decode("utf-8")))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
    return out


def id_map(papers: list[dict]) -> dict[str, str]:
    m: dict[str, str] = {}
    for p in papers:
        if p.get("arxiv_id"):
            m["arxiv:" + str(p["arxiv_id"]).lower()] = p["paper_id"]
        if p.get("doi"):
            m["doi:" + str(p["doi"]).lower()] = p["paper_id"]
    return m


def in_degree(papers: list[dict]) -> collections.Counter:
    """语料内被引入度：别的论文全文里出现它的 arXiv 号 / DOI 就记一次。

    只数"谁引了它"，不数"它引了谁"；自己没有全文不影响这个值（影响的是别人被它引）。
    缺全文的论文（406 篇）是**分母损失**，不是零引用——报告里要在局限里写明。
    """
    ids = id_map(papers)
    cnt: collections.Counter = collections.Counter()
    for p in papers:
        text = p.get("fulltext") or ""
        if not text:
            continue
        me = p["paper_id"]
        for m in set(x.lower() for x in RX_ARXIV.findall(text)):
            pid = ids.get("arxiv:" + m)
            if pid and pid != me:
                cnt[pid] += 1
        for m in set(x.lower().rstrip(".") for x in RX_DOI.findall(text)):
            pid = ids.get("doi:" + m)
            if pid and pid != me:
                cnt[pid] += 1
    return cnt


def auto_checks(p: dict) -> dict[str, int]:
    """返回 {QA 名: -1/0/1}，只覆盖能自动判的 7 项。判不准的给 0 而不是 -1。"""
    title = (p.get("title") or "").lower()
    abstract = (p.get("abstract") or "").lower()
    full = (p.get("fulltext") or "").lower()
    head = title + " " + abstract

    checks: dict[str, int] = {}

    hits = sum(1 for w in TOPIC_WORDS if w in head)
    checks["QA1_relevance"] = 1 if hits >= 2 else (0 if hits == 1 else -1)

    method = any(s in abstract for s in METHOD_PHRASES) or "method" in full[:20000] or "approach" in full[:20000]
    checks["QA3_method"] = 1 if method and len(abstract) > 300 else (0 if method or len(abstract) > 300 else -1)

    model = sum(1 for w in MODEL_WORDS if w in full[:400000] or w in head)
    checks["QA4_model"] = 1 if model >= 2 else (0 if model == 1 else -1)

    metric = sum(1 for w in METRIC_WORDS if w in head or w in full[:400000])
    checks["QA5_metrics"] = 1 if metric >= 2 else (0 if metric == 1 else -1)

    data = any(w in head for w in ("dataset", "benchmark", "corpus")) and bool(re.search(r"\d", abstract))
    checks["QA6_subjects"] = 1 if data else 0

    repro = ("github.com" in full) or ("we release" in abstract) or ("open-source" in head)
    checks["QA8_repro"] = 1 if repro else 0

    has_doi = bool(p.get("doi"))
    venue = has_doi or any(w in full[:3000] for w in VENUE_HINTS)
    checks["QA10_venue"] = 1 if has_doi else (0 if venue else -1)

    return checks


def score(p: dict) -> tuple[int, dict[str, int]]:
    c = auto_checks(p)
    return sum(c.values()), c


def must_ids(goldenset: Path) -> set[str]:
    out: set[str] = set()
    for f in sorted(glob.glob(str(goldenset / "T*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        for facet in d.get("facets", []):
            for m in facet.get("must_cite", []):
                pid = m.get("paper_id") if isinstance(m, dict) else m
                if pid:
                    out.add(pid)
    return out


def auc(pos: list[float], neg: list[float]) -> float:
    """Mann-Whitney 版 AUC：随机取一对，正样本分高于负样本的概率（并列算 0.5）。"""
    if not pos or not neg:
        return float("nan")
    s = 0.0
    for x in pos:
        for y in neg:
            s += 1.0 if x > y else (0.5 if x == y else 0.0)
    return s / (len(pos) * len(neg))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(PAPERS))
    ap.add_argument("--goldenset", default=str(config.ROOT / "goldenset"))
    ap.add_argument("--out", default=str(config.OUTPUTS / "selection_scores.jsonl"))
    ap.add_argument("--report", default=str(config.OUTPUTS / "selection_report.md"))
    args = ap.parse_args()

    papers = load_papers(Path(args.corpus))
    indeg = in_degree(papers)
    must = must_ids(Path(args.goldenset))
    by_id = {p["paper_id"]: p for p in papers}

    rows = []
    for p in papers:
        total, checks = score(p)
        rows.append({
            "paper_id": p["paper_id"],
            "title": p.get("title"),
            "year": p.get("year"),
            "has_fulltext": bool(p.get("fulltext")),
            "doi": p.get("doi"),
            "in_corpus_cites": indeg.get(p["paper_id"], 0),
            "auto_score_7": total,
            "is_must": p["paper_id"] in must,
            **checks,
        })
    rows.sort(key=lambda r: (-r["auto_score_7"], -r["in_corpus_cites"]))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    mi = [r for r in rows if r["is_must"] and r["paper_id"] in by_id]
    ot = [r for r in rows if not r["is_must"]]

    def stat(xs, key):
        vals = [x[key] for x in xs]
        return (len(vals), st.mean(vals), sum(1 for v in vals if v > 0) / len(vals))

    lines = ["# 论文挑选打分报告", "",
             f"语料 {len(rows)} 篇（有全文 {sum(1 for r in rows if r['has_fulltext'])} 篇），"
             f"goldenset must 去重 {len(must)} 篇，其中落在语料内 {len(mi)} 篇。", "",
             "**口径**：`auto_score_7` 是 7 项可自动判 QA 的 −7~+7 分，只用于排序与预筛；"
             "终判要加 QA2/QA7/QA9 三项人工分，阈值仍是 8/10。分低不等于该删。", "",
             "## 一、代表性代理量：语料内被引入度", "",
             "| 组 | 篇数 | 平均被引入度 | >0 占比 |", "|---|---|---|---|",
             f"| must | {stat(mi,'in_corpus_cites')[0]} | {stat(mi,'in_corpus_cites')[1]:.2f} | {stat(mi,'in_corpus_cites')[2]:.2f} |",
             f"| 非 must | {stat(ot,'in_corpus_cites')[0]} | {stat(ot,'in_corpus_cites')[1]:.2f} | {stat(ot,'in_corpus_cites')[2]:.2f} |", "",
             f"AUC（must vs 非 must，按被引入度排序）= **{auc([r['in_corpus_cites'] for r in mi],[r['in_corpus_cites'] for r in ot]):.3f}**", "",
             "## 二、auto_score_7 的区分度", "",
             f"must 均值 {stat(mi,'auto_score_7')[1]:.2f} / 非 must 均值 {stat(ot,'auto_score_7')[1]:.2f}，"
             f"AUC = **{auc([r['auto_score_7'] for r in mi],[r['auto_score_7'] for r in ot]):.3f}**。", ""]

    # 边界集：must 里 auto 分落在中位附近的最值得双人复核
    if mi:
        med = st.median([r["auto_score_7"] for r in mi])
        boundary = [r for r in mi if abs(r["auto_score_7"] - med) <= 1]
        lines += ["## 三、边界集（建议双人复核，算 kappa 只算这批）", "",
                  f"以 must 的 auto 分中位数 {med:g} 为界，±1 分内共 {len(boundary)} 篇：", ""]
        for r in sorted(boundary, key=lambda x: -x["in_corpus_cites"])[:25]:
            lines.append(f"- `{r['paper_id']}`（auto {r['auto_score_7']}，被引 {r['in_corpus_cites']}）{r['title'][:90]}")

    lines += ["", "## 四、局限", "",
              "- 406 篇没有全文，只能被别人引、不能贡献引用计数，所以被引入度是**下限**；"
              "分年看也一样，2026 年的论文天然吃亏。",
              "- QA 自动项是词面启发式，中文/非常规写法会漏判，所以只排序不裁决。",
              "- `is_must` 是本项目单人标注的结果，用它来验证被引入度有循环论证成分："
              "这里只主张「选中的论文显著更常被引」，不主张「被引多就该选」。"]
    Path(args.report).write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"scored {len(rows)} papers -> {out}")
    print(f"report -> {args.report}")
    print(f"must={len(mi)}  non-must={len(ot)}")
    print(f"in_degree AUC={auc([r['in_corpus_cites'] for r in mi],[r['in_corpus_cites'] for r in ot]):.3f}")
    print(f"auto_score AUC={auc([r['auto_score_7'] for r in mi],[r['auto_score_7'] for r in ot]):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
