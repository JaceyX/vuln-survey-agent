# 论文挑选打分报告

语料 1117 篇（有全文 711 篇），goldenset must 去重 84 篇，其中落在语料内 84 篇。

**口径**：`auto_score_7` 是 7 项可自动判 QA 的 −7~+7 分，只用于排序与预筛；终判要加 QA2/QA7/QA9 三项人工分，阈值仍是 8/10。分低不等于该删。

## 一、代表性代理量：语料内被引入度

| 组 | 篇数 | 平均被引入度 | >0 占比 |
|---|---|---|---|
| must | 84 | 0.80 | 0.38 |
| 非 must | 1033 | 0.20 | 0.13 |

AUC（must vs 非 must，按被引入度排序）= **0.631**

## 二、auto_score_7 的区分度

must 均值 3.33 / 非 must 均值 2.16，AUC = **0.654**。

## 三、边界集（建议双人复核，算 kappa 只算这批）

以 must 的 auto 分中位数 3 为界，±1 分内共 47 篇：

- `doi:10.1109/icse55347.2025.00038`（auto 3，被引 12）Vulnerability Detection with Code Language Models: How Far are We?
- `doi:10.1145/3468264.3468597`（auto 2，被引 4）Vulnerability detection with fine-grained interpretations
- `doi:10.1145/3540250.3549101`（auto 4，被引 2）Less training, more repairing please: revisiting automated program repair via zero-shot le
- `doi:10.1145/3508352.3549369`（auto 4，被引 2）Don't CWEAT It: Toward CWE Analysis Techniques in Early Stages of Hardware Design
- `doi:10.1109/icse48619.2023.00088`（auto 2，被引 2）Fine-grained Commit-level Vulnerability Type Prediction by CWE Tree Structure
- `arxiv:2302.14172`（auto 2，被引 2）Enhancing Vulnerability Prioritization: Data-Driven Exploit Predictions with Community-Dri
- `doi:10.1145/3797277`（auto 3，被引 1）vul-rag: Enhancing LLM-based Vulnerability Detection via Knowledge-level RAG
- `doi:10.1109/icse48619.2023.00129`（auto 3，被引 1）Automated Program Repair in the Era of Large Pre-trained Language Models
- `arxiv:2504.10713`（auto 3，被引 1）Can LLMs Classify CVEs? Investigating LLMs Capabilities in Computing CVSS Vectors
- `doi:10.1109/tps-isa58951.2023.00044`（auto 2，被引 1）Large Language Model-Powered Smart Contract Vulnerability Detection: New Perspectives
- `doi:10.1109/icse-seip52600.2021.00020`（auto 2，被引 1）D2A: A Dataset Built for AI-Based Vulnerability Detection Methods Using Differential Analy
- `arxiv:2402.11208`（auto 2，被引 1）Watch Out for Your Agents! Investigating Backdoor Threats to LLM-Based Agents
- `doi:10.1145/3510454.3516865`（auto 4，被引 0）ReGVD: Revisiting Graph Neural Networks for Vulnerability Detection
- `arxiv:2612.04546`（auto 4，被引 0）Hyenas: Scalable Repository-Wide Vulnerability Discovery with Coordinated Agents
- `doi:10.1145/3510003.3510177`（auto 4，被引 0）DEAR: a novel deep learning-based approach for automated program repair
- `doi:10.48550/arxiv.2502.01821`（auto 4，被引 0）Agentic Bug Reproduction for Effective Automated Program Repair at Google
- `doi:10.1145/3511096`（auto 4，被引 0）Predicting Patch Correctness Based on the Similarity of Failing Test Cases
- `doi:10.1145/3551349.3556914`（auto 4，被引 0）Is this Change the Answer to that Problem? Correlating Descriptions of Bug and Code Change
- `doi:10.1109/icst69053.2026.00041`（auto 4，被引 0）Improving Automated Patch Correctness Assessment by Designing LLM-Based Oracles
- `doi:10.48550/arxiv.2605.04000`（auto 4，被引 0）Mitigating False Positives in Static Memory Safety Analysis of Rust Programs via Reinforce
- `doi:10.1109/access.2026.3676577`（auto 4，被引 0）Evaluating Retrieval-Augmented Generation for LLM-Based Vulnerability Detection: An Empiri
- `arxiv:2601.22772`（auto 4，被引 0）Rust and Go directed fuzzing with LibAFL-DiFuzz
- `arxiv:2506.05022`（auto 4，被引 0）Tech-ASan: Two-stage check for Address Sanitizer
- `arxiv:2506.05739`（auto 4，被引 0）To Protect the LLM Agent Against the Prompt Injection Attack with Polymorphic Prompt
- `arxiv:2508.01371`（auto 4，被引 0）Prompt to Pwn: Automated Exploit Generation for Smart Contracts

## 四、局限

- 406 篇没有全文，只能被别人引、不能贡献引用计数，所以被引入度是**下限**；分年看也一样，2026 年的论文天然吃亏。
- QA 自动项是词面启发式，中文/非常规写法会漏判，所以只排序不裁决。
- `is_must` 是本项目单人标注的结果，用它来验证被引入度有循环论证成分：这里只主张「选中的论文显著更常被引」，不主张「被引多就该选」。
