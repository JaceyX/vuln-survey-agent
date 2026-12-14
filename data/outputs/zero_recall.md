# 零召回归因（goldenset_v2，深度 200）

- 零召回 facet：**9** 个，共 18 条 must 论文
- 归因分布：21–50 名 9 篇、51–100 名 6 篇、101+ 名 2 篇、未收录 1 篇
- 查询词与该论文标题+摘要**零重叠**：1/18 篇（词表对不上，BM25 与向量都很难救）

| facet | must 论文 | 在语料 | 全文片段数 | 本次名次 | 归因 | 查询词覆盖 | 未被覆盖的词 |
|---|---|---|---|---|---|---|---|
| T05-F0 | Mitigating False Positive Static Analysis Warnings: Progress, Challenges, and Opportunitie | ✅ | 1 | 51 | 51–100 名 | 0.667 | llm, suppression |
| T05-F0 | Assisting Static Analysis with Large Language Models: A ChatGPT Experiment | ✅ | 1 | 87 | 51–100 名 | 0.5 | llm, positive, suppression |
| T06-F0 | Automated Program Repair in the Era of Large Pre-trained Language Models | ✅ | 2 | 48 | 21–50 名 | 0.857 | source |
| T06-F0 | A Survey of Learning-based Automated Program Repair | ✅ | 1 | 45 | 21–50 名 | 0.714 | llm, patches |
| T06-F9 | Less training, more repairing please: revisiting automated program repair via zero-shot le | ✅ | 2 | 44 | 21–50 名 | 0.714 | generation, patch |
| T06-F9 | Copiloting the Copilots: Fusing Large Language Models with Completion Engines for Automate | ✅ | 1 | 60 | 51–100 名 | 0.714 | bug, fixing |
| T13-F4 | Agentic Vulnerability Reasoning on COTS Binaries | ✅ | 1 | 37 | 21–50 名 | 0.5 | agent, generation, reproduction, use |
| T13-F4 | VulnAgent: A Multi-Agent Agentic System for Automated Vulnerability Detection, CWE Classif | ✅ | 1 | 52 | 51–100 名 | 0.375 | concept, proof, reproduction, tool, use |
| T14-F0 | Vulnerability detection with fine-grained interpretations | ✅ | 1 | 35 | 21–50 名 | 0.5 | level, line, llm, localization |
| T14-F0 | Vulnerability Detection with Code Language Models: How Far are We? | ✅ | 1 | 120 | 101+ 名 | 0.25 | fine, grained, level, line, llm, localization |
| T14-F2 |  | ❌ | 0 | — | 未收录 | 0.0 | code, data, flow, graph, localization, property |
| T14-F2 | Dataflow Analysis-Inspired Deep Learning for Efficient Vulnerability Detection | ✅ | 1 | 49 | 21–50 名 | 0.571 | flow, localization, property |
| T15-F3 | Prompt-Enhanced Software Vulnerability Detection Using ChatGPT | ✅ | 1 | 48 | 21–50 名 | 0.429 | contract, llm, smart, tuning |
| T15-F3 | Large Language Model-Powered Smart Contract Vulnerability Detection: New Perspectives | ✅ | 1 | 23 | 21–50 名 | 0.714 | prompt, tuning |
| T16-F0 | Data Quality for Software Vulnerability Datasets | ✅ | 1 | 79 | 51–100 名 | 0.429 | code, construction, dataset, evaluation |
| T16-F0 | DiverseVul: A New Vulnerable Source Code Dataset for Deep Learning Based Vulnerability Det | ✅ | 71 | 32 | 21–50 名 | 0.571 | benchmark, construction, evaluation |
| T19-F2 | VulKiller: Java Web Vulnerability Detection with Code Property Graph and Large Language Mo | ✅ | 1 | 67 | 51–100 名 | 0.429 | dependence, prioritization, program, scoring |
| T19-F2 | FixV2W: Correcting Invalid CVE-CWE Mappings with Knowledge Graph Embeddings | ✅ | 59 | 135 | 101+ 名 | 0.429 | dependence, prioritization, program, scoring |

怎么读这张表：**未收录**说明必须扩大采集或换检索源；**进不了前 200** + 查询词覆盖低，说明问法和论文用词是两套语言，改措辞能救一部分（v2 已救回 3 个）；**21–50 名**才是真正「差一口气」的，值得动排序。