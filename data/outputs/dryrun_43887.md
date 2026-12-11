# 检索层干跑对比（DRYRUN，非正式指标）

- 索引：`bge_small`，embedder：`fastembed:BAAI/bge-small-en-v1.5`，dim 由索引决定
- 主题：20 个，每主题临时 must = 候选前 5 篇（机器挑的，有噪声）
- 指标：论文级 Recall@20（先取 160 片段再去重到 20 篇）

| 模式 | Recall@20 | MRR | 平均耗时 |
|---|---|---|---|
| sparse | 0.120 | 0.193 | 0.08s |
| dense | 0.150 | 0.064 | 0.01s |
| hybrid | 0.170 | 0.090 | 0.09s |

## 每主题 Recall

| 主题 | sparse | dense | hybrid |
|---|---|---|---|
| T01 LLM-based vulnerability dete | 0.00 | 0.20 | 0.20 |
| T02 dataset leakage and benchmar | 0.20 | 0.20 | 0.40 |
| T03 graph neural network vulnera | 0.00 | 0.20 | 0.20 |
| T04 binary vulnerability detecti | 0.20 | 0.20 | 0.20 |
| T05 static analysis false positi | 0.00 | 0.00 | 0.00 |
| T06 automated program repair | 0.20 | 0.20 | 0.20 |
| T07 patch correctness assessment | 0.60 | 0.40 | 0.60 |
| T08 LLM agent repository level i | 0.00 | 0.00 | 0.00 |
| T09 coverage guided fuzzing | 0.00 | 0.00 | 0.00 |
| T10 directed fuzzing and distanc | 0.20 | 0.00 | 0.20 |
| T11 memory safety sanitizer and  | 0.00 | 0.20 | 0.20 |
| T12 CWE classification and weakn | 0.00 | 0.20 | 0.20 |
| T13 vulnerability reproduction a | 0.20 | 0.20 | 0.20 |
| T14 vulnerability localization | 0.00 | 0.00 | 0.00 |
| T15 smart contract vulnerability | 0.40 | 0.20 | 0.20 |
| T16 vulnerability datasets and b | 0.00 | 0.40 | 0.20 |
| T17 security of LLM code agents | 0.40 | 0.40 | 0.40 |
| T18 automated exploit generation | 0.00 | 0.00 | 0.00 |
| T19 vulnerability prioritization | 0.00 | 0.00 | 0.00 |
| T20 security patch identificatio | 0.00 | 0.00 | 0.00 |

> 这不是可对外报的 Recall：must 集来自候选池，含 GNN 类噪声，且未冻结。