"""把每个主题拆成 4~5 个子问题（facet），must_cite 挂到 facet 上。

    python scripts/scaffold_facets.py            # 生成 facets 并重写 REVIEW.md
    python scripts/scaffold_facets.py --dry-run  # 只看分布，不写文件

为什么必须拆：一个类目名（如 "LLM-based vulnerability detection"）在 1000 篇语料里
能命中 180+ 篇同质论文，单查询 top20 只覆盖"最典型那一篇"，Recall@20 被结构性地锁在
0.1~0.2（见 data/outputs/w2_retrieval.md）。拆到子问题后，每个 facet 的 must 只需 2~4 篇，
指标才可能反映真实能力。

本脚本**只生成骨架**：facet 的 query 和候选分组由标题正则归类，`must_cite` 一律留空，
必须人工勾选后把 `status` 改成 frozen（反作弊三条见 _SPEC.md）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config

# 路线分类：命中哪条就归到哪个 facet。顺序有讲究，先具体的、后笼统的。
ROUTES: list[tuple[str, str, str, str]] = [
    ("F1", "检索增强 RAG / 知识注入", "retrieval augmented generation", r"\brag\b|retrieval|knowledge[- ]level|external knowledge|doc retriev"),
    ("F2", "图 / 程序依赖 / 代码表示", "graph code property graph", r"\bgnn\b|graph neural|code property graph|\bcpg\b|dataflow|program dependence|graph-based|abstract syntax"),
    ("F3", "prompt 与微调", "fine-tuning prompt", r"fine[- ]?tun|instruction|prompt|in-context|zero-shot|few-shot|chain[- ]of[- ]thought"),
    ("F4", "agent / 工具调用", "agent tool use", r"\bagent|agentic|tool[- ]use|multi-agent|autonomous"),
    ("F5", "基准与数据集", "benchmark dataset", r"benchmark|dataset|corpus|\bdata\b|bench|leak|contaminat"),
    ("F6", "二进制与跨架构", "binary firmware assembly", r"binary|firmware|assembly|stripped|cross-architecture"),
    ("F7", "静态分析与告警降噪", "static analysis false positive", r"static analy|false positive|alert|triage|taint|abstract interpret|sanitiz"),
    ("F8", "模糊测试", "coverage guided fuzzing", r"fuzz|coverage[- ]guided|afl"),
    ("F9", "补丁与修复", "patch program repair", r"program repair|patch|repair|fix|correctness"),
    ("F10", "定位与切片", "vulnerability localization slicing", r"localiz|slice|line[- ]level|function[- ]level|statement[- ]level"),
    ("F11", "复现与 PoC", "reproduction proof of concept", r"reproduc|proof[- ]of[- ]concept|\bpoc\b|crash"),
    ("F12", "优先级与风险评分", "risk prioritization severity", r"priorit|severity|cvss|epss|risk scor|threat"),
]

# 领域相关门槛：候选池里混进了"采购诚信""社会照护中的脆弱性"这类东西，
# 标题连一个安全/代码词都没有的直接标成噪声，不给人工增加阅读负担。
DOMAIN = re.compile(
    r"vulnerab|security|attack|exploit|patch|fuzz|malware|CWE|CVE|static analy|program|code|"
    r"software|binary|firmware|sanitiz|memory safety|LLM|language model|agent|smart contract|"
    r"dataset|benchmark|repair|bug|crash|taint|symbolic|neural|detect",
    re.I,
)

FACETS_PER_TOPIC = 4


def route_of(title: str) -> tuple[str, str, str] | None:
    for fid, label, en, pattern in ROUTES:
        if re.search(pattern, title, re.I):
            return fid, label, en
    return None


def is_domain(title: str) -> bool:
    return bool(DOMAIN.search(title))


def build_facets(topic: dict) -> list[dict]:
    domain_cands = [
        c for c in topic.get("candidates", []) if is_domain(c.get("title") or "")
    ]
    groups: "OrderedDict[str, dict]" = OrderedDict()
    for cand in domain_cands:
        hit = route_of(cand.get("title") or "")
        if not hit:
            continue
        fid, label, en = hit
        g = groups.setdefault(fid, {
            "facet_id": f"{topic['topic_id']}-{fid}", "route": label, "en": en, "suggested": [],
        })
        g["suggested"].append(cand)

    def brief(c: dict) -> dict:
        return {
            "paper_id": c["paper_id"],
            "title": c.get("title", ""),
            "year": c.get("year"),
            "cited_by_count": c.get("cited_by_count", 0),
        }

    # F0 = 主题主干：原样主题名当 query，候选按被引排。它是"这个方向最该被引到的 2-3 篇"，
    # 也是拆 facet 之后唯一能跟旧版 must 直接对比的一档。
    facets = [{
        "facet_id": f"{topic['topic_id']}-F0",
        "route": "主题主干",
        "query": topic["name"],
        "must_cite": [],
        "suggested": [brief(c) for c in domain_cands[:5]],
    }]

    # 路线拆解：只保留候选 >=2 条的路线，最多 3 条，避免生出"1 篇也算一个子问题"的假拆分
    picked = sorted(groups.values(), key=lambda g: -len(g["suggested"]))[: FACETS_PER_TOPIC - 1]
    for g in picked:
        if len(g["suggested"]) < 2:
            continue
        facets.append({
            "facet_id": g["facet_id"],
            "route": g["route"],
            "query": f"{topic['name']} {g['en']}",
            "must_cite": [],
            "suggested": [brief(c) for c in g["suggested"][:5]],
        })
    return facets


def render_review(topics: list[dict]) -> str:
    lines = [
        "# goldenset 勾选清单（facet 版）",
        "",
        "规则：每个 **facet** 里勾 2–4 篇填进同名 JSON 的 `facets[i].must_cite`，全部填完把 `status` 改成 `frozen` 并记日期。",
        "判断标准是“这个子问题上漏了这篇就算失败”，不要按被引数照抄。",
        "",
        "> 题目被拆成子问题的原因：一个类目名在语料里能命中 180+ 篇同质论文，单查询 Recall@20 被锁在 0.1–0.2，",
        "> 拆到子问题后每个 facet 只需 2–4 篇 must，指标才反映真实能力。证据见 `data/outputs/w2_retrieval.md`。",
        "",
    ]
    for t in topics:
        lines += [f"## {t['topic_id']} {t['name']}", f"{t.get('note','')}", ""]
        facets = t.get("facets", [])
        if not facets:
            lines += ["_（没有可用的 facet：候选池里没有领域相关论文，需要先扩语料）_", ""]
            continue
        for f in facets:
            lines += [f"### {f['facet_id']} · {f['route']}", f"query：`{f['query']}`", "",
                      "| 建议 | # | 年份 | 被引 | 标题 | paper_id |", "|---|---|---|---|---|---|"]
            prefill = set(f.get("prefill") or [])
            for i, c in enumerate(f["suggested"], 1):
                title = (c["title"] or "")[:80]
                star = "★" if c["paper_id"] in prefill else ""
                lines.append(
                    f"| {star} | {i} | {c.get('year') or '—'} | {c.get('cited_by_count') or 0} | {title} | `{c['paper_id']}` |"
                )
            lines.append("")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = config.ROOT / args.topics
    files = sorted(root.glob("T*.json"))
    if not files:
        sys.exit(f"{root} 下没有主题 JSON")

    topics = []
    for path in files:
        topic = json.loads(path.read_text(encoding="utf-8"))
        if topic.get("status") == "frozen":
            print(f"{topic['topic_id']} 已 frozen，跳过（冻结后不许改结构）")
            topics.append(topic)
            continue
        facets = build_facets(topic)
        topic["facets"] = facets
        topics.append(topic)
        if not args.dry_run:
            path.write_text(json.dumps(topic, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{topic['topic_id']}: {len(facets)} facets -> " + "，".join(f"{f['route']}({len(f['suggested'])})" for f in facets))

    if args.dry_run:
        print("\n--dry-run：没有写文件")
        return
    review = root / "REVIEW.md"
    review.write_text(render_review(topics), encoding="utf-8")
    print(f"\n已写 {review}")


if __name__ == "__main__":
    main()
