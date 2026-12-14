# 离线演示报告

> 哈希 embedder + MockLLM 跑通，仅验证链路；指标不可写入简历。

## 语料
- 论文 7 篇（输入 8，合并 1，去重率 0.125）
- 片段 7 个，向量维度 256

## 检索对比（dense vs hybrid）
| 主题 | dense Recall@10 | hybrid Recall@10 | hybrid MRR |
|---|---|---|---|
| LLM-based vulnerability detection | 1.0 | 1.0 | 1.0 |
| patch correctness and repair | 1.0 | 1.0 | 1.0 |

## 流水线
- 子问题：4 个，回环 1 轮，降级：False
- 引用核验：7 条引用，无效 0，通过率 1.0
- 耗时合计：2.9 ms

## 草稿片段
```
# LLM 漏洞检测 研究综述（草稿）

## LLM 漏洞检测 的检测方法与代表性工作
- We benchmark large language models on vulnerability detection across four datasets and find substantial gaps under distribution shift. [arxiv:2401.00001#abstract#0]
- We quantify duplicate functions across train and test splits in widely used vulnerability datasets, finding leakage rates above 30 percent. [arxiv:2401.00002#abstract#0]
- We combine code property graphs with graph neural networks and report improved recall on buffer overflow detection. [arxiv:2401.00003#abstract#0]

## LLM 漏洞检测 常用数据集与评测口径
- We survey 42 automated patch correctness assessment techniques and find that most are evaluated on fewer than 300 patches. [arxiv:2401.00004#abstract#0]
- A learned triage model reduces static analyzer false positives by 47 percent while keeping recall above 0.9. [arxiv:2401.00006#abstract#0]

## LLM 漏洞检测 现有方法的局限与失效场景
- We show retrieval over API documentation improves patch plausibility, but does not improve test pass rates on Defects4J. [arxiv:2401.00005#abstract#0]
- We evaluate agentic repair on 500 real world vulnerabilities and report a 31 percent fix rate with sandbox verification. [arxiv:2401.00007#abstract#0]

```