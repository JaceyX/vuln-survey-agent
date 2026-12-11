# goldenset_silver

机器预填的 silver 评测集，用于看水位。

- `must_cite` 来自 `goldenset/T*.json` 的 `prefill` 字段（被引 + 全文可用 + 路线匹配的启发式打分）
- **不是人工标注，不能对外当 Recall 报，也不能写进简历**
- 人工确认后请回到 `goldenset/` 填 `must_cite` 并标 `frozen`
