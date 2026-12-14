# goldenset v2

- `query` 是为第二版重写的检索式，`query_v1` 保留原值，便于两版对照。
- `must_cite` 与 v1 **完全一致**：重写的只是查询式，不是答案。
- 规则见 `scripts/rewrite_queries.py` 顶部注释（研究对象 + 任务动作 + 摘要术语，8–12 词）。
- 两版都冻结、都报数；v2 不覆盖 v1，`--topics goldenset_v2` 才用它。
