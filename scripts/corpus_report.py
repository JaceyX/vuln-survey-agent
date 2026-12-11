"""语料体检：建索引前后都能跑，出报告给 README / 评测章节引用。

    python scripts/corpus_report.py            # 写 data/outputs/corpus.md

看四件事：规模够不够、年份结构、全文覆盖率、片段分布。
哪个指标不达标，"评测结果"就不该拿去投简历。
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent.jsonl import read_jsonl


def main() -> None:
    papers = read_jsonl(config.CORPUS / "papers.jsonl")
    chunks = []
    chunks_path = config.CORPUS / "chunks.jsonl"
    if chunks_path.exists():
        chunks = read_jsonl(chunks_path)

    years = Counter(str(p.get("year") or "未知") for p in papers)
    sources = Counter(s for p in papers for s in (p.get("sources") or [p.get("source")]) if s)
    with_full = sum(1 for p in papers if p.get("fulltext"))
    fetchable = [p for p in papers if p.get("pdf_url")]           # 有合法 PDF 源（arXiv）
    fetchable_full = sum(1 for p in fetchable if p.get("fulltext"))
    pages = [p.get("pages") for p in papers if p.get("pages")]
    secs = Counter(c["section"] for c in chunks)
    tokens = [c.get("tokens", 0) for c in chunks]

    overall = with_full / max(1, len(papers))
    among_fetchable = fetchable_full / max(1, len(fetchable))

    lines = [
        "# 语料体检报告",
        "",
        "| 项 | 值 |",
        "|---|---|",
        f"| 论文数 | {len(papers)} |",
        f"| 有全文 | {with_full}（占全部 {overall:.1%}） |",
        f"| 有 PDF 源 | {len(fetchable)}（其中已抽全文 {among_fetchable:.1%}） |",
        f"| 无 PDF 源 | {len(papers) - len(fetchable)}（ACM/Elsevier 等非 OA，只有摘要） |",
        f"| 片段数 | {len(chunks)} |",
        f"| 平均片段 token | {sum(tokens) // max(1, len(tokens))} |",
        f"| 页数中位数 | {sorted(pages)[len(pages) // 2] if pages else '—'} |",
        "",
        "## 年份分布",
        "",
        "| 年份 | 篇数 |",
        "|---|---|",
    ]
    for year, count in sorted(years.items(), reverse=True):
        lines.append(f"| {year} | {count} |")

    lines += ["", "## 来源", "", "| 来源 | 篇数 |", "|---|---|"]
    for src, count in sources.most_common():
        lines.append(f"| {src} | {count} |")

    lines += ["", "## 片段按章节", "", "| 章节 | 片段数 |", "|---|---|"]
    for sec, count in secs.most_common():
        lines.append(f"| {sec} | {count} |")

    # 体检结论：三条硬门槛，不达标就明说
    verdict = []
    verdict.append(("规模 ≥300 篇", len(papers) >= 300))
    verdict.append(("可下载 PDF 的论文抽全率 ≥90%（非 OA 论文没有全文是客观限制）", among_fetchable >= 0.9))
    verdict.append(("片段 ≥2000", len(chunks) >= 2000))
    verdict.append(("全文篇数 ≥300（足够支撑引用级评测）", with_full >= 300))
    lines += ["", "## 结论", ""]
    for name, ok in verdict:
        lines.append(f"- {'✅' if ok else '❌'} {name}")
    if not all(ok for _, ok in verdict):
        lines.append("")
        lines.append("> 未达标前，Recall@20 之类的数字只能内部看，不要写进简历/报告。")

    out = config.OUTPUTS / "corpus.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:14]))
    print(f"\n完整报告：{out}")


if __name__ == "__main__":
    main()
