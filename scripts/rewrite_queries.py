"""生成评测集第二版查询式（goldenset_v2/）。

    python scripts/rewrite_queries.py            # 需要 RA_LLM_* 环境变量
    python scripts/rewrite_queries.py --dry-run  # 只打印不落盘

为什么要重写：v1 的查询是"子问题名直接当检索式"（`dataset leakage and benchmark validity
in vulnerability detection`），问题在于它描述的是"综述要讨论什么"，不是"摘要会怎么写"。
55 个 facet 里有 7 个一条 must 都召不回，全是这个毛病——问概念，摘要里写的是具体对象。

规则（对 55 个 facet 一视同仁，不针对失败的那 7 个）：
1. 必须写明研究对象（artifact）：代码、补丁、智能合约、RTL 设计、issue、PoC…
2. 必须写明任务动作：检测、分类、修复、复现、优先级排序、基准评测…
3. 用摘要里常见的具体术语，不用 'towards' 'challenges' 这类口号词
4. 8–12 个英文词，小写，无标点，不出现论文标题 / 作者 / 年份

must_cite 一条不动——重写的只是"怎么问"，不是"答案是什么"。这条边界必须守住，
否则第二版就是拿测试集调参。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import llm, metrics

SYSTEM = (
    "你是学术检索式改写器。给定一个综述子问题的现有检索式、所属主题与标注备注，"
    "把它改写成一条更适合匹配论文摘要的检索式。规则："
    "① 写明研究对象（代码、补丁、智能合约、RTL 设计、issue、PoC 等具体物）；"
    "② 写明任务动作（检测、分类、修复、复现、优先级排序、基准评测等）；"
    "③ 用摘要里常见的具体术语，不要 'towards' 'challenges' 'perspectives' 这类口号词；"
    "④ 8–12 个英文词，小写，不含标点，不出现论文标题、作者、年份。"
    "只输出检索式本身，不要解释。"
)

_TOKEN = re.compile(r"[a-z0-9]+")


def clean(text: str) -> str:
    line = text.strip().splitlines()[0] if text.strip() else ""
    line = line.strip("`\"' ").lower()
    line = re.sub(r"[^a-z0-9\s\-]", " ", line)
    return re.sub(r"\s+", " ", line).strip()


def valid(query: str, old: str) -> bool:
    n = len(_TOKEN.findall(query))
    if not (4 <= n <= 18):
        return False
    if query == old:
        return False
    banned = ("towards", "challenges", "perspectives", "a survey", "review")
    return not any(b in query for b in banned)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="goldenset")
    ap.add_argument("--out", default="goldenset_v2")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if not llm.is_online():
        sys.exit("需要真实模型：RA_LLM_BASE_URL / RA_LLM_MODEL / RA_LLM_API_KEY")

    topics = metrics.load_goldenset(config.ROOT / args.src)
    out_dir = config.ROOT / args.out
    changed = kept = 0
    for topic in topics:
        for facet in topic.get("facets", []):
            old = facet.get("query", "")
            if not facet.get("must_cite"):
                continue
            reply = llm.chat([
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": (
                    f"主题：{topic['name']}\n子问题：{old}\n路线：{facet.get('route', '')}\n"
                    f"标注备注：{facet.get('note', '') or '（无）'}\n"
                )},
            ], temperature=0.0)
            new = clean(reply["text"])
            if not valid(new, old):
                print(f"  ! {facet['facet_id']} 输出不合规，保留 v1：{new[:80]}")
                kept += 1
                new = old
            else:
                changed += 1
            facet["query_v1"] = old
            facet["query"] = new
            print(f"{facet['facet_id']}: {old}\n    -> {new}")
        topic["status"] = "frozen"
        topic["note_v2"] = "query 按 rewrite_queries.py 的固定规则重写；must_cite 与 v1 完全一致"
        if not args.dry_run:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{topic['topic_id']}.json").write_text(
                json.dumps(topic, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\n改写 {changed} 条，保留 v1 {kept} 条")
    if not args.dry_run:
        (out_dir / "README.md").write_text(
            "# goldenset v2\n\n"
            "- `query` 是为第二版重写的检索式，`query_v1` 保留原值，便于两版对照。\n"
            "- `must_cite` 与 v1 **完全一致**：重写的只是查询式，不是答案。\n"
            "- 规则见 `scripts/rewrite_queries.py` 顶部注释（研究对象 + 任务动作 + 摘要术语，8–12 词）。\n"
            "- 两版都冻结、都报数；v2 不覆盖 v1，`--topics goldenset_v2` 才用它。\n",
            encoding="utf-8",
        )
        print(f"写到 {out_dir}")


if __name__ == "__main__":
    main()
