"""LLM 当第二标注员：对边界集 47 篇按与人工完全相同的口径独立判「留 / 删 / 不确定」。

定位必须说清楚：**这不是 IAA**。第二标注员是模型，与第一标注员（也是模型辅助下的人工判断）
的相关性天然偏高，κ 会虚高。它能回答的问题只有一个：换一个独立读者、只给标题+摘要+同一份判据，
会不会得到相近结论。所以报告里写成「模型复核」，不写成「双人标注」。

盲评约束与人工那份一致：不给第一标注员的结论、不给自动打分、不给检索名次。

用法：
  python scripts/llm_ias.py --items data/outputs/boundary_47.json
  python scripts/llm_ias.py --items data/outputs/boundary_47.json --out data/outputs/llm_ias.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import llm
from scripts.kappa import ORDER, kappa

# 与 goldenset/边界集盲评 的「填写说明」逐字对齐，改一处要两边一起改
RUBRIC = """这是「漏洞研究综述助手」评测集的挑选复核。这些论文已被选入 must（必答集），
你要独立判断：这篇论文该不该作为该子问题的必答证据。

判定标准（4 条纳入，全部满足才留）：
① 主题聚焦：主贡献落在漏洞（检测/定位/修复/数据集/评测/fuzzing），不是顺带提及；
② 英文写作；
③ 提出新方法，或做了大规模实证/基准构建（纯 survey、纯观点文不算）；
④ 有量化评估：至少一个公开数据集上给了可比数值。
排除：任务跑题（代码生成/摘要等相邻任务）、无实证、重复发表（会议版被期刊扩展版覆盖）。
注意：短文与工具论文不算排除项，可留，但只在子问题里充当「工具证据」，不做方法对比。

判不准就填「不确定」——这正是我们要的，别为了凑一致率硬选。
理由一句话，写清依据是哪条标准。"""

SYSTEM = (
    "你是文献评审，只依据给出的标题、年份与摘要做判断，不要检索、不要假设摘要之外的内容。"
    "只输出一个 JSON 对象，不要任何额外文字。"
)

SCHEMA = (
    '{"judgement": "留|删|不确定", "criterion": "①|②|③|④|排除", '
    '"reason": "一句话，中文，30 字以内"}'
)


def build_prompt(item: dict) -> str:
    return (
        f"{RUBRIC}\n\n"
        f"待判论文：\n"
        f"- 标题：{item['title']}\n"
        f"- 年份：{item['year']}\n"
        f"- 出处：{item.get('doi') or '未标注'}\n"
        f"- 所属主题：{item['topic']}\n"
        f"- 对应子问题：{item['facet']}\n"
        f"- 摘要（节选）：{item['abstract']}\n\n"
        f"只输出 JSON，格式：{SCHEMA}"
    )


def parse(reply: str) -> dict:
    m = re.search(r"\{.*\}", reply, re.S)
    if not m:
        return {"judgement": "不确定", "criterion": "", "reason": "输出不可解析"}
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"judgement": "不确定", "criterion": "", "reason": "JSON 解析失败"}
    label = str(obj.get("judgement", "")).strip()
    # 模型偶尔会答 include/exclude，收敛到三值
    label = {"include": "留", "exclude": "删", "keep": "留", "drop": "删"}.get(label, label)
    if label not in ORDER:
        label = "不确定"
    return {"judgement": label, "criterion": str(obj.get("criterion", ""))[:8],
            "reason": re.sub(r"\s+", " ", str(obj.get("reason", "")))[:60]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", default=str(config.OUTPUTS / "boundary_47.json"))
    ap.add_argument("--out", default=str(config.OUTPUTS / "llm_ias.md"))
    ap.add_argument("--sleep", type=float, default=0.3, help="两次调用之间的间隔，防限流")
    args = ap.parse_args()

    if not llm.is_online():
        sys.exit("需要真实模型：先设 RA_LLM_BASE_URL / RA_LLM_MODEL / RA_LLM_API_KEY")

    items = json.loads(Path(args.items).read_text(encoding="utf-8"))
    rows = []
    for i, item in enumerate(items, 1):
        reply = llm.chat([
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": build_prompt(item)},
        ], temperature=0.0)
        verdict = parse(reply["text"])
        rows.append({**verdict, "n": item["n"], "title": item["title"],
                     "facet": item["facet"], "tokens": reply["tokens"]})
        print(f"[{i}/{len(items)}] #{item['n']:>2} {verdict['judgement']}  {verdict['reason']}", flush=True)
        time.sleep(args.sleep)

    # 第一标注员在这 47 条上全部标「留」（goldenset 已冻结的状态），按此对照
    first = ["留"] * len(rows)
    second = [r["judgement"] for r in rows]
    po, k = kappa(first, second)

    keep = sum(1 for r in rows if r["judgement"] == "留")
    drop = sum(1 for r in rows if r["judgement"] == "删")
    uns = sum(1 for r in rows if r["judgement"] == "不确定")
    tokens = sum(r["tokens"] for r in rows)

    lines = [
        "# 边界集 47 篇 · 模型复核",
        "",
        f"模型：`{config.LLM_MODEL}`，temperature 0，两次调用间隔 {args.sleep}s，共 {len(rows)} 条、约 {tokens} token。",
        "判据与人工那页「填写说明」逐字相同；不给第一标注员结论、不给自动分、不给检索名次。",
        "",
        "## 结果",
        "",
        "| 判断 | 条数 | 占比 |",
        "|---|---|---|",
        f"| 留 | {keep} | {keep / len(rows):.1%} |",
        f"| 删 | {drop} | {drop / len(rows):.1%} |",
        f"| 不确定 | {uns} | {uns / len(rows):.1%} |",
        "",
        f"与第一标注员（47 条全标「留」）的**原始一致率 po = {po:.3f}**，分歧 {len(rows) - keep} 条。",
    ]
    if len(set(first)) == 1:
        # 一方标签恒定：pe 恰好等于第二标注员对该标签的比例，po 也等于它，κ 恒为 0；
        # 而且数学上此时 κ 的上界就是 0，永远给不出正值。所以 0.000 不是"一致性很差"，
        # 是"这个统计量在这张表上没有识别力"。
        lines.append(
            f"Cohen's κ = **{k:.3f}，但不可解释**：第一标注员 47 条全标「留」，"
            "一方恒定时 pe 恰好等于另一方标「留」的比例、po 也等于它，κ 恒为 0；"
            "数学上此时 κ 的上界就是 0，永远给不出正值。所以这个 0 不表示「一致性差」，"
            "而是表示「κ 在这张表上没有识别力」。要让它有意义，第一标注员得用三值口径重判一遍。"
        )
    elif k != k:
        lines.append("Cohen's κ = 不适用（pe = 1，公式退化为 0/0）")
    else:
        lines.append(f"Cohen's κ = {k:.3f}")

    lines += [
        "",
        "## 这条结论能用到什么程度",
        "",
        "- **能说**：换一个只读标题+摘要、拿到同一份判据的独立评审（这里是模型），"
        f"有 {drop + uns} / {len(rows)} 条给出保留以外的判断，说明这批被选入 must 的边界样本里，"
        "有相当一部分依据摘要就站不住，需要用全文或更强的判据复核。",
        "- **不能说**：这是 IAA。第二标注员是模型，与第一标注员的判断相关性偏高，"
        "κ（若能算）会系统性虚高；报告里写「模型复核」，不写「双人标注」。",
        "- **不能反推**：模型判「删」不等于该删——它只看到 500 字摘要，"
        "③④ 两条（新方法 / 量化评估）在摘要里常常看不全，判「删」更可能是缺信息而非论文不合格。"
        "这也正是人工复核仍需保留的原因。",
        "",
        "## 逐条",
        "",
        "| # | 判断 | 依据 | 理由 | 标题 |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['n']} | {r['judgement']} | {r['criterion']} | {r['reason']} | {r['title'][:52]} |")

    out = Path(args.out)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out.with_suffix(".json")).write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps({"n": len(rows), "keep": keep, "drop": drop, "uncertain": uns,
                      "po": round(po, 3), "kappa": None if k != k else round(k, 3)},
                     ensure_ascii=False))
    print(f"report -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
