"""给每个 facet 预填"推荐勾选"（不是 must_cite），把人工成本从"从 5 篇里挑"降成"确认/删掉"。

    python scripts/prefill_must.py

规则：
- 预填写进 `facets[i].prefill`，**不碰 `must_cite`**。反作弊三条仍然成立：
  must_cite 只能由人确认后写入，机器推荐只是省打字。
- 打分 = 路线匹配（标题命中该 facet 的路线词）+ 被引（开方压缩长尾）+ 有全文（能引到句级证据）
  + 年份（近三年加分，Review 类主题不适用，这里统一不按年份排除）。
- **主题门禁**：候选项必须与该主题（主题名 + 所有 facet query）共享至少一个"具体词"，
  扣掉 dataset / benchmark / detection / vulnerability / code 这类泛词后仍要有交集。
  没有这道门，被引数会把 LexGLUE（法律基准，899 引）塞进"漏洞数据集基准"的 facet——
  它只是标题里有 "Benchmark Dataset"。
- 每个 facet 推荐 2 篇，不足 2 篇就推荐 1 篇。
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent.jsonl import read_jsonl
from scripts.scaffold_facets import ROUTES, render_review

GENERIC = set("""dataset datasets benchmark benchmarks detection detect detecting detector
vulnerability vulnerabilities vulnerable security secure code codes software program programs
learning deep machine llm llms large language model models ai ml bug bugs patch patches
automatic automated automation empirical study studies research analysis approach framework""".split())


def specific_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9\-]+", (text or "").lower())
    return {w for w in words if len(w) > 2} - GENERIC


def route_pattern(facet_id: str) -> str | None:
    fid = facet_id.split("-")[-1]
    for rid, _label, _en, pattern in ROUTES:
        if rid == fid:
            return pattern
    return None


def main() -> None:
    root = config.ROOT / "goldenset"
    papers = {p["paper_id"]: p for p in read_jsonl(config.CORPUS / "papers.jsonl")}
    topics = []
    for path in sorted(root.glob("T*.json")):
        topic = json.loads(path.read_text(encoding="utf-8"))
        if topic.get("status") == "frozen":
            topics.append(topic)
            continue
        for facet in topic.get("facets", []):
            pattern = route_pattern(facet["facet_id"])
            # 主题级词表：主题名 + 本主题所有 facet query 的具体词
            vocab = specific_tokens(topic.get("name", ""))
            for f in topic.get("facets", []):
                vocab |= specific_tokens(f.get("query", ""))
            scored = []
            for cand in facet.get("suggested", []):
                p = papers.get(cand["paper_id"]) or {}
                body = (cand.get("title") or "") + " " + (p.get("abstract") or "")
                if vocab and not (vocab & specific_tokens(body)):
                    continue  # 主题门禁：整篇跑题的候选不进推荐
                score = math.sqrt(cand.get("cited_by_count") or 0)
                if p.get("fulltext"):
                    score += 6          # 有全文才能引到句级证据，优先
                if pattern and re.search(pattern, cand.get("title") or "", re.I):
                    score += 4          # 标题直接命中该路线
                scored.append((score, cand))
            scored.sort(key=lambda kv: -kv[0])
            facet["prefill"] = [c["paper_id"] for _, c in scored[:2]]
        topics.append(topic)
        path.write_text(json.dumps(topic, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    review = root / "REVIEW.md"
    review.write_text(render_review(topics), encoding="utf-8")
    total = sum(len(t.get("facets", [])) for t in topics)
    print(f"{len(topics)} 个主题 / {total} 个 facet 已预填推荐（写进 prefill 字段）")
    print(f"清单已重写：{review}")


if __name__ == "__main__":
    main()
