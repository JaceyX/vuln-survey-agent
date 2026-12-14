"""引用准确率抽检：结论到底有没有被原文支持。

    set RA_INDEX_NAME=bge_small & RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5
    set RA_LLM_BASE_URL=https://api.deepseek.com/v1 & RA_LLM_MODEL=deepseek-chat & RA_LLM_API_KEY=...
    python scripts/cite_audit.py --facets 8 --per-stratum 50

为什么必须分层：引用里有相当一部分落在本次 top-20 之外（grounded_rate 0.4988），
"证据根本不在给模型的上下文里"和"证据在但结论被曲解"是两种完全不同的毛病。
按是否 grounded 各抽 50 条，才能把这两种分开报。

判定由模型做（temperature 0、只喂引用句 + 原文片段），所以结论只能写成
"模型判定的支撑率"，不能冒充人工抽检。因此同时算一个不依赖模型的机械指标：
引用句里出现的数字有没有在原文里出现——数字对不上就是硬错。
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import llm, metrics
from review_agent.pipeline import run
from review_agent.retrieval import Retriever

_SENT_SPLIT = re.compile(r"(?<=[。！？!?\n])")
_NUM = re.compile(r"\d+(?:\.\d+)?%?")
_CITE_SPAN = re.compile(r"\[[^\]]*\]")

JUDGE_SYSTEM = (
    "你是论文引用审核员。给你一条中文综述里的结论句，和它引用的英文原文片段。"
    "判断原文是否支持这条结论。只有原文明确写了同样的事实才算 supported；"
    "原文只提到相关主题、但没有这句话断言的内容，算 partial；"
    "原文说的和结论相反，或原文与该结论完全无关，算 unsupported。"
    "只输出 JSON：{\"verdict\": \"supported|partial|unsupported\", \"reason\": \"一句话中文理由\"}。"
)

# 严格版判据：必须逐字摘出支持句，摘不到就不许给 supported。
# 宽松版（上面那个）只要求"明确写了同样的事实"，模型很容易顺着结论读原文，
# 两版一起报，才知道 0.76 这个数字里有多少是判据松出来的。
JUDGE_STRICT = (
    "你是论文引用审核员，只认逐字证据。给你一条中文结论句和它引用的英文原文片段。"
    "第一步：从原文里逐字摘出一句能直接支持这条结论的话（保留英文原样，不许改写、不许拼接）。"
    "第二步：如果摘不出来——原文只是主题相关、或只支持结论的一部分——判 partial；"
    "如果原文与结论无关或相反，判 unsupported。只有摘到了真正对得上的原句才判 supported。"
    "只输出 JSON：{\"verdict\": \"supported|partial|unsupported\", \"quote\": \"摘出的英文原句，没有就留空\", "
    "\"reason\": \"一句话中文理由\"}。"
)


def sentences_with(draft: str, chunk_id: str) -> list[str]:
    """取引用所在的那一句（按中文句末标点与换行切）。"""
    out = []
    for seg in _SENT_SPLIT.split(draft):
        if chunk_id in seg:
            text = seg.strip()
            if text:
                out.append(text[:400])
    return out


def number_check(sentence: str, passage: str) -> bool | None:
    """机械校验：结论句里的数字有没有在原文出现。无数字返回 None。

    先剥掉引用标记：chunk_id 里全是数字（arxiv:2401.12345#body#3），不剥的话
    每条引用句都"含数字"，机械校验会全线判错——这一步第一次跑就踩了。
    """
    nums = _NUM.findall(_CITE_SPAN.sub("", sentence))
    if not nums:
        return None
    return all(n in passage for n in nums)


def sample(items: list[dict], n: int, rng: random.Random) -> list[dict]:
    rng.shuffle(items)
    return items[:n]


def judge(item: dict, rubric: str = "lenient") -> None:
    system = JUDGE_STRICT if rubric == "strict" else JUDGE_SYSTEM
    reply = llm.chat([
        {"role": "system", "content": system},
        {"role": "user", "content": f"结论句：{item['sentence']}\n\n原文片段：{item['passage']}\n\n只输出 JSON。"},
    ])
    data = llm.as_json(reply["text"], {"verdict": "unknown", "reason": ""})
    verdict = str(data.get("verdict", "unknown")).strip().lower()
    item["verdict"] = verdict if verdict in ("supported", "partial", "unsupported") else "unknown"
    item["reason"] = str(data.get("reason", ""))[:160]
    item["quote"] = str(data.get("quote", ""))[:300]
    item["rubric"] = rubric


def _rate(rows: list[dict], keys: tuple[str, ...]) -> float | None:
    judged = [r for r in rows if r.get("verdict") != "unknown"]
    if not judged:
        return None
    return round(sum(1 for r in judged if r["verdict"] in keys) / len(judged), 4)


def summarize(picked: list[dict]) -> dict:
    res: dict = {}
    for name, rows in (("grounded", [p for p in picked if p.get("grounded")]),
                       ("ungrounded", [p for p in picked if not p.get("grounded")])):
        judged = [r for r in rows if r.get("verdict") != "unknown"]
        checked = [r for r in rows if r.get("number_ok") is not None]
        res[name] = {
            "n": len(rows),
            "judged": len(judged),
            "supported": _rate(rows, ("supported",)),
            "supported_or_partial": _rate(rows, ("supported", "partial")),
            "unsupported": _rate(rows, ("unsupported",)),
            "counts": {v: sum(1 for r in judged if r["verdict"] == v)
                       for v in ("supported", "partial", "unsupported")},
            "number_checked": len(checked),
            "number_ok_rate": (round(sum(1 for r in checked if r["number_ok"]) / len(checked), 4)
                               if checked else None),
        }
    judged = [r for r in picked if r.get("verdict") != "unknown"]
    res["overall"] = {
        "n": len(picked),
        "judged": len(judged),
        "supported": round(sum(1 for r in judged if r["verdict"] == "supported") / max(1, len(judged)), 4),
    }
    return res


def write_report(path: str | Path, res: dict, picked: list[dict], drafts: int, candidates: int, args) -> None:
    lines = [
        "# 引用准确率抽检",
        "",
        f"- 抽样：{drafts} 个 facet 的草稿里全部引用（{candidates} 条候选，按引用句去重），"
        f"按是否落在本次 top-20 分层各抽 {args.per_stratum} 条，实际 {len(picked)} 条",
        f"- 判定：{config.LLM_MODEL}，temperature 0，只喂“结论句 + 原文片段”，seed {args.seed}，"
        f"判据 {args.rubric}",
        "- 口径提醒：判定者是与 writer 同族的模型，**这不是人工抽检**；所以另给一个不依赖模型的数字校验",
        "",
        "| 分层 | 抽样 | 已判 | supported | partial | unsupported | 支撑率(supported) | 支撑或部分 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in ("grounded", "ungrounded"):
        r = res[name]
        c = r["counts"]
        lines.append(
            f"| {name} | {r['n']} | {r['judged']} | {c['supported']} | {c['partial']} | {c['unsupported']} | "
            f"{r['supported']} | {r['supported_or_partial']} |"
        )
    lines += [
        "",
        f"总体支撑率（supported / 已判）：**{res['overall']['supported']}**（{res['overall']['judged']} 条）",
        "",
        "## 数字校验（不依赖模型）",
        "",
        "结论句里出现的数字（剥掉 chunk_id 后）有没有在原文出现。数字对不上就是硬错，不需要 judge。",
        "",
        "| 分层 | 含数字的条数 | 数字在原文出现的比例 |",
        "|---|---|---|",
    ]
    for name in ("grounded", "ungrounded"):
        r = res[name]
        lines.append(f"| {name} | {r['number_checked']} | {r['number_ok_rate']} |")
    bad = [p for p in picked if p.get("verdict") == "unsupported"][:8]
    if bad:
        lines += ["", "## 判为 unsupported 的例子", ""]
        for item in bad:
            lines.append(f"- **{item['facet']}**（grounded={item['grounded']}）：{item['sentence'][:120]}")
            lines.append(f"  - 判定理由：{item['reason']}")

    Path(path).write_text("\n".join(lines), encoding="utf-8")
    Path(path).with_suffix(".json").write_text(
        json.dumps({"summary": res, "samples": picked}, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--facets", type=int, default=8, help="跑多少个 facet 来收集引用")
    ap.add_argument("--per-stratum", type=int, default=50)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(config.OUTPUTS / "cite_audit.md"))
    ap.add_argument("--reuse", default="", help="复用已判好的 json，只重算数字校验与汇总（不再调模型）")
    ap.add_argument("--rejudge", action="store_true", help="配合 --reuse：用当前判据把样本重判一遍")
    ap.add_argument("--rubric", default="lenient", choices=["lenient", "strict"])
    ap.add_argument("--negcontrol", type=int, default=0, help="配合 --reuse：随机换片段做负对照")
    args = ap.parse_args()

    if args.reuse:
        data = json.loads(Path(args.reuse).read_text(encoding="utf-8"))
        picked = data["samples"]
        if args.negcontrol:
            # 负对照：把结论句和"别人的原文片段"配对再判一次。
            # 如果随机配对也能判出高支撑率，那就说明判定器只会顺着结论读原文，
            # 正样本那个 0.73 什么也证明不了——这一步比多做几十条正样本有用。
            rng2 = random.Random(args.seed + 1)
            pool = picked[:]
            rng2.shuffle(pool)
            pairs = [{**pool[i], "passage": pool[(i + 1) % len(pool)]["passage"],
                      "paired_with": pool[(i + 1) % len(pool)]["facet"]}
                     for i in range(min(args.negcontrol, len(pool)))]
            for i, item in enumerate(pairs, 1):
                judge(item, "strict")
                item["number_ok"] = None
                if i % 10 == 0:
                    print(f"  负对照 {i}/{len(pairs)}")
            judged = [p for p in pairs if p["verdict"] != "unknown"]
            rate = round(sum(1 for p in judged if p["verdict"] == "supported") / max(1, len(judged)), 4)
            lines = [
                "# 引用判定的负对照",
                "",
                f"- {len(pairs)} 条样本：结论句不变，原文片段换成**别的样本的片段**（严格判据）",
                f"- 判出 supported：**{rate}**（{sum(1 for p in judged if p['verdict'] == 'supported')}/{len(judged)} 条）",
                "- 读法：越接近正样本的支撑率，判定器越不可信；接近 0，正样本的 0.73 才有意义",
                "",
                "| 结论句 | 被判 | 理由 |",
                "|---|---|---|",
            ]
            for p in pairs[:12]:
                lines.append(f"| {p['sentence'][:60]} | {p['verdict']} | {p['reason'][:60]} |")
            out_md = Path(args.out).with_name("cite_audit_negcontrol.md")
            out_md.write_text("\n".join(lines), encoding="utf-8")
            out_md.with_suffix(".json").write_text(
                json.dumps({"supported_rate": rate, "samples": pairs}, ensure_ascii=False, indent=1),
                encoding="utf-8")
            print(json.dumps({"n": len(pairs), "supported_rate": rate}, ensure_ascii=False))
            print(f"报告：{out_md}")
            return
        for i, item in enumerate(picked, 1):
            if args.rejudge or "verdict" not in item:
                judge(item, args.rubric)
            item["number_ok"] = number_check(item["sentence"], item["passage"])
            if args.rejudge and i % 10 == 0:
                print(f"  重判 {i}/{len(picked)}")
        res = summarize(picked)
        write_report(args.out, res, picked, len({p["facet"] for p in picked}), len(picked), args)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        print(f"报告：{args.out}")
        return

    if not llm.is_online():
        sys.exit("需要真实模型：设置 RA_LLM_BASE_URL / RA_LLM_MODEL / RA_LLM_API_KEY")

    topics = metrics.load_goldenset(config.ROOT / args.topics)
    units = [(t, f) for t in topics for f in t.get("facets", []) if f.get("must_cite")][: args.facets]
    retriever = Retriever()
    chunk_text = {r["chunk_id"]: r.get("text", "") for r in retriever.records}
    print(f"{len(units)} 个 facet，{len(chunk_text)} 个片段")

    candidates, drafts = [], 0
    for i, (topic, facet) in enumerate(units, 1):
        out = run(facet["query"], retriever)
        draft = out["draft"]
        drafts += 1
        top_chunks = {h["chunk_id"] for h in retriever.search_papers(
            facet["query"], k=20, mode="hybrid", chunk_pool=2000, paper_fuse=True)}
        cited = metrics.CITE_RE.findall(draft)
        seen = set()
        for cid in cited:
            passage = chunk_text.get(cid, "")
            if not passage:
                continue  # #abstract 之类不在 records 里的，这一轮不抽
            for sent in sentences_with(draft, cid):
                key = (cid, sent)
                if key in seen:
                    continue
                seen.add(key)
                candidates.append({
                    "facet": facet["facet_id"],
                    "chunk_id": cid,
                    "grounded": cid in top_chunks,
                    "sentence": sent,
                    "passage": passage[:1200],
                })
        print(f"[{i}/{len(units)}] {facet['facet_id']}: {len(cited)} 引用，累计候选 {len(candidates)}")

    rng = random.Random(args.seed)
    grounded = [c for c in candidates if c["grounded"]]
    ungrounded = [c for c in candidates if not c["grounded"]]
    picked = sample(grounded, args.per_stratum, rng) + sample(ungrounded, args.per_stratum, rng)
    print(f"候选 {len(candidates)}（grounded {len(grounded)} / 未覆盖 {len(ungrounded)}），抽 {len(picked)} 条")

    for i, item in enumerate(picked, 1):
        if "verdict" not in item:
            judge(item)
        item["number_ok"] = number_check(item["sentence"], item["passage"])
        if i % 10 == 0:
            print(f"  判定 {i}/{len(picked)}")

    res = summarize(picked)
    write_report(args.out, res, picked, drafts, len(candidates), args)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"报告：{args.out}")


if __name__ == "__main__":
    main()
