# Milvus 分支实跑

- milvus-lite（`milvus_smoke.db`），collection `vuln_review_chunks`，43887 条 × dim 384
- HNSW + COSINE，ef=64，top-20；与 LocalStore（暴力内积）在 10 个 facet 上对拍

| 指标 | 值 |
|---|---|
| 两边 top-20 的 chunk 重合率（均值） | 1.0 |
| Recall@20 LocalStore | 0.4 |
| Recall@20 Milvus | 0.4 |

重合率不到 1.0 是预期的：HNSW 是近似检索，暴力内积是精确检索，同一批向量排序会有出入。
关键看 Recall@20 没有系统性下降——那才说明索引层没写错。

| facet | Local | Milvus | 重合 |
|---|---|---|---|
| T01-F0 | 0.5 | 0.5 | 1.0 |
| T01-F2 | 0.5 | 0.5 | 1.0 |
| T02-F0 | 0.0 | 0.0 | 1.0 |
| T02-F5 | 0.5 | 0.5 | 1.0 |
| T03-F0 | 0.5 | 0.5 | 1.0 |
| T03-F2 | 0.5 | 0.5 | 1.0 |
| T04-F0 | 0.5 | 0.5 | 1.0 |
| T04-F6 | 0.5 | 0.5 | 1.0 |
| T05-F0 | 0.0 | 0.0 | 1.0 |
| T05-F7 | 0.5 | 0.5 | 1.0 |