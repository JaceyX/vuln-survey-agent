# 审稿器注入实验

- 样本：1 份合规草稿 + 5 个单点注入变体；判据是 `pipeline.review()`
- 结果：五类注入**全部点名**（5/5），干净草稿误报 0 条

| 变体 | 应报 | 实报 | 一致 |
|---|---|---|---|
| clean | （无） | （无） | ✅ |
| M1 编造 chunk_id | invalid_citation | invalid_citation | ✅ |
| M2 引用真实但没给过 writer | ungrounded_citation | ungrounded_citation | ✅ |
| M3 漏写冲突 | missing_conflict | missing_conflict | ✅ |
| M4 整篇零引用 | missing_conflict, no_citations | missing_conflict, no_citations | ✅ |
| M5 子问题零证据 | thin_coverage | thin_coverage | ✅ |

结论口径：这证明审稿门槛**在错误真的出现时能拦住**，所以十次消融零触发应读作"writer 的 prompt 硬约束已把这几类错压住"，而不是"审稿器没用"。它同时说明这个门不判内容质量（结论对不对、写得像不像综述），只判引用与覆盖。