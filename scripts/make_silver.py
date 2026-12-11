"""把 `prefill`（机器推荐）复制成 `must_cite`，生成 **silver** 评测集，用来先看一眼能力水位。

    python scripts/make_silver.py
    RA_INDEX_NAME=bge_small RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5 \
      python scripts/eval_goldenset.py --topics goldenset_silver --no-pipeline --out data/outputs/eval_silver.md

⚠️ silver ≠ frozen。它由机器推荐生成，存在"按可检索性偏置"的风险，
只能用来回答"现在这套系统大概什么水位"，**不能写进简历、不能对外当 Recall 报**。
人工确认后请改 goldenset/ 里的 must_cite 并标 frozen，那才是正式指标。
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config


def main() -> None:
    src = config.ROOT / "goldenset"
    dst = config.ROOT / "goldenset_silver"
    dst.mkdir(exist_ok=True)

    topics = 0
    facets = 0
    for path in sorted(src.glob("T*.json")):
        topic = json.loads(path.read_text(encoding="utf-8"))
        n = 0
        for facet in topic.get("facets", []):
            prefill = facet.get("prefill") or []
            facet["must_cite"] = prefill
            n += len(prefill)
            if prefill:
                facets += 1
        topic["status"] = "silver"
        topic["note_silver"] = "must_cite 由 scripts/make_silver.py 从 prefill 复制，未经人工确认，不可对外引用"
        (dst / path.name).write_text(json.dumps(topic, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        topics += 1
        print(f"{topic['topic_id']}: {n} 条 must")

    # 规范文件照抄，方便别人知道这个目录是什么
    spec = src / "_SPEC.md"
    if spec.exists():
        shutil.copy(spec, dst / "_SPEC.md")
    (dst / "README.md").write_text(
        "# goldenset_silver\n\n"
        "机器预填的 silver 评测集，用于看水位。\n\n"
        "- `must_cite` 来自 `goldenset/T*.json` 的 `prefill` 字段（被引 + 全文可用 + 路线匹配的启发式打分）\n"
        "- **不是人工标注，不能对外当 Recall 报，也不能写进简历**\n"
        "- 人工确认后请回到 `goldenset/` 填 `must_cite` 并标 `frozen`\n",
        encoding="utf-8",
    )
    print(f"\n{topics} 个主题 / {facets} 个非空 facet 已写入 {dst}")


if __name__ == "__main__":
    main()
