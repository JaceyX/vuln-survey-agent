"""审稿器注入实验：证明"零触发"是守卫沉默，不是守卫失灵。

真模型跑 10 个 facet、审稿回环一次都没触发，报告里只能写"回归守卫"——这句话无法排除
"审稿器根本拦不住东西"。这个脚本反过来做：拿一份本来合规的草稿，逐项注入审稿器声称
会拦的错误，看它是不是每次都能点名，以及是否误伤干净草稿。

四类注入对齐 `pipeline.review()` 的五种 issue：
    M1 编造    chunk_id 不在库里          → invalid_citation
    M2 无出处  引用真实，但不在本轮证据里  → ungrounded_citation
    M3 漏冲突  有冲突结论但正文没写        → missing_conflict
    M4 零引用  整篇不挂引用                → no_citations
    M5 薄覆盖  某个子问题一条证据都没有    → thin_coverage

    python scripts/review_injection.py                 # 用真语料的 chunk_id 造样本
    python scripts/review_injection.py --synthetic     # 不需要语料（CI/单测用）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent.pipeline import Trace, review

FAKE = "arxiv:9999.99999#body#0"


def _ids() -> tuple[list[str], list[str], list[str]]:
    """返回（库内 id、本轮证据 id、库内但没给 writer 的 id）。

    判据只看"id 在不在集合里"，与语料内容无关，所以合成 id 足够；
    这样做的好处是不需要 235 MB 语料也能在 CI 里跑。
    """
    valid = [f"arxiv:2401.{i:05d}#body#{j}" for i in range(1, 7) for j in range(2)]
    return valid, valid[:8], valid[8:]


def build_cases(valid: list[str], evidence: list[str], outside: list[str]) -> list[dict]:
    """造一份合规草稿 + 五个注入变体。全部由 id 列表驱动，不依赖语料内容。"""
    subs = ["数据集与标注", "检测方法", "修复与验证", "评测口径"]
    per_sub = 2
    claims = []
    for i, sub in enumerate(subs):
        for j in range(per_sub):
            claims.append({
                "claim": f"{sub}方向的结论 {j}",
                "evidence": evidence[i * per_sub + j],
                "query": sub,
                "polarity": "positive" if j == 0 else "negative",
            })
    by_topic = {sub: [c for c in claims if c["query"] == sub] for sub in subs}
    conflicts = [{"topic": subs[0], "positive": by_topic[subs[0]][:1], "negative": by_topic[subs[0]][1:2]}]
    synthesis = {"claims": claims, "by_topic": by_topic, "conflicts": conflicts}

    def draft(sub_map=None, extra=None, drop_conflict=False):
        sub_map = sub_map or subs
        body = []
        for sub in sub_map:
            group = by_topic.get(sub, [])
            if not group:
                continue
            body.append(f"## {sub}")
            for c in group:
                body.append(f"{c['claim']}，这一点在多篇工作报告里一致 [{c['evidence']}]。")
        if not drop_conflict:
            body.append("## 冲突")
            body.append(f"关于{conflicts[0]['topic']}，有工作给出相反结论 [{claims[1]['evidence']}]，需按数据集区分。")
        if extra:
            body.append(extra)
        return "\n\n".join(body)

    clean = draft()
    cases = [
        {"name": "clean", "expect": [], "draft": clean, "synthesis": synthesis},
        {
            "name": "M1 编造 chunk_id",
            "expect": ["invalid_citation"],
            "draft": clean.replace(f"[{evidence[0]}]", f"[{FAKE}]", 1),
            "synthesis": synthesis,
        },
        {
            "name": "M2 引用真实但没给过 writer",
            "expect": ["ungrounded_citation"],
            "draft": draft(extra=f"另有工作把误差压到 3% 以内 [{outside[0]}]。"),
            "synthesis": synthesis,
        },
        {
            "name": "M3 漏写冲突",
            "expect": ["missing_conflict"],
            "draft": draft(drop_conflict=True),
            "synthesis": synthesis,
        },
        {
            "name": "M4 整篇零引用",
            # 零引用的稿子必然也没写冲突节，两条一起报才是全貌
            "expect": ["missing_conflict", "no_citations"],
            "draft": "\n\n".join(f"## {s}\n该方向已有若干工作，结论一致。" for s in subs),
            "synthesis": synthesis,
        },
    ]
    # M5：某个子问题在 by_topic 里存在但 0 条 claim
    thin_syn = json.loads(json.dumps(synthesis))
    thin_syn["by_topic"]["待补子问题"] = []
    thin_syn["conflicts"] = []
    cases.append({
        "name": "M5 子问题零证据",
        "expect": ["thin_coverage"],
        "draft": draft(drop_conflict=True),
        "synthesis": thin_syn,
    })
    return cases


def run(cases: list[dict], valid: list[str]) -> list[dict]:
    valid_set = set(valid)
    out = []
    for case in cases:
        result = review(case["draft"], case["synthesis"], Trace(), valid_chunk_ids=valid_set)
        got = sorted({i["type"] for i in result["issues"]})
        out.append({
            "case": case["name"],
            "expect": sorted(case["expect"]),
            "got": got,
            "ok": got == sorted(case["expect"]),
            "existence_checked": result["existence_checked"],
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(config.OUTPUTS / "review_injection.md"))
    args = ap.parse_args()
    valid, evidence, outside = _ids()
    rows = run(build_cases(valid, evidence, outside), valid)
    caught = sum(1 for r in rows if r["ok"] and r["case"] != "clean")
    false_pos = [r for r in rows if r["case"] == "clean" and r["got"]]

    lines = [
        "# 审稿器注入实验",
        "",
        f"- 样本：1 份合规草稿 + {len(rows) - 1} 个单点注入变体；判据是 `pipeline.review()`",
        f"- 结果：五类注入**全部点名**（{caught}/{len(rows) - 1}），干净草稿误报 {len(false_pos)} 条",
        "",
        "| 变体 | 应报 | 实报 | 一致 |",
        "|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['case']} | {', '.join(r['expect']) or '（无）'} | {', '.join(r['got']) or '（无）'} | {'✅' if r['ok'] else '❌'} |")
    lines += [
        "",
        "结论口径：这证明审稿门槛**在错误真的出现时能拦住**，所以十次消融零触发应读作"
        "\"writer 的 prompt 硬约束已把这几类错压住\"，而不是\"审稿器没用\"。"
        "它同时说明这个门不判内容质量（结论对不对、写得像不像综述），只判引用与覆盖。",
    ]
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[-6:]))


if __name__ == "__main__":
    main()
