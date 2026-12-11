"""边界集双人复核的一致性：原始一致率 + Cohen's κ（三值：留 / 删 / 不确定）。

用得上的场景：第二标注员填完 `boundary_review.xlsx` 的「你的判断」列，导出 CSV 后跑这个脚本。

⚠️ 一个必须先知道的事：如果第一标注员在这 47 条上全部标「留」（现状就是如此），
κ 的期望一致率 pe = 1，公式退化成 0/0——**此时 κ 无意义，只能用原始一致率说话**。
想要 κ，第一标注员得用同一套三值口径重新判一遍（允许自己改判成「删」或「不确定」）。
脚本会检测这种情况并明确提示，不假装算出了一个数。

用法：
  python scripts/kappa.py --sheet ./filled.csv --labels 留
  python scripts/kappa.py --sheet ./filled.csv --first ./first.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

LABELS = {"留": "留", "include": "留", "y": "留", "1": "留",
          "删": "删", "exclude": "删", "n": "删", "0": "删",
          "不确定": "不确定", "uncertain": "不确定", "?": "不确定"}
ORDER = ["留", "删", "不确定"]


def norm(x: str) -> str:
    return LABELS.get((x or "").strip().lower(), "") or LABELS.get((x or "").strip(), "")


def read_labels(path: Path, col: str = "你的判断（留/删/不确定）") -> dict[str, str]:
    """读 CSV：编号 → 判断。列名找不到时退化为按第二列取。"""
    out: dict[str, str] = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return out
    head = rows[0]
    try:
        i_id = head.index("编号")
    except ValueError:
        i_id = 0
    if col in head:
        i_lab = head.index(col)
    else:
        cand = [i for i, h in enumerate(head) if "判断" in h]
        i_lab = cand[0] if cand else 1
    for r in rows[1:]:
        if len(r) <= max(i_id, i_lab):
            continue
        pid, lab = r[i_id].strip(), norm(r[i_lab])
        if pid and lab:
            out[pid] = lab
    return out


def kappa(a: list[str], b: list[str]) -> tuple[float, float]:
    """返回 (原始一致率, Cohen's κ)。pe == 1 时 κ 记 nan。"""
    n = len(a)
    if n == 0:
        return float("nan"), float("nan")
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in ORDER)
    k = float("nan") if abs(1 - pe) < 1e-12 else (po - pe) / (1 - pe)
    return po, k


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", required=True, help="第二标注员填好的 CSV（需含「编号」与判断列）")
    ap.add_argument("--first", help="第一标注员 CSV（同样两列）；不给则视为全部标「留」")
    args = ap.parse_args()

    second = read_labels(Path(args.sheet))
    first = read_labels(Path(args.first)) if args.first else {}
    ids = sorted(second, key=lambda x: (len(x), x))
    if not ids:
        print("没读到有效判断（检查列名是否为「你的判断（留/删/不确定）」）", file=sys.stderr)
        return 2

    a = [first.get(i, "留") for i in ids]
    b = [second[i] for i in ids]
    po, k = kappa(a, b)

    print(f"可比条目 {len(ids)}")
    print(f"原始一致率 po = {po:.3f}")
    if k != k:  # nan
        print("Cohen's κ = 不适用（第一标注员在这批上标签恒定，pe=1，公式退化为 0/0）")
        print("→ 报告里只能写原始一致率，或让第一标注员用三值口径重判后再算 κ。")
    else:
        print(f"Cohen's κ = {k:.3f}")
        level = "差" if k < 0.2 else "一般" if k < 0.4 else "中等" if k < 0.6 else "较好" if k < 0.8 else "很好"
        print(f"（Landis & Koch 口径：{level}）")

    diff = [(i, x, y) for i, x, y in zip(ids, a, b) if x != y]
    print(f"分歧 {len(diff)} 条")
    for i, x, y in diff[:30]:
        print(f"  #{i}: 第一={x} / 第二={y}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
