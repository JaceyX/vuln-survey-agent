# 边界集 47 篇 · 模型复核

模型：`deepseek-chat`，temperature 0，两次调用间隔 0.3s，共 47 条、约 23816 token。
判据与人工那页「填写说明」逐字相同；不给第一标注员结论、不给自动分、不给检索名次。

## 结果

| 判断 | 条数 | 占比 |
|---|---|---|
| 留 | 31 | 66.0% |
| 删 | 4 | 8.5% |
| 不确定 | 12 | 25.5% |

与第一标注员（47 条全标「留」）的**原始一致率 po = 0.660**，分歧 16 条。

Cohen's κ = **0.000，但不可解释**：第一标注员 47 条全标「留」，一方恒定时 pe 恰好等于另一方标「留」的比例、po 也等于它，κ 恒为 0；数学上此时 κ 的上界就是 0，永远给不出正值。所以这个 0 不表示「一致性差」，而是表示「κ 在这张表上没有识别力」。要让它有意义，第一标注员得用三值口径重判一遍。

## 这条结论能用到什么程度

- **能说**：换一个只读标题+摘要、拿到同一份判据的独立评审（这里是模型），有 16 / 47 条给出保留以外的判断，说明这批被选入 must 的边界样本里，有相当一部分依据摘要就站不住，需要用全文或更强的判据复核。
- **不能说**：这是 IAA。第二标注员是模型，与第一标注员的判断相关性偏高，κ（若能算）会系统性虚高；报告里写「模型复核」，不写「双人标注」。
- **不能反推**：模型判「删」不等于该删——它只看到 500 字摘要，③④ 两条（新方法 / 量化评估）在摘要里常常看不全，判「删」更可能是缺信息而非论文不合格。这也正是人工复核仍需保留的原因。

## 逐条

| # | 判断 | 依据 | 理由 | 标题 |
|---|---|---|---|---|
| 1 | 留 | ③ | 提出细粒度CWE类型预测新方法，属漏洞分类主题 | Fine-grained Commit-level Vulnerability Type Predict |
| 2 | 留 | ③ | 提出Verilog安全扫描器新方法，属漏洞检测 | Don't CWEAT It: Toward CWE Analysis Techniques in Ea |
| 3 | 不确定 | ④ | 摘要未给出公开数据集上的可比数值，量化评估不明 | Hyenas: Scalable Repository-Wide Vulnerability Disco |
| 4 | 删 | 排除 | 主题为fuzzing漏洞检测，与仓库级issue解决子问题跑题 | SWE-Fuzz: Coding Agents Are Autonomous Software Fuzz |
| 5 | 留 | ③ | 提出基于LLM的补丁正确性评估新方法，属漏洞修复主题且有量化评估 | Improving Automated Patch Correctness Assessment by  |
| 6 | 留 | ③ | 提出知识级RAG新方法，摘要含准确率量化评估 | vul-rag: Enhancing LLM-based Vulnerability Detection |
| 7 | 留 | ③ | 提出基准与LLM攻击者方法，属新方法与基准构建 | Good News for Script Kiddies? Evaluating Large Langu |
| 8 | 留 | ③ | 提出ReX新框架并做多模型量化评估，符合新方法与实证要求 | Prompt to Pwn: Automated Exploit Generation for Smar |
| 9 | 留 | ③ | 提出基于大预训练语言模型的APR新方法，主题聚焦且英文写作 | Automated Program Repair in the Era of Large Pre-tra |
| 10 | 留 | ③ | 提出微调LLMC修复方法，含实证评估，符合新方法与量化要求 | An Empirical Study on Fine-Tuning Large Language Mod |
| 11 | 留 | ③ | 提出零样本学习修复新方法，属新方法且主题聚焦漏洞修复 | Less training, more repairing please: revisiting aut |
| 12 | 留 | ③ | 提出LLM与补全引擎融合的新APR方法，属新方法 | Copiloting the Copilots: Fusing Large Language Model |
| 13 | 留 | ③ | 提出FOX新调度变异方法，属覆盖引导模糊测试新方法 | FOX: Coverage-guided Fuzzing as Online Stochastic Co |
| 14 | 留 | ③ | 提出CovRL新方法，结合覆盖率引导强化学习做模糊测试变异 | CovRL: Fuzzing JavaScript Engines with Coverage-Guid |
| 15 | 留 | ③ | 构建83个基准的泄漏检测新方法，属基准构建实证 | LessLeak-Bench: A First Investigation of Data Leakag |
| 16 | 留 | ③ | 提出CONFF定向模糊测试新方法，属漏洞检测方法贡献 | Directed Greybox Fuzzing with Stepwise Constraint Fo |
| 17 | 留 | ③ | 提出LLM预测调用栈的新DGF方法，属新方法且主题聚焦 | Beyond Imprecise Distance Metrics: Trace-Guided Dire |
| 18 | 不确定 | ④ | 摘要节选未给出任何数据集上的量化评估数值 | Rust and Go directed fuzzing with LibAFL-DiFuzz |
| 19 | 留 | ③ | 提出ReGVD新方法，摘要称在数据集上评估，符合新方法与量化评估 | ReGVD: Revisiting Graph Neural Networks for Vulnerab |
| 20 | 留 | ③ | 提出两阶段检查新方法优化ASan，属漏洞检测新方法 | Tech-ASan: Two-stage check for Address Sanitizer |
| 21 | 不确定 | ④ | 摘要未给出公开数据集上的可比数值，量化评估不明 | Agentic Vulnerability Reasoning on COTS Binaries |
| 22 | 不确定 | ④ | 摘要未给出公开数据集上的可比数值，量化评估不明 | Mitigating False Positives in Static Memory Safety A |
| 23 | 留 | ③ | 提出Invalidator新方法，语义语法推理评估补丁正确性，属新方法 | Invalidator: Automated Patch Correctness Assessment  |
| 24 | 留 | ③ | 提出零样本补丁正确性评估新方法，属漏洞修复实证 | PatchZero: Zero-Shot Automatic Patch Correctness Ass |
| 25 | 留 | ③ | 提出基于失败测试用例相似性的补丁正确性预测新方法，属漏洞修复主题 | Predicting Patch Correctness Based on the Similarity |
| 26 | 留 | ③ | 提出基于缺陷与代码变更描述关联评估补丁正确性的新方法，属漏洞修复主题 | Is this Change the Answer to that Problem? Correlati |
| 27 | 不确定 | ④ | 摘要未明确给出公开数据集上的可比数值 | Watch Out for Your Agents! Investigating Backdoor Th |
| 28 | 留 | ③ | 提出SafeGenBench基准并做量化评估，满足新基准与实证要求 | SafeGenBench: A Benchmark Framework for Security Vul |
| 29 | 留 | ③ | 提出PPA新防御方法，主题聚焦提示注入，英文写作，摘要未明确量化评估 | To Protect the LLM Agent Against the Prompt Injectio |
| 30 | 不确定 | ④ | 摘要未明确给出公开数据集上的可比量化数值 | Package Hallucination Attacks on Coding Agents throu |
| 31 | 不确定 | ④ | 摘要节选未给出公开数据集上的可比数值，量化评估不明 | AgenticVulHunter: Bringing Local Agentic Vulnerabili |
| 32 | 留 | ③ | 提出PatchDiscovery新方法，解决二进制补丁存在性检测，含量化评估 | PatchDiscovery: Patch Presence Test for Identifying  |
| 33 | 删 | ③ | 摘要为系统性分析与展望，未提出新方法或基准 | Large Language Model-Powered Smart Contract Vulnerab |
| 34 | 留 | ③ | 提出用LLM辅助静态分析抑制误报的新方法，有评估 | Assisting Static Analysis with Large Language Models |
| 35 | 留 | ③ | 构建D2A数据集，属基准构建且有量化评估 | D2A: A Dataset Built for AI-Based Vulnerability Dete |
| 36 | 留 | ③ | 提出Transformer新方法减少静态分析误报，属漏洞检测主题 | Learning to reduce false positives in analytic bug d |
| 37 | 留 | ③ | 构建新基准并量化评估，聚焦漏洞检测 | Vulnerability Detection with Code Language Models: H |
| 38 | 留 | ③ | 提出可解释漏洞检测新方法IVDetect，含量化评估 | Vulnerability detection with fine-grained interpreta |
| 39 | 留 | ③ | 提出深度学习两阶段新方法，含检测与定位，摘要未显量化数值 | Reentrancy Vulnerability Detection and Localization: |
| 40 | 留 | ③ | 提出新深度学习方法并含故障定位与量化评估，符合新方法与实证要求 | DEAR: a novel deep learning-based approach for autom |
| 41 | 不确定 | ④ | 摘要节选未给出数据集与可比数值，无法确认量化评估 | CAPE - Context-Aware Prioritization Engine for Vulne |
| 42 | 删 | 排除 | 主题为漏洞检测，与优先级排序子问题跑题 | VulKiller: Java Web Vulnerability Detection with Cod |
| 43 | 不确定 | ④ | 摘要未明确给出公开数据集上的可比数值，量化评估存疑 | Enhancing Vulnerability Prioritization: Data-Driven  |
| 44 | 不确定 | ④ | 摘要未明确给出公开数据集上的可比量化数值 | Can LLMs Classify CVEs? Investigating LLMs Capabilit |
| 45 | 不确定 | ④ | 摘要节选未给出公开数据集上的可比数值，量化评估无法确认 | PoCEvolve: Generating Proof-of-Concept Exploits from |
| 46 | 不确定 | ① | 摘要聚焦缺陷复现测试生成，非漏洞复现，主题是否契合存疑 | Agentic Bug Reproduction for Effective Automated Pro |
| 47 | 删 | 排除 | 主题为漏洞检测，与复现及PoC生成子问题跑题 | Evaluating Retrieval-Augmented Generation for LLM-Ba |

## 16 条分歧的性质（逐条看过）

分歧不能笼统算成“模型不同意我”，要按原因拆开：

| 原因 | 条数 | 说明 |
|---|---|---|
| ④ 量化评估看不到 | 12 | 全部判「不确定」，理由都是“摘要节选未给出数据集或可比数值”。这是 500 字截断的产物，不是真分歧——摘要里本来就不一定写数字 |
| 确认子问题错配 | 2 | #42 VulKiller（Java Web 漏洞检测 + CPG）确在 T19-F2 的 must 里，而该 facet 问的是优先级排序与风险评分；#47 RAG for LLM-based **detection** 确在 T13-F1 的 must 里，该 facet 问的是**复现 / PoC 生成**。两条都是被查询里的修饰语（“图”“retrieval augmented generation”）拉进来的，头词不对 |
| 违反自定 rubric | 1 | #33《LLM-Powered Smart Contract Vulnerability Detection: New Perspectives》确在 T15-F0 的 must 里，但属观点/展望类，而判据 ③ 明写“纯 survey、纯观点文不算” |
| 待核 | 1 | #4 SWE-Fuzz 标的是 T08-F0，但该 facet 的两条 must 里没有它——说明边界集这张表的 `facet` 列对个别行只记了主题的首个子问题。论文归属查证不了，这条不算分歧 |

顺带暴露一个表本身的缺陷：`facet` 列是生成时按主题首个子问题填的，不是真实归属，用它做统计会错。要修就在生成脚本里改成按 must 反查 facet。

**这批要动吗？现在不动。** 冻结集一改，55 个 facet 的 must 计数、`0.591` 与全部消融都得重跑，而且改 2–4 条会让指标变动落在单 facet 抖动（≈0.05）之内、解释不了。正确做法是记进 `goldenset/LABEL_AUDIT.md` 的待议队列，等第二版查询规格一起冻结。这条本身也是结论：**边界样本的争议集中在“子问题边界”而不是“论文质量”**，而子问题边界恰恰是模型判据最弱的一环（它只看得到 facet 名）。
