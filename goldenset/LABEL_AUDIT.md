# 标注清洗清单（silver 集，人工确认用）

生成日期：2026-12-08　对象：`goldenset_silver/`（机器预填的 must_cite）

## 判定依据

`scripts/prefill_must.py` 的分数是 `sqrt(被引数) + 有全文 6 + 标题命中路线 4`，**被引数直接决定排序**。
结果是把"高被引但跑题"的论文塞进了 must：LexGLUE（法律语言理解基准，899 引）出现在 4 个
"漏洞数据集 / 基准"facet 里，只因为标题含 "Benchmark Dataset"。

反向验证：同一批 query 下，语料里真正对题的经典论文排得很前（hybrid，chunk_pool 20000）：

| query | 对题论文 | 名次 |
|---|---|---|
| security patch identification and silent fix detection | Just-in-Time Detection of Silent Security Patches | 3 |
| 同上 | PatchDiscovery（二进制补丁存在性） | 10 |
| 同上 | BinGo（二进制安全补丁识别） | 11 |
| dataset leakage and benchmark validity in vulnerability detection | LessLeak-Bench（LLM 数据泄漏） | 14 |
| 同上 | Data Quality for Software Vulnerability Datasets | 28 |
| memory safety sanitizer and detection | Tech-ASan | 3 |
| 同上 | PTSan（C/C++ 内存安全 sanitizer） | 4 |
| 同上 | UBfuzz（sanitizer 实现自身的 bug） | 20 |
| directed fuzzing and distance guided fuzzing | MC²（定向灰盒模糊测试） | 8 |
| 同上 | Directed Greybox Fuzzing with Stepwise Constraint Focusing | 14 |
| automated exploit generation | Prompt to Pwn（智能合约 AEG） | 4 |
| 同上 | Evaluating LLMs for Automated Exploit Generation | 1 |

**所以 0.29 这个数字不是检索能力的天花板，是答案本身写错了。** 这也解释了为什么换 embedder、
加精排、拆多查询、加深召回池全都没用——评测在拿错答案对卷子。

## 需要换掉的 10 处（每处换 1 篇）

### 1–2. T02-F0 / T02-F5（dataset leakage and benchmark validity）

- ⚠ 现 must：`doi:10.18653/v1/2022.acl-long.297` LexGLUE（法律基准，899 引）
- ⚠ 现 must：`doi:10.1145/3607199.3607242` DiverseVul（这条其实对题，可留）
- ✅ 建议替换为：`doi:10.48550/arxiv.2502.06215` LessLeak-Bench（名次 14）
  或 `doi:10.1109/icse48619.2023.00022` Data Quality for Software Vulnerability Datasets（名次 28，超 @20）

### 3–4. T16-F0 / T16-F5（vulnerability datasets and benchmark construction）

- ⚠ 现 must：LexGLUE（同上）
- ✅ 建议替换为：`doi:10.1109/icse48619.2023.00022` Data Quality for Software Vulnerability Datasets
  （名次 28，@20 外，但它是这个 facet 最该引的一篇；也可选 `doi:10.48550/arxiv.2502.06215`）

### 5. T10-F0（directed fuzzing and distance guided fuzzing）

- ⚠ 现 must：`doi:10.1145/3650212.3680359` ThinkRepair（自动程序修复，205 引）
- ✅ 建议替换为：`arxiv:2208.14530` MC²: Rigorous and Efficient Directed Greybox Fuzzing（名次 8）
  或 `arxiv:2303.14895` Directed Greybox Fuzzing with Stepwise Constraint Focusing（名次 14）

### 6. T11-F0（memory safety sanitizer and detection）

- ⚠ 现 must：`doi:10.1109/access.2026.3704541` AgentLeak（多智能体隐私泄漏基准，121 引）
- ✅ 建议替换为：`arxiv:2607.19246` PTSan（名次 4）或 `arxiv:2506.05022` Tech-ASan（名次 3）

### 7. T18-F9（automated exploit generation，路线写的是"补丁与修复"）

- ⚠ 现 must：`doi:10.48550/arxiv.2301.13246` Conversational Automated Program Repair（203 引）
- ⚠ 现 must：`doi:10.1109/ase56229.2023.00063` Gamma（模板式 APR）
- ✅ 建议替换为：`arxiv:2508.01371` Prompt to Pwn（名次 4）、`arxiv:2505.01065` Evaluating LLMs for AEG（名次 1）
- 附注：这个 facet 的 query 是 "automated exploit generation"，路线后缀却是"补丁与修复"，
  两篇 must 全是 APR，**路线和 query 本身就矛盾**，请顺手定一个。

### 8–10. T20-F0 / T20-F9（security patch identification and silent fix detection）

- ⚠ 现 must：`doi:10.1109/icse48619.2023.00129`（921 引 APR 综述）、`doi:10.1145/3650212.3680323`（594 引 APR 对话式修复）
- ✅ 建议替换为：`arxiv:2312.01241` Just-in-Time Detection of Silent Security Patches（名次 3）、
  `doi:10.1109/tse.2023.3332732` PatchDiscovery（名次 10）或 `arxiv:2312.07921` BinGo（名次 11）

## 我不替你定的部分

- **T08-F2**（LLM agent repository level issue resolution）：现 must 的 SpecDetect4ML 是"ML 代码坏味检测"，
  我判断跑题但不确定该换哪篇——语料里有 `arxiv:2612.04546 Hyenas`、`arxiv:2612.11350 SWE-Fuzz`，
  但仓级 issue resolution 的经典款（SWE-bench / SWE-agent）在本语料里不一定有全文，需要你看一眼。
- `arxiv:2312.01241`、`arxiv:2607.19246`、`arxiv:2508.01371` 这几篇是摘要级（无全文），
  引到句级证据会弱一些；如果要求"必须有全文"，就在同 facet 里挑第二顺位。

## 为什么自动清洗不可靠（三次尝试都失败）

| 规则 | 结果 | 问题 |
|---|---|---|
| v1：facet query 具体词零重叠 | 命中 18/110 | 把 DiverseVul、LineVD 这类明显对题的也标了，因为 facet query 本身全是泛词 |
| v2：主题级词表零重叠 | 命中 2/110 | 太松，LexGLUE 因为摘要里出现 "benchmark/validity" 混过去了 |
| v3：prefill 加主题门禁（已进代码） | 18/18 可疑项原样保留 | 摘要里出现一个主题词就放行，挡不住"高被引蹭词" |

结论：**这类判断只能人做**，所以这份清单是给人看的，不是给脚本看的。

## 待议队列（2026-12-14，模型复核提出，未改动冻结集）

来源：`data/outputs/llm_ias.md`。把 47 条边界样本（110 条里"语料内被引入度"最低的一批）
交给 DeepSeek 独立盲评，结果 31 留 / 4 删 / 12 不确定，原始一致率 0.660。判删的 4 条里
3 条经查证成立，1 条是表格归属错误。**都没动冻结集**——一改就要重跑 55 个 facet 的全部指标，
而 2–3 条的变动会落在单 facet 抖动（≈0.05）之内，解释不了。

| # | 论文 | 所在 facet | 问题 | 建议 |
|---|---|---|---|---|
| 42 | VulKiller: Java Web Vulnerability Detection with Code Property Graph | T19-F2（优先级排序与风险评分） | 子问题错配：被 query 里的"图"拉进来，头词是检测不是排序 | 换成本主题里讲优先级/评分的那篇，或把该条降为 evidence |
| 47 | RAG for LLM-based Vulnerability Detection | T13-F1（复现 / PoC 生成） | 子问题错配：被 "retrieval augmented generation" 拉进来，问的是检测不是复现 | 同上 |
| 33 | LLM-Powered Smart Contract Vulnerability Detection: New Perspectives | T15-F0 | 违反自定判据 ③：属观点/展望类，而规则写明"纯 survey、纯观点文不算" | 删，或改判据并在 `_SELECTION.md` 写明例外 |
| 4 | SWE-Fuzz: Coding Agents Are Autonomous Software Fuzzers | 标 T08-F0 | 表格归属错误：该 facet 的 must 里没有它，边界集 `facet` 列只记了主题首个子问题 | 不是标注分歧，修表格即可 |

三条经查证成立的问题都指向同一件事：**争议集中在"子问题边界"，不在"论文质量"**。
这也解释了为什么模型判据在这一环最弱——它只看得到 facet 名，看不到该 facet 在综述里承担什么。

处理时机：与 `goldenset_v2` 的 must 适配核对一起做，一次改完只重跑一遍指标。

