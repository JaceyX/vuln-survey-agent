# goldenset 勾选清单（facet 版）

规则：每个 **facet** 里勾 2–4 篇填进同名 JSON 的 `facets[i].must_cite`，全部填完把 `status` 改成 `frozen` 并记日期。
判断标准是“这个子问题上漏了这篇就算失败”，不要按被引数照抄。

> 题目被拆成子问题的原因：一个类目名在语料里能命中 180+ 篇同质论文，单查询 Recall@20 被锁在 0.1–0.2，
> 拆到子问题后每个 facet 只需 2–4 篇 must，指标才反映真实能力。证据见 `data/outputs/w2_retrieval.md`。

## T01 LLM-based vulnerability detection
LLM/大模型做漏洞检测，含 prompt、微调、agent 三种路线

### T01-F0 · 主题主干
query：`LLM-based vulnerability detection`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 379 | LineVD: statement-level vulnerability detection using graph neural networks | `doi:10.1145/3524842.3527949` |
| ★ | 2 | 2026 | 252 | vul-rag: Enhancing LLM-based Vulnerability Detection via Knowledge-level RAG | `doi:10.1145/3797277` |
|  | 3 | 2025 | 171 | Finetuning Large Language Models for Vulnerability Detection | `doi:10.1109/access.2025.3546700` |
|  | 4 | 2024 | 153 | Dataflow Analysis-Inspired Deep Learning for Efficient Vulnerability Detection | `doi:10.1145/3597503.3623345` |
|  | 5 | 2024 | 140 | To Err is Machine: Vulnerability Detection Challenges LLM Reasoning | `doi:10.48550/arxiv.2403.17218` |

### T01-F2 · 图 / 程序依赖 / 代码表示
query：`LLM-based vulnerability detection graph code property graph`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 379 | LineVD: statement-level vulnerability detection using graph neural networks | `doi:10.1145/3524842.3527949` |
| ★ | 2 | 2024 | 153 | Dataflow Analysis-Inspired Deep Learning for Efficient Vulnerability Detection | `doi:10.1145/3597503.3623345` |
|  | 3 | 2025 | 131 | LLMxCPG: Context-Aware Vulnerability Detection Through Code Property Graph-Guide | `doi:10.48550/arxiv.2507.16585` |
|  | 4 | 2023 | 43 | Interpreters for GNN-Based Vulnerability Detection: Are We There Yet? | `doi:10.1145/3597926.3598145` |


## T02 dataset leakage and benchmark validity in vulnerability detection
数据集泄漏、重复函数、评测口径失效

### T02-F0 · 主题主干
query：`dataset leakage and benchmark validity in vulnerability detection`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 899 | LexGLUE: A Benchmark Dataset for Legal Language Understanding in English | `doi:10.18653/v1/2022.acl-long.297` |
|  | 2 | 2025 | 555 | Vulnerability Detection with Code Language Models: How Far are We? | `doi:10.1109/icse55347.2025.00038` |
| ★ | 3 | 2023 | 531 | DiverseVul: A New Vulnerable Source Code Dataset for Deep Learning Based Vulnera | `doi:10.1145/3607199.3607242` |
|  | 4 | 2025 | 256 | LLMs in Software Security: A Survey of Vulnerability Detection Techniques and In | `doi:10.1145/3769082` |
|  | 5 | 2021 | 256 | D2A: A Dataset Built for AI-Based Vulnerability Detection Methods Using Differen | `doi:10.1109/icse-seip52600.2021.00020` |

### T02-F5 · 基准与数据集
query：`dataset leakage and benchmark validity in vulnerability detection benchmark dataset`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 899 | LexGLUE: A Benchmark Dataset for Legal Language Understanding in English | `doi:10.18653/v1/2022.acl-long.297` |
| ★ | 2 | 2023 | 531 | DiverseVul: A New Vulnerable Source Code Dataset for Deep Learning Based Vulnera | `doi:10.1145/3607199.3607242` |
|  | 3 | 2021 | 256 | D2A: A Dataset Built for AI-Based Vulnerability Detection Methods Using Differen | `doi:10.1109/icse-seip52600.2021.00020` |
|  | 4 | 2021 | 95 | Gradient Leakage Attack Resilient Deep Learning | `doi:10.1109/tifs.2021.3139777` |
|  | 5 | 2025 | 86 | LessLeak-Bench: A First Investigation of Data Leakage in LLMs Across 83 Software | `doi:10.48550/arxiv.2502.06215` |


## T03 graph neural network vulnerability detection code property graph
CPG/GNN/图表示

### T03-F0 · 主题主干
query：`graph neural network vulnerability detection code property graph`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 379 | LineVD: statement-level vulnerability detection using graph neural networks | `doi:10.1145/3524842.3527949` |
|  | 2 | 2026 | 344 | Graph Neural Networks for Graphs With Heterophily: A Survey | `doi:10.1109/tkde.2026.3680353` |
|  | 3 | 2021 | 274 | BGNN4VD: Constructing Bidirectional Graph Neural-Network for Vulnerability Detec | `doi:10.1016/j.infsof.2021.106576` |
| ★ | 4 | 2022 | 267 | ReGVD: Revisiting Graph Neural Networks for Vulnerability Detection | `doi:10.1145/3510454.3516865` |
|  | 5 | 2021 | 178 | Locally Private Graph Neural Networks | `doi:10.1145/3460120.3484565` |

### T03-F2 · 图 / 程序依赖 / 代码表示
query：`graph neural network vulnerability detection code property graph graph code property graph`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 379 | LineVD: statement-level vulnerability detection using graph neural networks | `doi:10.1145/3524842.3527949` |
|  | 2 | 2026 | 344 | Graph Neural Networks for Graphs With Heterophily: A Survey | `doi:10.1109/tkde.2026.3680353` |
|  | 3 | 2021 | 274 | BGNN4VD: Constructing Bidirectional Graph Neural-Network for Vulnerability Detec | `doi:10.1016/j.infsof.2021.106576` |
| ★ | 4 | 2022 | 267 | ReGVD: Revisiting Graph Neural Networks for Vulnerability Detection | `doi:10.1145/3510454.3516865` |
|  | 5 | 2021 | 178 | Locally Private Graph Neural Networks | `doi:10.1145/3460120.3484565` |


## T04 binary vulnerability detection
二进制侧：函数相似性、补丁差分、跨架构

### T04-F0 · 主题主干
query：`binary vulnerability detection`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 352 | VulBERTa: Simplified Source Code Pre-Training for Vulnerability Detection | `doi:10.1109/ijcnn55064.2022.9892280` |
|  | 2 | 2023 | 161 | VulHawk: Cross-architecture Vulnerability Detection with Entropy-based Binary Co | `doi:10.14722/ndss.2023.24415` |
| ★ | 3 | 2023 | 129 | Evaluation of ChatGPT Model for Vulnerability Detection | `doi:10.48550/arxiv.2304.07232` |
|  | 4 | 2023 | 54 | VulANalyzeR: Explainable Binary Vulnerability Detection with Multi-task Learning | `doi:10.1145/3585386` |
|  | 5 | 2022 | 44 | The Convergence of Source Code and Binary Vulnerability Discovery -- A Case Stud | `doi:10.1145/3488932.3497764` |

### T04-F6 · 二进制与跨架构
query：`binary vulnerability detection binary firmware assembly`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 161 | VulHawk: Cross-architecture Vulnerability Detection with Entropy-based Binary Co | `doi:10.14722/ndss.2023.24415` |
|  | 2 | 2023 | 54 | VulANalyzeR: Explainable Binary Vulnerability Detection with Multi-task Learning | `doi:10.1145/3585386` |
|  | 3 | 2022 | 44 | The Convergence of Source Code and Binary Vulnerability Discovery -- A Case Stud | `doi:10.1145/3488932.3497764` |
| ★ | 4 | 2023 | 26 | Deep-Learning-Based Vulnerability Detection in Binary Executables | `doi:10.1007/978-3-031-30122-3_28` |
|  | 5 | 2025 | 25 | VulBinLLM: LLM-powered Vulnerability Detection for Stripped Binaries | `doi:10.48550/arxiv.2505.22010` |


## T05 static analysis false positive suppression
告警降噪、triage、开发者反馈闭环

### T05-F0 · 主题主干
query：`static analysis false positive suppression`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 256 | LLMs in Software Security: A Survey of Vulnerability Detection Techniques and In | `doi:10.1145/3769082` |
| ★ | 2 | 2021 | 256 | D2A: A Dataset Built for AI-Based Vulnerability Detection Methods Using Differen | `doi:10.1109/icse-seip52600.2021.00020` |
|  | 3 | 2023 | 193 | Software Vulnerability Detection using Large Language Models | `doi:10.1109/issrew60843.2023.00058` |
|  | 4 | 2023 | 105 | Assisting Static Analysis with Large Language Models: A ChatGPT Experiment | `doi:10.1145/3611643.3613078` |
|  | 5 | 2023 | 94 | Mitigating False Positive Static Analysis Warnings: Progress, Challenges, and Op | `doi:10.1109/tse.2023.3329667` |

### T05-F7 · 静态分析与告警降噪
query：`static analysis false positive suppression static analysis false positive`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 105 | Assisting Static Analysis with Large Language Models: A ChatGPT Experiment | `doi:10.1145/3611643.3613078` |
|  | 2 | 2023 | 94 | Mitigating False Positive Static Analysis Warnings: Progress, Challenges, and Op | `doi:10.1109/tse.2023.3329667` |
|  | 3 | 2022 | 85 | Learning to reduce false positives in analytic bug detectors | `doi:10.1145/3510003.3510153` |
|  | 4 | 2024 | 44 | Effectiveness of ChatGPT for Static Analysis: How Far Are We? | `doi:10.1145/3664646.3664777` |
| ★ | 5 | 2024 | 42 | FuzzSlice: Pruning False Positives in Static Analysis Warnings through Function- | `doi:10.1145/3597503.3623321` |

### T05-F5 · 基准与数据集
query：`static analysis false positive suppression benchmark dataset`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2021 | 256 | D2A: A Dataset Built for AI-Based Vulnerability Detection Methods Using Differen | `doi:10.1109/icse-seip52600.2021.00020` |
| ★ | 2 | 2025 | 46 | CASTLE: Benchmarking Dataset for Static Code Analyzers and LLMs Towards CWE Dete | `doi:10.1007/978-3-031-98208-8_15` |


## T06 automated program repair
自动修复主干方法（模板/搜索/学习）

### T06-F0 · 主题主干
query：`automated program repair`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 921 | Automated Program Repair in the Era of Large Pre-trained Language Models | `doi:10.1109/icse48619.2023.00129` |
| ★ | 2 | 2022 | 447 | Less training, more repairing please: revisiting automated program repair via ze | `doi:10.1145/3540250.3549101` |
|  | 3 | 2023 | 306 | A Survey of Learning-based Automated Program Repair | `doi:10.1145/3631974` |
|  | 4 | 2023 | 258 | Copiloting the Copilots: Fusing Large Language Models with Completion Engines fo | `doi:10.1145/3611643.3616271` |
|  | 5 | 2021 | 218 | Applying CodeBERT for Automated Program Repair of Java Simple Bugs | `doi:10.1109/msr52588.2021.00063` |

### T06-F9 · 补丁与修复
query：`automated program repair patch program repair`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 921 | Automated Program Repair in the Era of Large Pre-trained Language Models | `doi:10.1109/icse48619.2023.00129` |
| ★ | 2 | 2023 | 306 | A Survey of Learning-based Automated Program Repair | `doi:10.1145/3631974` |
|  | 3 | 2023 | 258 | Copiloting the Copilots: Fusing Large Language Models with Completion Engines fo | `doi:10.1145/3611643.3616271` |
|  | 4 | 2021 | 218 | Applying CodeBERT for Automated Program Repair of Java Simple Bugs | `doi:10.1109/msr52588.2021.00063` |
|  | 5 | 2024 | 205 | ThinkRepair: Self-Directed Automated Program Repair | `doi:10.1145/3650212.3680359` |

### T06-F3 · prompt 与微调
query：`automated program repair fine-tuning prompt`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 447 | Less training, more repairing please: revisiting automated program repair via ze | `doi:10.1145/3540250.3549101` |
| ★ | 2 | 2023 | 197 | An Empirical Study on Fine-Tuning Large Language Models of Code for Automated Pr | `doi:10.1109/ase56229.2023.00181` |


## T07 patch correctness assessment
补丁正确性判定，含过拟合补丁

### T07-F0 · 主题主干
query：`patch correctness assessment`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 89 | Context-Aware Code Change Embedding for Better Patch Correctness Assessment | `doi:10.1145/3505247` |
| ★ | 2 | 2023 | 67 | Invalidator: Automated Patch Correctness Assessment via Semantic and Syntactic R | `doi:10.1109/tse.2023.3255177` |
|  | 3 | 2024 | 59 | APPT: Boosting Automated Patch Correctness Prediction via Fine-Tuning Pre-Traine | `doi:10.1109/tse.2024.3354969` |
|  | 4 | 2022 | 57 | Patch correctness assessment in automated program repair based on the impact of  | `doi:10.1145/3533767.3534368` |
|  | 5 | 2022 | 54 | Is this Change the Answer to that Problem? Correlating Descriptions of Bug and C | `doi:10.1145/3551349.3556914` |

### T07-F9 · 补丁与修复
query：`patch correctness assessment patch program repair`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 89 | Context-Aware Code Change Embedding for Better Patch Correctness Assessment | `doi:10.1145/3505247` |
| ★ | 2 | 2023 | 67 | Invalidator: Automated Patch Correctness Assessment via Semantic and Syntactic R | `doi:10.1109/tse.2023.3255177` |
|  | 3 | 2022 | 57 | Patch correctness assessment in automated program repair based on the impact of  | `doi:10.1145/3533767.3534368` |
|  | 4 | 2022 | 54 | Is this Change the Answer to that Problem? Correlating Descriptions of Bug and C | `doi:10.1145/3551349.3556914` |
|  | 5 | 2022 | 51 | Predicting Patch Correctness Based on the Similarity of Failing Test Cases | `doi:10.1145/3511096` |

### T07-F3 · prompt 与微调
query：`patch correctness assessment fine-tuning prompt`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2024 | 59 | APPT: Boosting Automated Patch Correctness Prediction via Fine-Tuning Pre-Traine | `doi:10.1109/tse.2024.3354969` |
| ★ | 2 | 2023 | 20 | PatchZero: Zero-Shot Automatic Patch Correctness Assessment | `doi:10.48550/arxiv.2303.00202` |


## T08 LLM agent repository level issue resolution
仓库级修 issue / SWE-bench 类

### T08-F0 · 主题主干
query：`LLM agent repository level issue resolution`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 256 | LLMs in Software Security: A Survey of Vulnerability Detection Techniques and In | `doi:10.1145/3769082` |
| ★ | 2 | 2026 | 121 | AgentLeak: A Benchmark for Internal-Channel Privacy Leakage in Multi-Agent LLM S | `doi:10.1109/access.2026.3704541` |
|  | 3 | 2024 | 42 | Enhancing Automated Program Repair with Solution Design | `doi:10.1145/3691620.3695537` |
|  | 4 | 2026 | 8 | Parameter-Efficient Fine-Tuning With Attributed Patch Semantic Graph for Automat | `doi:10.1109/tse.2026.3684016` |
|  | 5 | 2025 | 7 | SpecDetect4ML: Detecting Non-Local ML Code Smells with Code Property Graphs | `doi:10.48550/arxiv.2509.20491` |

### T08-F4 · agent / 工具调用
query：`LLM agent repository level issue resolution agent tool use`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2026 | 121 | AgentLeak: A Benchmark for Internal-Channel Privacy Leakage in Multi-Agent LLM S | `doi:10.1109/access.2026.3704541` |
| ★ | 2 | 2026 | 0 | Trojan Horse: Automated Repository Poisoning against Coding Agents | `arxiv:2610.23109` |
|  | 3 | 2025 | 0 | From Trace to Line: LLM Agent for Real-World OSS Vulnerability Localization | `arxiv:2510.02389` |
|  | 4 | 2026 | 0 | AgentXploit: Autonomous Repository-to-Runtime Red-Teaming for AI Agents | `arxiv:2609.31318` |
|  | 5 | 2026 | 0 | Context Matters: Repository-Aware Security Analysis of the Agent Skill Ecosystem | `arxiv:2603.16572` |

### T08-F9 · 补丁与修复
query：`LLM agent repository level issue resolution patch program repair`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2024 | 42 | Enhancing Automated Program Repair with Solution Design | `doi:10.1145/3691620.3695537` |
| ★ | 2 | 2026 | 1 | Improving Automated Patch Correctness Assessment by Designing LLM-Based Oracles | `doi:10.1109/icst69053.2026.00041` |

### T08-F2 · 图 / 程序依赖 / 代码表示
query：`LLM agent repository level issue resolution graph code property graph`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 7 | SpecDetect4ML: Detecting Non-Local ML Code Smells with Code Property Graphs | `doi:10.48550/arxiv.2509.20491` |
| ★ | 2 | 2026 | 0 | LLM Agents for Bug Localization in Cloud-Native Network Functions via Code Prope | `openalex:W7197134613` |


## T09 coverage guided fuzzing
AFL 系与后续改进

### T09-F0 · 主题主干
query：`coverage guided fuzzing`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2024 | 160 | FuzzLLM: A Novel and Universal Fuzzing Framework for Proactively Discovering Jai | `doi:10.1109/icassp48485.2024.10448041` |
| ★ | 2 | 2024 | 42 | FuzzSlice: Pruning False Positives in Static Analysis Warnings through Function- | `doi:10.1145/3597503.3623321` |
|  | 3 | 2023 | 12 | Automated Program Repair from Fuzzing Perspective | `doi:10.1145/3597926.3598101` |
|  | 4 | 2026 | 3 | PromptAudit: Auditing Prompt Sensitivity in LLM-Based Vulnerability Detection | `doi:10.48550/arxiv.2605.24171` |
|  | 5 | 2026 | 2 | Multi-Perspective Agentic Program Repair via Code Property Graphs and Temporal E | `doi:10.48550/arxiv.2607.12605` |

### T09-F8 · 模糊测试
query：`coverage guided fuzzing coverage guided fuzzing`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2024 | 160 | FuzzLLM: A Novel and Universal Fuzzing Framework for Proactively Discovering Jai | `doi:10.1109/icassp48485.2024.10448041` |
|  | 2 | 2023 | 12 | Automated Program Repair from Fuzzing Perspective | `doi:10.1145/3597926.3598101` |
| ★ | 3 | 2024 | 0 | FOX: Coverage-guided Fuzzing as Online Stochastic Control | `arxiv:2406.04517` |
|  | 4 | 2024 | 0 | CovRL: Fuzzing JavaScript Engines with Coverage-Guided Reinforcement Learning fo | `arxiv:2402.12222` |
|  | 5 | 2025 | 0 | Intelligent Graybox Fuzzing via ATPG-Guided Seed Generation and Submodule Analys | `arxiv:2509.20808` |

### T09-F3 · prompt 与微调
query：`coverage guided fuzzing fine-tuning prompt`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2026 | 3 | PromptAudit: Auditing Prompt Sensitivity in LLM-Based Vulnerability Detection | `doi:10.48550/arxiv.2605.24171` |
| ★ | 2 | 2023 | 0 | Prompt Fuzzing for Fuzz Driver Generation | `arxiv:2312.17677` |


## T10 directed fuzzing and distance guided fuzzing
定向模糊测试、到达目标点

### T10-F0 · 主题主干
query：`directed fuzzing and distance guided fuzzing`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2024 | 205 | ThinkRepair: Self-Directed Automated Program Repair | `doi:10.1145/3650212.3680359` |
| ★ | 2 | 2024 | 160 | FuzzLLM: A Novel and Universal Fuzzing Framework for Proactively Discovering Jai | `doi:10.1109/icassp48485.2024.10448041` |
|  | 3 | 2024 | 42 | FuzzSlice: Pruning False Positives in Static Analysis Warnings through Function- | `doi:10.1145/3597503.3623321` |
|  | 4 | 2023 | 12 | Automated Program Repair from Fuzzing Perspective | `doi:10.1145/3597926.3598101` |
|  | 5 | 2025 | 0 | Beyond Imprecise Distance Metrics: Trace-Guided Directed Greybox Fuzzing via LLM | `arxiv:2510.23101` |

### T10-F8 · 模糊测试
query：`directed fuzzing and distance guided fuzzing coverage guided fuzzing`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2024 | 160 | FuzzLLM: A Novel and Universal Fuzzing Framework for Proactively Discovering Jai | `doi:10.1109/icassp48485.2024.10448041` |
|  | 2 | 2023 | 12 | Automated Program Repair from Fuzzing Perspective | `doi:10.1145/3597926.3598101` |
| ★ | 3 | 2025 | 0 | Beyond Imprecise Distance Metrics: Trace-Guided Directed Greybox Fuzzing via LLM | `arxiv:2510.23101` |
|  | 4 | 2022 | 0 | $MC^2$: Rigorous and Efficient Directed Greybox Fuzzing | `arxiv:2208.14530` |
|  | 5 | 2026 | 0 | Rust and Go directed fuzzing with LibAFL-DiFuzz | `arxiv:2601.22772` |


## T11 memory safety sanitizer and detection
sanitizer、UAF/溢出检测

### T11-F0 · 主题主干
query：`memory safety sanitizer and detection`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 158 | MVD: memory-related vulnerability detection based on flow-sensitive graph neural | `doi:10.1145/3510003.3510219` |
| ★ | 2 | 2026 | 121 | AgentLeak: A Benchmark for Internal-Channel Privacy Leakage in Multi-Agent LLM S | `doi:10.1109/access.2026.3704541` |
|  | 3 | 2025 | 25 | VulBinLLM: LLM-powered Vulnerability Detection for Stripped Binaries | `doi:10.48550/arxiv.2505.22010` |
|  | 4 | 2024 | 11 | Vulnerabilities of Large Language Models to Adversarial Attacks | `doi:10.18653/v1/2024.acl-tutorials.5` |
|  | 5 | 2025 | 8 | A Scalable Framework for Interpretable Binary Vulnerability Analysis Using Data  | `doi:10.65025/icaic25164a` |

### T11-F6 · 二进制与跨架构
query：`memory safety sanitizer and detection binary firmware assembly`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 25 | VulBinLLM: LLM-powered Vulnerability Detection for Stripped Binaries | `doi:10.48550/arxiv.2505.22010` |
| ★ | 2 | 2021 | 2 | Binary Vulnerability Mining Based on Long Short-Term Memory Network | `doi:10.23919/wac50355.2021.9559467` |
|  | 3 | 2025 | 1 | A Binary Vulnerability Similarity Detection Model Based on Deep Graph Matching | `doi:10.26689/jera.v9i5.12398` |

### T11-F4 · agent / 工具调用
query：`memory safety sanitizer and detection agent tool use`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2026 | 121 | AgentLeak: A Benchmark for Internal-Channel Privacy Leakage in Multi-Agent LLM S | `doi:10.1109/access.2026.3704541` |
| ★ | 2 | 2026 | 2 | VulnAgent: A Multi-Agent Agentic System for Automated Vulnerability Detection, C | `doi:10.1109/ibcast71075.2026.11762223` |

### T11-F7 · 静态分析与告警降噪
query：`memory safety sanitizer and detection static analysis false positive`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2026 | 1 | Mitigating False Positives in Static Memory Safety Analysis of Rust Programs via | `doi:10.48550/arxiv.2605.04000` |
| ★ | 2 | 2025 | 0 | Tech-ASan: Two-stage check for Address Sanitizer | `arxiv:2506.05022` |


## T12 CWE classification and weakness prediction
弱点类型预测、CWE 映射

### T12-F0 · 主题主干
query：`CWE classification and weakness prediction`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 129 | Evaluation of ChatGPT Model for Vulnerability Detection | `doi:10.48550/arxiv.2304.07232` |
|  | 2 | 2022 | 85 | Attack Dynamics: An Automatic Attack Graph Generation Framework Based on System  | `doi:10.1016/j.cose.2022.102938` |
|  | 3 | 2023 | 77 | Fine-grained Commit-level Vulnerability Type Prediction by CWE Tree Structure | `doi:10.1109/icse48619.2023.00088` |
|  | 4 | 2023 | 54 | VulANalyzeR: Explainable Binary Vulnerability Detection with Multi-task Learning | `doi:10.1145/3585386` |
| ★ | 5 | 2022 | 52 | Don't CWEAT It: Toward CWE Analysis Techniques in Early Stages of Hardware Desig | `doi:10.1145/3508352.3549369` |


## T13 vulnerability reproduction and proof of concept generation
PoC 自动生成、复现

### T13-F0 · 主题主干
query：`vulnerability reproduction and proof of concept generation`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 256 | LLMs in Software Security: A Survey of Vulnerability Detection Techniques and In | `doi:10.1145/3769082` |
| ★ | 2 | 2026 | 252 | vul-rag: Enhancing LLM-based Vulnerability Detection via Knowledge-level RAG | `doi:10.1145/3797277` |
|  | 3 | 2024 | 75 | VulDetectBench: Evaluating the Deep Capability of Vulnerability Detection with L | `doi:10.48550/arxiv.2406.07595` |
|  | 4 | 2021 | 72 | Risk, Vulnerability and Complexity: Transitional Safeguarding as a Reframing of  | `doi:10.1080/09503153.2021.1932787` |
|  | 5 | 2025 | 46 | Agentic Bug Reproduction for Effective Automated Program Repair at Google | `doi:10.48550/arxiv.2502.01821` |

### T13-F4 · agent / 工具调用
query：`vulnerability reproduction and proof of concept generation agent tool use`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 46 | Agentic Bug Reproduction for Effective Automated Program Repair at Google | `doi:10.48550/arxiv.2502.01821` |
| ★ | 2 | 2026 | 4 | Agentic Vulnerability Reasoning on COTS Binaries | `doi:10.48550/arxiv.2605.05000` |
|  | 3 | 2026 | 2 | VulnAgent: A Multi-Agent Agentic System for Automated Vulnerability Detection, C | `doi:10.1109/ibcast71075.2026.11762223` |

### T13-F1 · 检索增强 RAG / 知识注入
query：`vulnerability reproduction and proof of concept generation retrieval augmented generation`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2026 | 252 | vul-rag: Enhancing LLM-based Vulnerability Detection via Knowledge-level RAG | `doi:10.1145/3797277` |
| ★ | 2 | 2026 | 7 | Evaluating Retrieval-Augmented Generation for LLM-Based Vulnerability Detection: | `doi:10.1109/access.2026.3676577` |


## T14 vulnerability localization
函数/行级定位

### T14-F0 · 主题主干
query：`vulnerability localization`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
|  | 1 | 2025 | 555 | Vulnerability Detection with Code Language Models: How Far are We? | `doi:10.1109/icse55347.2025.00038` |
| ★ | 2 | 2021 | 481 | Vulnerability detection with fine-grained interpretations | `doi:10.1145/3468264.3468597` |
|  | 3 | 2023 | 351 | Data Quality for Software Vulnerability Datasets | `doi:10.1109/icse48619.2023.00022` |
|  | 4 | 2024 | 191 | Prompt-Enhanced Software Vulnerability Detection Using ChatGPT | `doi:10.1145/3639478.3643065` |
| ★ | 5 | 2022 | 189 | DEAR: a novel deep learning-based approach for automated program repair | `doi:10.1145/3510003.3510177` |

### T14-F9 · 补丁与修复
query：`vulnerability localization patch program repair`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 189 | DEAR: a novel deep learning-based approach for automated program repair | `doi:10.1145/3510003.3510177` |
| ★ | 2 | 2025 | 101 | Hybrid Automated Program Repair by Combining Large Language Models and Program A | `doi:10.1145/3715004` |

### T14-F2 · 图 / 程序依赖 / 代码表示
query：`vulnerability localization graph code property graph`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2024 | 153 | Dataflow Analysis-Inspired Deep Learning for Efficient Vulnerability Detection | `doi:10.1145/3597503.3623345` |
| ★ | 2 | 2023 | 25 | bjXnet: an improved bug localization model based on code property graph and atte | `doi:10.1007/s10515-023-00379-9` |

### T14-F10 · 定位与切片
query：`vulnerability localization vulnerability localization slicing`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 98 | Reentrancy Vulnerability Detection and Localization: A Deep Learning Based Two-p | `doi:10.1145/3551349.3560428` |
| ★ | 2 | 2025 | 44 | Evaluating Large Language Models for Line-Level Vulnerability Localization | `doi:10.1109/tse.2025.3649250` |


## T15 smart contract vulnerability detection
智能合约侧（可作为跨域对照）

### T15-F0 · 主题主干
query：`smart contract vulnerability detection`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 677 | Examining Zero-Shot Vulnerability Repair with Large Language Models | `doi:10.1109/sp46215.2023.10179324` |
|  | 2 | 2025 | 555 | Vulnerability Detection with Code Language Models: How Far are We? | `doi:10.1109/icse55347.2025.00038` |
| ★ | 3 | 2021 | 470 | Combining Graph Neural Networks with Expert Knowledge for Smart Contract Vulnera | `doi:10.1109/tkde.2021.3095196` |
|  | 4 | 2023 | 204 | Large Language Model-Powered Smart Contract Vulnerability Detection: New Perspec | `doi:10.1109/tps-isa58951.2023.00044` |
|  | 5 | 2024 | 191 | Prompt-Enhanced Software Vulnerability Detection Using ChatGPT | `doi:10.1145/3639478.3643065` |

### T15-F3 · prompt 与微调
query：`smart contract vulnerability detection fine-tuning prompt`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 677 | Examining Zero-Shot Vulnerability Repair with Large Language Models | `doi:10.1109/sp46215.2023.10179324` |
| ★ | 2 | 2024 | 191 | Prompt-Enhanced Software Vulnerability Detection Using ChatGPT | `doi:10.1145/3639478.3643065` |

### T15-F2 · 图 / 程序依赖 / 代码表示
query：`smart contract vulnerability detection graph code property graph`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2021 | 470 | Combining Graph Neural Networks with Expert Knowledge for Smart Contract Vulnera | `doi:10.1109/tkde.2021.3095196` |
| ★ | 2 | 2024 | 153 | Dataflow Analysis-Inspired Deep Learning for Efficient Vulnerability Detection | `doi:10.1145/3597503.3623345` |


## T16 vulnerability datasets and benchmark construction
BigVul/PrimeVul/CVEfixes 类数据集工作

### T16-F0 · 主题主干
query：`vulnerability datasets and benchmark construction`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 899 | LexGLUE: A Benchmark Dataset for Legal Language Understanding in English | `doi:10.18653/v1/2022.acl-long.297` |
|  | 2 | 2025 | 555 | Vulnerability Detection with Code Language Models: How Far are We? | `doi:10.1109/icse55347.2025.00038` |
| ★ | 3 | 2023 | 531 | DiverseVul: A New Vulnerable Source Code Dataset for Deep Learning Based Vulnera | `doi:10.1145/3607199.3607242` |
|  | 4 | 2022 | 352 | VulBERTa: Simplified Source Code Pre-Training for Vulnerability Detection | `doi:10.1109/ijcnn55064.2022.9892280` |
|  | 5 | 2023 | 351 | Data Quality for Software Vulnerability Datasets | `doi:10.1109/icse48619.2023.00022` |

### T16-F5 · 基准与数据集
query：`vulnerability datasets and benchmark construction 基准与数据集`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2022 | 899 | LexGLUE: A Benchmark Dataset for Legal Language Understanding in English | `doi:10.18653/v1/2022.acl-long.297` |
| ★ | 2 | 2023 | 531 | DiverseVul: A New Vulnerable Source Code Dataset for Deep Learning Based Vulnera | `doi:10.1145/3607199.3607242` |
|  | 3 | 2023 | 351 | Data Quality for Software Vulnerability Datasets | `doi:10.1109/icse48619.2023.00022` |
|  | 4 | 2024 | 91 | Bad Design Smells in Benchmark NIDS Datasets | `doi:10.1109/eurosp60621.2024.00042` |
|  | 5 | 2025 | 86 | LessLeak-Bench: A First Investigation of Data Leakage in LLMs Across 83 Software | `doi:10.48550/arxiv.2502.06215` |


## T17 security of LLM code agents
代码 agent 的注入、后门、越权

### T17-F0 · 主题主干
query：`security of LLM code agents`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
|  | 1 | 2025 | 44 | SafeGenBench: A Benchmark Framework for Security Vulnerability Detection in LLM- | `doi:10.48550/arxiv.2506.05692` |
|  | 2 | 2026 | 6 | VulTriage: Triple-Path Context Augmentation for LLM-Based Vulnerability Detectio | `doi:10.48550/arxiv.2605.09461` |
| ★ | 3 | 2026 | 4 | Agentic Vulnerability Reasoning on COTS Binaries | `doi:10.48550/arxiv.2605.05000` |
| ★ | 4 | 2024 | 0 | Watch Out for Your Agents! Investigating Backdoor Threats to LLM-Based Agents | `arxiv:2402.11208` |
|  | 5 | 2026 | 0 | LLM Agents for Bug Localization in Cloud-Native Network Functions via Code Prope | `openalex:W7197134613` |

### T17-F4 · agent / 工具调用
query：`security of LLM code agents agent`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
|  | 1 | 2026 | 4 | Agentic Vulnerability Reasoning on COTS Binaries | `doi:10.48550/arxiv.2605.05000` |
| ★ | 2 | 2024 | 0 | Watch Out for Your Agents! Investigating Backdoor Threats to LLM-Based Agents | `arxiv:2402.11208` |
| ★ | 3 | 2025 | 0 | LLM Agents for Automated Web Vulnerability Reproduction: Are We There Yet? | `arxiv:2510.14700` |
|  | 4 | 2026 | 0 | Unbounded Losses, Unchecked Inputs: Measuring the Safeguards of LLM Options-Trad | `arxiv:2610.24289` |
|  | 5 | 2026 | 0 | AgenticVulHunter: Bringing Local Agentic Vulnerability Hunting to Your Terminal | `arxiv:2610.27383` |

### T17-F3 · prompt 与微调
query：`security of LLM code agents prompt 与微调`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 0 | To Protect the LLM Agent Against the Prompt Injection Attack with Polymorphic Pr | `arxiv:2506.05739` |
| ★ | 2 | 2026 | 0 | Package Hallucination Attacks on Coding Agents through Prompt Injection in Rule  | `arxiv:2610.09264` |


## T18 automated exploit generation
利用自动生成（AEG 系）

### T18-F0 · 主题主干
query：`automated exploit generation`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 203 | Conversational Automated Program Repair | `doi:10.48550/arxiv.2301.13246` |
| ★ | 2 | 2024 | 160 | FuzzLLM: A Novel and Universal Fuzzing Framework for Proactively Discovering Jai | `doi:10.1109/icassp48485.2024.10448041` |
|  | 3 | 2023 | 128 | Gamma: Revisiting Template-Based Automated Program Repair Via Mask Prediction | `doi:10.1109/ase56229.2023.00063` |
|  | 4 | 2023 | 104 | KNOD: Domain Knowledge Distilled Tree Decoder for Automated Program Repair | `doi:10.1109/icse48619.2023.00111` |
|  | 5 | 2023 | 67 | Invalidator: Automated Patch Correctness Assessment via Semantic and Syntactic R | `doi:10.1109/tse.2023.3255177` |

### T18-F9 · 补丁与修复
query：`automated exploit generation 补丁与修复`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 203 | Conversational Automated Program Repair | `doi:10.48550/arxiv.2301.13246` |
| ★ | 2 | 2023 | 128 | Gamma: Revisiting Template-Based Automated Program Repair Via Mask Prediction | `doi:10.1109/ase56229.2023.00063` |
|  | 3 | 2023 | 104 | KNOD: Domain Knowledge Distilled Tree Decoder for Automated Program Repair | `doi:10.1109/icse48619.2023.00111` |
|  | 4 | 2023 | 67 | Invalidator: Automated Patch Correctness Assessment via Semantic and Syntactic R | `doi:10.1109/tse.2023.3255177` |
|  | 5 | 2025 | 27 | VulnRepairEval: An Exploit-Based Evaluation Framework for Assessing Large Langua | `doi:10.48550/arxiv.2509.03331` |


## T19 vulnerability prioritization and risk scoring
CVSS/EPSS/可达性驱动的优先级

### T19-F0 · 主题主干
query：`vulnerability prioritization and risk scoring`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2021 | 470 | Combining Graph Neural Networks with Expert Knowledge for Smart Contract Vulnera | `doi:10.1109/tkde.2021.3095196` |
| ★ | 2 | 2021 | 72 | Risk, Vulnerability and Complexity: Transitional Safeguarding as a Reframing of  | `doi:10.1080/09503153.2021.1932787` |
|  | 3 | 2025 | 9 | Risk In Context: Benchmarking Privacy Leakage of Foundation Models in Synthetic  | `doi:10.48550/arxiv.2507.17066` |
|  | 4 | 2025 | 5 | VulKiller: Java Web Vulnerability Detection with Code Property Graph and Large L | `doi:10.1109/icassp49660.2025.10890652` |
|  | 5 | 2026 | 2 | FixV2W: Correcting Invalid CVE-CWE Mappings with Knowledge Graph Embeddings | `doi:10.48550/arxiv.2604.22176` |

### T19-F12 · 优先级与风险评分
query：`vulnerability prioritization and risk scoring 优先级与风险评分`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2026 | 0 | CAPE - Context-Aware Prioritization Engine for Vulnerability Scoring and Managem | `arxiv:2610.13071` |
| ★ | 2 | 2025 | 0 | Vulnerability Management Chaining: An Integrated Framework for Efficient Cyberse | `arxiv:2506.01220` |
|  | 3 | 2026 | 0 | Bridging the Gap Between Security Metrics and Key Risk Indicators: An Empirical  | `arxiv:2603.12450` |
|  | 4 | 2025 | 0 | Can LLMs Classify CVEs? Investigating LLMs Capabilities in Computing CVSS Vector | `arxiv:2504.10713` |

### T19-F2 · 图 / 程序依赖 / 代码表示
query：`vulnerability prioritization and risk scoring 图`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2021 | 470 | Combining Graph Neural Networks with Expert Knowledge for Smart Contract Vulnera | `doi:10.1109/tkde.2021.3095196` |
| ★ | 2 | 2025 | 5 | VulKiller: Java Web Vulnerability Detection with Code Property Graph and Large L | `doi:10.1109/icassp49660.2025.10890652` |

### T19-F5 · 基准与数据集
query：`vulnerability prioritization and risk scoring 基准与数据集`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2025 | 9 | Risk In Context: Benchmarking Privacy Leakage of Foundation Models in Synthetic  | `doi:10.48550/arxiv.2507.17066` |
| ★ | 2 | 2023 | 0 | Enhancing Vulnerability Prioritization: Data-Driven Exploit Predictions with Com | `arxiv:2302.14172` |


## T20 security patch identification and silent fix detection
静默修复识别、补丁分类

### T20-F0 · 主题主干
query：`security patch identification and silent fix detection`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 921 | Automated Program Repair in the Era of Large Pre-trained Language Models | `doi:10.1109/icse48619.2023.00129` |
| ★ | 2 | 2024 | 594 | Automated Program Repair via Conversation: Fixing 162 out of 337 Bugs for $0.42  | `doi:10.1145/3650212.3680323` |
|  | 3 | 2025 | 256 | LLMs in Software Security: A Survey of Vulnerability Detection Techniques and In | `doi:10.1145/3769082` |
|  | 4 | 2021 | 256 | D2A: A Dataset Built for AI-Based Vulnerability Detection Methods Using Differen | `doi:10.1109/icse-seip52600.2021.00020` |
|  | 5 | 2023 | 128 | Gamma: Revisiting Template-Based Automated Program Repair Via Mask Prediction | `doi:10.1109/ase56229.2023.00063` |

### T20-F9 · 补丁与修复
query：`security patch identification and silent fix detection 补丁与修复`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 921 | Automated Program Repair in the Era of Large Pre-trained Language Models | `doi:10.1109/icse48619.2023.00129` |
| ★ | 2 | 2024 | 594 | Automated Program Repair via Conversation: Fixing 162 out of 337 Bugs for $0.42  | `doi:10.1145/3650212.3680323` |
|  | 3 | 2023 | 128 | Gamma: Revisiting Template-Based Automated Program Repair Via Mask Prediction | `doi:10.1109/ase56229.2023.00063` |
|  | 4 | 2023 | 104 | KNOD: Domain Knowledge Distilled Tree Decoder for Automated Program Repair | `doi:10.1109/icse48619.2023.00111` |
|  | 5 | 2021 | 11 | High-Quality Automated Program Repair | `doi:10.1109/icse-companion52605.2021.00134` |

### T20-F6 · 二进制与跨架构
query：`security patch identification and silent fix detection 二进制与跨架构`

| 建议 | # | 年份 | 被引 | 标题 | paper_id |
|---|---|---|---|---|---|
| ★ | 1 | 2023 | 26 | Deep-Learning-Based Vulnerability Detection in Binary Executables | `doi:10.1007/978-3-031-30122-3_28` |
| ★ | 2 | 2023 | 17 | PatchDiscovery: Patch Presence Test for Identifying Binary Vulnerabilities Based | `doi:10.1109/tse.2023.3332732` |

