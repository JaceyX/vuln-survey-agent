"""离线演示：不用网、不装模型，跑完整链路并出报告。

    python scripts/demo_offline.py

它做的事：
1) 生成 8 篇合成论文（含 1 条重复，用来验证去重）
2) 切块 → 本地向量索引 → 混合检索
3) 用 2 个主题的关键论文集算 Recall@k / MRR
4) 跑六阶段流水线（MockLLM），审稿检查引用
5) 打印结果并写 data/outputs/demo_report.md

注意：这里的向量是哈希 embedder，**指标只证明链路通，不能写进简历**。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.chunk import chunk_paper
from review_agent.dedupe import dedupe
from review_agent.pipeline import run
from review_agent.retrieval import Retriever
from review_agent.store import LocalStore

SYNTH = [
    {
        "paper_id": "arxiv:2401.00001",
        "arxiv_id": "2401.00001",
        "title": "Large Language Models for Vulnerability Detection: A Benchmark Study",
        "year": 2024,
        "abstract": "We benchmark large language models on vulnerability detection across four datasets and find substantial gaps under distribution shift.",
        "fulltext": (
            "Abstract\nWe benchmark large language models on vulnerability detection across four datasets and find substantial gaps under distribution shift.\n"
            "Introduction\nVulnerability detection has long relied on static analysis rules, which suffer from high false positive rates on modern codebases.\n"
            "Method\nWe prompt four instruction tuned models with function level context and evaluate binary classification accuracy.\n"
            "Results\nLLM detectors outperform static analyzers by 9 points in F1 on the PrimeVul benchmark but degrade sharply on unseen projects.\n"
            "Discussion\nPerformance drops of up to 22 points suggest memorization rather than reasoning about data flow.\n"
            "Conclusion\nBenchmarks must include project level splits to avoid inflated results.\n"
        ),
        "cwe": ["CWE-119"],
        "source": "arxiv",
    },
    {
        "paper_id": "arxiv:2401.00002",
        "arxiv_id": "2401.00002",
        "title": "Data Leakage in Vulnerability Detection Datasets: Measurement and Mitigation",
        "year": 2024,
        "abstract": "We quantify duplicate functions across train and test splits in widely used vulnerability datasets, finding leakage rates above 30 percent.",
        "fulltext": (
            "Abstract\nWe quantify duplicate functions across train and test splits in widely used vulnerability datasets, finding leakage rates above 30 percent.\n"
            "Method\nWe apply MinHash near duplicate detection to five public datasets and recompute reported baselines.\n"
            "Results\nAfter deduplication, three published methods lose between 8 and 19 F1 points, and one falls below the static analysis baseline.\n"
            "Discussion\nLeakage inflates results because near duplicate functions share vulnerable patterns that models memorize.\n"
            "Conclusion\nDataset splits must be deduplicated at the function and project level before reporting numbers.\n"
        ),
        "cwe": ["CWE-119"],
        "source": "arxiv",
    },
    {
        "paper_id": "arxiv:2401.00003",
        "arxiv_id": "2401.00003",
        "title": "Graph Neural Networks with Code Property Graphs for Vulnerability Discovery",
        "year": 2023,
        "abstract": "We combine code property graphs with graph neural networks and report improved recall on buffer overflow detection.",
        "fulltext": (
            "Abstract\nWe combine code property graphs with graph neural networks and report improved recall on buffer overflow detection.\n"
            "Method\nThe model encodes control flow and data flow edges, then aggregates node embeddings with a gated attention layer.\n"
            "Results\nThe graph model achieves 0.81 recall at 0.62 precision, improving over token based baselines by 6 points.\n"
            "Discussion\nGraph construction dominates runtime and requires a working build environment for each project.\n"
            "Conclusion\nStructural representations help, but engineering cost limits deployment.\n"
        ),
        "cwe": ["CWE-787"],
        "source": "arxiv",
    },
    {
        "paper_id": "arxiv:2401.00004",
        "arxiv_id": "2401.00004",
        "title": "Patch Correctness Assessment: A Survey of Automated Approaches",
        "year": 2023,
        "abstract": "We survey 42 automated patch correctness assessment techniques and find that most are evaluated on fewer than 300 patches.",
        "fulltext": (
            "Abstract\nWe survey 42 automated patch correctness assessment techniques and find that most are evaluated on fewer than 300 patches.\n"
            "Introduction\nAutomated program repair generates many candidate patches, most of which are incorrect.\n"
            "Method\nWe categorize techniques into test based, dynamic invariant based, and learning based families.\n"
            "Results\nLearning based assessors generalize better across projects but require large labeled patch corpora that do not exist publicly.\n"
            "Discussion\nEvaluation practice varies widely, and only 11 of 42 papers release their data.\n"
            "Conclusion\nThe field lacks a shared benchmark for patch correctness.\n"
        ),
        "cwe": [],
        "source": "openalex",
        "doi": "10.1109/TSE.2023.0001",
    },
    {
        "paper_id": "arxiv:2401.00005",
        "arxiv_id": "2401.00005",
        "title": "Retrieval Augmented Repair: Using Documentation Evidence to Guide Patch Generation",
        "year": 2025,
        "abstract": "We show retrieval over API documentation improves patch plausibility, but does not improve test pass rates on Defects4J.",
        "fulltext": (
            "Abstract\nWe show retrieval over API documentation improves patch plausibility, but does not improve test pass rates on Defects4J.\n"
            "Method\nA retriever selects documentation snippets which are prepended to the repair prompt.\n"
            "Results\nHuman raters prefer retrieved patches 61 percent of the time, yet the pass rate stays flat at 27 percent.\n"
            "Discussion\nPlausibility and correctness diverge, so human evaluation is not a substitute for test execution.\n"
            "Conclusion\nRetrieval helps readability but not semantic correctness.\n"
        ),
        "cwe": ["CWE-20"],
        "source": "openalex",
        "doi": "10.1145/2025.0002",
    },
    {
        "paper_id": "arxiv:2401.00006",
        "arxiv_id": "2401.00006",
        "title": "False Positive Suppression in Static Analysis with Learned Triage Models",
        "year": 2022,
        "abstract": "A learned triage model reduces static analyzer false positives by 47 percent while keeping recall above 0.9.",
        "fulltext": (
            "Abstract\nA learned triage model reduces static analyzer false positives by 47 percent while keeping recall above 0.9.\n"
            "Method\nWe featurize warnings with path conditions and developer history, then train a gradient boosted triage model.\n"
            "Results\nThe model suppresses 47 percent of false positives on internal codebases with a 3 point recall loss.\n"
            "Discussion\nSuppression quality depends on labeled feedback, which most teams collect slowly.\n"
            "Conclusion\nTriage is a practical complement to analysis rules.\n"
        ),
        "cwe": ["CWE-476"],
        "source": "openalex",
        "doi": "10.1145/2022.0003",
    },
    {
        "paper_id": "arxiv:2401.00007",
        "arxiv_id": "2401.00007",
        "title": "Evaluating LLM Agents for End-to-End Vulnerability Repair",
        "year": 2025,
        "abstract": "We evaluate agentic repair on 500 real world vulnerabilities and report a 31 percent fix rate with sandbox verification.",
        "fulltext": (
            "Abstract\nWe evaluate agentic repair on 500 real world vulnerabilities and report a 31 percent fix rate with sandbox verification.\n"
            "Method\nAgents read the repository, locate the sink, edit code, and run the project test suite inside a container without network access.\n"
            "Results\n31 percent of vulnerabilities are fixed with tests passing, and 18 percent of patches modify unrelated files.\n"
            "Discussion\nUnrelated edits are the dominant failure mode and require patch scope restrictions.\n"
            "Conclusion\nSandbox verification plus diff whitelisting is necessary for deployment.\n"
        ),
        "cwe": ["CWE-79"],
        "source": "arxiv",
    },
]

# 故意造一条重复：同标题、不同 id，验证去重键是否生效
SYNTH_DUP = {
    "paper_id": "doi:10.1145/dup.0001",
    "doi": "10.1145/dup.0001",
    "title": "Large Language Models for Vulnerability Detection: A Benchmark Study",
    "year": 2024,
    "abstract": "",
    "fulltext": "",
    "source": "openalex",
}


def build_corpus() -> tuple[list[dict], dict]:
    papers, stats = dedupe(SYNTH + [SYNTH_DUP])
    chunks = []
    for paper in papers:
        chunks.extend(c.as_record() for c in chunk_paper(paper))
    (config.CORPUS / "demo_papers.jsonl").write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in papers), encoding="utf-8"
    )
    (config.CORPUS / "demo_chunks.jsonl").write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf-8"
    )
    return chunks, stats


def main() -> None:
    chunks, stats = build_corpus()
    # 写 "demo" 索引，绝不碰 data/index/local（那是真实语料的生产索引）
    store = LocalStore("demo")
    info = store.build(chunks)

    retriever = Retriever(store=store)
    topics = [
        {
            "topic_id": "T01",
            "name": "LLM-based vulnerability detection",
            "must_cite": ["arxiv:2401.00001", "arxiv:2401.00002"],
        },
        {
            "topic_id": "T02",
            "name": "patch correctness and repair",
            "must_cite": ["arxiv:2401.00004", "arxiv:2401.00005", "arxiv:2401.00007"],
        },
    ]

    rows = []
    for topic in topics:
        dense_ids = [h["paper_id"] for h in retriever.search(topic["name"], mode="dense", k=20)]
        hybrid_ids = [h["paper_id"] for h in retriever.search(topic["name"], mode="hybrid", k=20)]
        row = {
            "topic": topic["name"],
            "dense_recall@10": metrics.recall_at_k(metrics.dedupe_ids(dense_ids), topic["must_cite"], 10),
            "hybrid_recall@10": metrics.recall_at_k(metrics.dedupe_ids(hybrid_ids), topic["must_cite"], 10),
            "hybrid_mrr": metrics.mrr(metrics.dedupe_ids(hybrid_ids), topic["must_cite"]),
        }
        rows.append(row)

    result = run("LLM 漏洞检测", retriever)
    valid_chunks = {c["chunk_id"] for c in chunks}
    cite = metrics.citation_stats(result["draft"], valid_chunks)

    lines = [
        "# 离线演示报告",
        "",
        "> 哈希 embedder + MockLLM 跑通，仅验证链路；指标不可写入简历。",
        "",
        "## 语料",
        f"- 论文 {stats['output']} 篇（输入 {stats['input']}，合并 {stats['merged']}，去重率 {stats['dedupe_rate']}）",
        f"- 片段 {info['chunks']} 个，向量维度 {info['dim']}",
        "",
        "## 检索对比（dense vs hybrid）",
        "| 主题 | dense Recall@10 | hybrid Recall@10 | hybrid MRR |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| {row['topic']} | {row['dense_recall@10']} | {row['hybrid_recall@10']} | {row['hybrid_mrr']} |")

    lines += [
        "",
        "## 流水线",
        f"- 子问题：{len(result['queries'])} 个，回环 {result['rounds']} 轮，降级：{result['degraded']}",
        f"- 引用核验：{cite['total']} 条引用，无效 {cite['invalid']}，通过率 {cite['pass_rate']}",
        f"- 耗时合计：{result['trace']['total_ms']} ms",
        "",
        "## 草稿片段",
        "```",
        result["draft"][:1500],
        "```",
    ]
    report = config.OUTPUTS / "demo_report.md"
    report.write_text("\n".join(lines), encoding="utf-8")

    print("=" * 64)
    print(f"语料：{stats['output']} 篇 / {info['chunks']} 片段 / dim={info['dim']}")
    print(f"去重：输入 {stats['input']} → 输出 {stats['output']}，合并 {stats['merged']} 条")
    for row in rows:
        print(f"  {row['topic'][:34]:34s} dense@{10}={row['dense_recall@10']:.2f}  hybrid@10={row['hybrid_recall@10']:.2f}  mrr={row['hybrid_mrr']:.2f}")
    print(f"流水线：{len(result['queries'])} 子问题 / {result['rounds']} 轮 / 引用 {cite['total']} 条，通过率 {cite['pass_rate']:.2%}")
    print(f"报告：{report}")
    print("=" * 64)


if __name__ == "__main__":
    main()
