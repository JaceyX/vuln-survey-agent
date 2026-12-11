"""生成 goldenset 候选池：20 个主题 × OpenAlex 被引 Top-N，人工只做勾选。

    # 1) 拉候选（联网，20 次请求，约 30 秒）
    python scripts/scaffold_goldenset.py
    # 2) 语料建好后再跑一次，把候选映射到语料里的 paper_id
    python scripts/scaffold_goldenset.py --map

它**只生成候选，不写 must_cite**。must_cite 必须人勾——机器挑的必须引等于自己给自己出题，
Recall 会好看但没意义（见 goldenset/_SPEC.md 反作弊三条）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import openalex
from review_agent.dedupe import normalize_title
from review_agent.jsonl import read_jsonl
from review_agent.retrieval import BM25, tokenize

# (topic_id, OpenAlex 查询串, 口径说明, 标题相关性正则)
# 加正则是必须的：OpenAlex 全字段检索很松，查"graph neural network vulnerability detection"
# 会把 GNN 时间序列、入侵检测综述一起捞回来，不筛的话候选池一半是噪声。
TOPICS = [
    ("T01", "LLM-based vulnerability detection", "LLM/大模型做漏洞检测，含 prompt、微调、agent 三种路线",
     r"(llm|large language model|gpt|code model|language model).{0,40}vulnerab|vulnerab.{0,40}(llm|large language model|language model)"),
    ("T02", "dataset leakage and benchmark validity in vulnerability detection", "数据集泄漏、重复函数、评测口径失效",
     r"leak|benchmark|dataset|data quality|duplicat|how far are we"),
    ("T03", "graph neural network vulnerability detection code property graph", "CPG/GNN/图表示",
     r"(graph|gnn|gcn|code property graph).{0,30}(vulnerab|code)|(vulnerab).{0,30}(graph|gnn|code property graph)|smart contract"),
    ("T04", "binary vulnerability detection", "二进制侧：函数相似性、补丁差分、跨架构",
     r"binary|firmware|assembly|stripped"),
    ("T05", "static analysis false positive suppression", "告警降噪、triage、开发者反馈闭环",
     r"false positive|static analy|alert|triage|warning"),
    ("T06", "automated program repair", "自动修复主干方法（模板/搜索/学习）",
     r"program repair|patch generation|repair"),
    ("T07", "patch correctness assessment", "补丁正确性判定，含过拟合补丁",
     r"patch correctness|overfit|plausible|patch assessment|correct patch"),
    ("T08", "LLM agent repository level issue resolution", "仓库级修 issue / SWE-bench 类",
     r"issue resolution|swe-bench|repository|software agent|code agent"),
    ("T09", "coverage guided fuzzing", "AFL 系与后续改进",
     r"fuzz"),
    ("T10", "directed fuzzing and distance guided fuzzing", "定向模糊测试、到达目标点",
     r"directed|distance|targeted fuzz|toward"),
    ("T11", "memory safety sanitizer and detection", "sanitizer、UAF/溢出检测",
     r"sanitiz|memory safety|use-after-free|buffer overflow|out-of-bounds"),
    ("T12", "CWE classification and weakness prediction", "弱点类型预测、CWE 映射",
     r"cwe|weakness|vulnerability type|multiclass|classification of vulnerab"),
    ("T13", "vulnerability reproduction and proof of concept generation", "PoC 自动生成、复现",
     r"proof-of-concept|poc|reproduc|crash"),
    ("T14", "vulnerability localization", "函数/行级定位",
     r"localiz"),
    ("T15", "smart contract vulnerability detection", "智能合约侧（可作为跨域对照）",
     r"smart contract|solidity|ethereum"),
    ("T16", "vulnerability datasets and benchmark construction", "BigVul/PrimeVul/CVEfixes 类数据集工作",
     r"dataset|benchmark|corpus|cvefix|big-vul|primevul"),
    ("T17", "security of LLM code agents", "代码 agent 的注入、后门、越权",
     r"agent|prompt injection|backdoor|jailbreak"),
    ("T18", "automated exploit generation", "利用自动生成（AEG 系）",
     r"exploit"),
    ("T19", "vulnerability prioritization and risk scoring", "CVSS/EPSS/可达性驱动的优先级",
     r"priorit|risk|severity|cvss|epss|threat"),
    ("T20", "security patch identification and silent fix detection", "静默修复识别、补丁分类",
     r"security patch|silent fix|patch identification|patch classification|fix"),
]

CANDIDATES_PER_TOPIC = 12
FETCH_POOL = 100   # OpenAlex 深翻页（cursor 第 2 页起）会 401，一页 100 条足够覆盖

# 词形碰撞：sanitize 会捞到"消毒"，patch 会捞到"医学贴片"，一律按标题踢掉
BLOCKLIST = re.compile(
    r"covid|sars|cov-2|nanoparticle|vaccine|steriliz|hand hygiene|food safety|"
    r"tumor|cancer|clinical|patients?|protein|gene expression|agricultur",
    re.I,
)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def fetch_candidates(topic: str, pattern: str, years: int) -> list[dict]:
    from_year = date.today().year - years
    papers = openalex.search(topic, max_results=FETCH_POOL, from_year=from_year)
    matcher = re.compile(pattern, re.I)
    kept = [
        p for p in papers
        if matcher.search(p.get("title") or "") and not BLOCKLIST.search(p.get("title") or "")
    ]
    kept.sort(key=lambda p: p.get("cited_by_count") or 0, reverse=True)
    out = []
    for p in kept[:CANDIDATES_PER_TOPIC]:
        out.append({
            "openalex_paper_id": p["paper_id"],
            "doi": p.get("doi"),
            "title": p.get("title", ""),
            "year": p.get("year"),
            "venue": p.get("venue"),
            "cited_by_count": p.get("cited_by_count", 0),
            "paper_id": None,   # --map 之后填语料里的 id
        })
    return out


def candidates_from_corpus(topic: str, pattern: str, papers: list[dict]) -> list[dict]:
    """从**已有语料**里挑候选。这是主路径：must_cite 只能填语料里真有的论文，
    否则 Recall 永远算不出来（语料里没有的东西，检索再强也召不回）。"""
    matcher = re.compile(pattern, re.I)
    docs = []
    for p in papers:
        text = f"{p.get('title','')} {p.get('abstract','')[:800]}"
        if BLOCKLIST.search(text):
            continue
        docs.append((p, text))

    bm25 = BM25([tokenize(text) for _, text in docs])
    scores = bm25.scores(tokenize(topic))
    ranked = sorted(zip(docs, scores), key=lambda kv: -kv[1])
    # 先按主题相关性取 60 条，再按被引排序，避免把"相关但没人引"的灌水文章推到前面
    pool = [(p, s) for (p, _), s in ranked if s > 0][:60]
    pool.sort(key=lambda item: item[0].get("cited_by_count") or 0, reverse=True)

    out = []
    for p, score in pool[:CANDIDATES_PER_TOPIC]:
        out.append({
            "openalex_paper_id": None,
            "doi": p.get("doi"),
            "title": p.get("title", ""),
            "year": p.get("year"),
            "venue": p.get("venue"),
            "cited_by_count": p.get("cited_by_count", 0),
            "paper_id": p["paper_id"],
            "relevance": round(float(score), 3),
        })
    return out


def map_to_corpus(topics: list[dict]) -> int:
    """按归一化标题把候选对到语料 paper_id。对不上就留 None，别硬凑。"""
    papers_path = config.CORPUS / "papers.jsonl"
    if not papers_path.exists():
        print("没有 papers.jsonl，跳过映射（先跑 build_corpus.py）")
        return 0
    papers = read_jsonl(papers_path)
    by_title = {}
    by_doi = {}
    for p in papers:
        by_title[normalize_title(p.get("title", ""))] = p["paper_id"]
        if p.get("doi"):
            by_doi[str(p["doi"]).lower()] = p["paper_id"]

    hit = 0
    for topic in topics:
        for cand in topic["candidates"]:
            pid = by_doi.get((cand.get("doi") or "").lower()) or by_title.get(normalize_title(cand["title"]))
            if pid:
                cand["paper_id"] = pid
                hit += 1
    return hit


def write_review(topics: list[dict], path: Path) -> None:
    lines = [
        "# goldenset 候选池（待人工勾选）",
        "",
        "规则：每个主题从下面候选里挑 **5–10 篇**填进同名 JSON 的 `must_cite`，"
        "填完把 `status` 改成 `frozen` 并记日期。挑的时候按“漏了这篇就算失败”判断，不要按被引数排序照抄。",
        "",
        f"生成时间：{date.today().isoformat()}　主题数：{len(topics)}",
        "",
    ]
    for topic in topics:
        lines.append(f"## {topic['topic_id']} {topic['name']}")
        lines.append(f"{topic['note']}")
        lines.append("")
        lines.append("| # | 年份 | 被引 | 标题 | 语料 |")
        lines.append("|---|---|---|---|---|")
        for i, c in enumerate(topic["candidates"], 1):
            flag = "✅" if c.get("paper_id") else "—"
            title = (c["title"] or "")[:96].replace("|", "/")
            lines.append(f"| {i} | {c.get('year') or ''} | {c.get('cited_by_count')} | {title} | {flag} |")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=5)
    ap.add_argument("--map", action="store_true", help="把候选映射到语料 paper_id（需已有 papers.jsonl）")
    ap.add_argument("--source", default="corpus", choices=["corpus", "openalex"],
                    help="corpus=从已有语料挑（推荐，must_cite 必然可评测）；openalex=按被引全网挑（需再 --map）")
    ap.add_argument("--out", default=str(config.ROOT / "goldenset"))
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    corpus_papers = []
    if args.source == "corpus":
        path = config.CORPUS / "papers.jsonl"
        if not path.exists():
            sys.exit("没有 papers.jsonl：先跑 scripts/build_corpus.py，或改用 --source openalex")
        corpus_papers = read_jsonl(path)
        print(f"从语料 {len(corpus_papers)} 篇里挑候选")

    topics = []
    for tid, name, note, pattern in TOPICS:
        path = out_dir / f"{tid}.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if old.get("status") == "frozen":
            print(f"{tid} 已冻结，跳过（不覆盖人工标注）")
            topics.append(old)
            continue

        try:
            if args.source == "corpus":
                cands = candidates_from_corpus(name, pattern, corpus_papers)
            else:
                cands = fetch_candidates(name, pattern, args.years)
        except Exception as exc:
            # 单个主题抓失败不能毁掉已有标注：保留旧候选，报错继续
            print(f"{tid} 抓取失败（{type(exc).__name__}: {exc}），沿用旧候选")
            if old:
                topics.append(old)
            continue

        topic = {
            "topic_id": tid,
            "name": name,
            "note": note,
            "status": "draft",
            "must_cite": old.get("must_cite", []),
            "candidates": cands,
        }
        path.write_text(json.dumps(topic, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{tid} 候选 {len(cands)} 篇 → {path.name}")
        topics.append(topic)
        time.sleep(0.3)

    if args.map:
        hit = map_to_corpus(topics)
        for topic in topics:
            (out_dir / f"{topic['topic_id']}.json").write_text(
                json.dumps(topic, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        total = sum(len(t["candidates"]) for t in topics)
        print(f"映射命中 {hit}/{total}，未命中的候选留在 JSON 里（paper_id=null）")

    write_review(topics, out_dir / "REVIEW.md")
    print(f"人工勾选用：{out_dir / 'REVIEW.md'}")


if __name__ == "__main__":
    main()
