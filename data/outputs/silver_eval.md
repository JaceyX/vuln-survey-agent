# silver 评测（机器预填标注，不可对外）

日期：2026-12-08　语料 1117 篇 / 43887 片段　索引 `bge_small`（bge-small-en-v1.5 int8，384 维）

> **这不是可用于对外报告的 Recall。** `must_cite` 来自 `scripts/prefill_must.py` 的启发式推荐
> （被引开方 + 有全文 + 标题命中路线），55 个 facet 每个 2 篇，未经人工确认。
> 它的唯一用途是回答"现在这套系统大概什么水位、该往哪补"。正式指标要等人工冻结 `goldenset/`。

## 一、四配置横评（55 个 facet）

| 配置 | Recall@10 | Recall@20 | MRR |
|---|---|---|---|
| sparse（BM25F + 标题整串加成） | 0.182 | 0.236 | 0.109 |
| dense（bge-small int8） | 0.164 | 0.236 | 0.121 |
| hybrid（RRF，候选池修复后） | **0.191** | **0.291** | **0.145** |
| hybrid + cross-encoder 精排(40)（旧口径，见 §2 末） | 0.200 | 0.291 | 0.148 |

读法：

- **Recall@20 上 hybrid 明显优于单路**（0.291 vs 0.236），这是 RRF 第一次在这套数据上拿到正收益。
  主题级评测里 hybrid 与单路持平，因为那时每个主题 5 篇高度同质的 must，融合没空间；
  拆到 facet（每个子问题 2 篇）后融合的优势才显出来。
- **Recall@10 上 sparse 曾经最高（0.182）**，修掉候选池 bug 后 hybrid 追到 0.191 并反超，
  说明之前"向量召回把噪声带进前十"的判断，有一半是被截断的候选池造成的假象。
- 精排那一行的 0.200/0.291/0.148 是**候选池被截断在 50 片段**时跑出来的，池子修好后没复测：
  本机 int8 cross-encoder 实测 **4.5 秒/对**，单 facet 40 对 181 秒、55 facet 约 2.7 小时。
  这个速度下它没资格进常规评测回路，所以只作参考，不进结论。

## 二、加深候选池：先修了一个真 bug，然后确认 @20 饱和

第一次跑 `chunk_pool=6000`，四个指标和 `2000` **一模一样**（0.1545 / 0.2909 / 0.1414）。
四个数字完全相同不可能是巧合。追下去发现 `Retriever.hybrid()` 里：

```python
pool = pool or config.RERANK_TOP_N      # 50
ranked = sorted(fused.items(), key=...)[:pool]
```

`search_papers` 传进来的是 `k=6000`，但 `hybrid` 把融合结果截在 `RERANK_TOP_N=50` 个片段——
**从 W1 到现在，"加深候选池"这件事一直是空转**，真正参与论文级聚合的永远只有 50 个片段（约 30 篇论文）。
修复：`pool = pool or max(config.RERANK_TOP_N, k)`。

| 配置 | Recall@10 | Recall@20 | MRR |
|---|---|---|---|
| hybrid，chunk_pool=2000（修复前，实际只用 50 片段） | 0.155 | 0.291 | 0.141 |
| hybrid，chunk_pool=2000（修复后） | **0.191** | 0.291 | 0.145 |
| hybrid，chunk_pool=6000（修复后） | 0.191 | 0.291 | 0.145 |

两件事同时被证实：

1. **修复本身值 0.036 的 Recall@10**：池子从 50 片段放到 2000 后，前十的命中明显变好。
2. **2000 和 6000 完全一样，说明 @20 已饱和**：论文级聚合取"每篇论文的最高分片段"，
   再往下挖只拿到分更低的片段，挤不掉头部 20 篇。要继续涨只能改头部排序或改分母。

## 三、0.291 卡在哪：110 篇 must 的真实名次

把 hybrid 放开到前 300 篇（chunk_pool 4000），逐条查 55×2 = 110 篇 must 的排名：

| 名次区间 | 篇数 | 占比 | 含义 |
|---|---|---|---|
| 1–10 | 21 | 19.1% | 稳进 |
| 11–20 | 12 | 10.9% | 进 top20，没进 top10 |
| 21–50 | 18 | 16.4% | 差一点，头部重排能救的那一档 |
| 51–200 | 37 | 33.6% | 语义上确实不是"最像" |
| >200 | 6 | 5.5% | 基本无望 |
| 前 300 名内找不到 | 16 | 14.5% | 池子覆盖不到，属截断 |

**@20 = 0.291 = 19.1% + 10.9%**。剩下 70% 的缺口里，只有 16.4% 属于排序问题。

## 四、那 14.5% 呢：不是语料缺口，是标注污染

把那 16 篇"前 300 名找不到"的补查到全库（chunk_pool 20000，k=1117），结果很不客气：

- **16/16 都在语料里**，不是漏采；
- 只有 2 篇有全文，其余 14 篇是摘要级；
- 全库名次 301–963，有 1 篇（bjXnet）在 1117 篇里根本没进榜。

更要紧的是它们"为什么被选成 must"。逐条看标题就露馅了：

| facet | facet 查询 | 被选为 must 的论文 |
|---|---|---|
| T02-F0 / T16-F0 | dataset leakage and benchmark validity / vulnerability datasets and benchmark construction | **LexGLUE: A Benchmark Dataset for Legal Language Understanding** |
| T10-F0 | directed fuzzing and distance guided fuzzing | ThinkRepair: Self-Directed Automated Program Repair |
| T11-F0 | memory safety sanitizer and detection | AgentLeak: Benchmark for Privacy Leakage in Multi-Agent |
| T20-F0 | security patch identification and silent fix detection | Automated Program Repair via Conversation |

LexGLUE 是**法律**语言理解基准，跟"漏洞数据集基准"没有关系——它被选进来只是因为标题里有
"Benchmark Dataset"。prefill 的启发式把"词面像"当成了"主题对"，同一篇 LexGLUE 被塞进 4 个 facet。

**量化**：按"扣掉泛词（dataset/benchmark/detection/vulnerability/…）后，query 与论文标题+摘要零重叠"扫一遍，
110 篇 must 里有 **18 篇可疑（16.4%）**，涉及 12 个 facet；43 个 facet 的 must 全部通过。

两种口径对照（同一套检索、同一批 facet）：

| 口径 | facet | Recall@10 | Recall@20 |
|---|---|---|---|
| A 原样（含 18 篇可疑 must） | 55 | 0.191 | 0.291 |
| B 把可疑 must 从分母剔除（上界） | 49 | 0.225 | 0.337 |
| C 只用 must 全干净的 facet | 43 | 0.233 | 0.337 |

**B、C 都在 0.33 一线，比 A 高 0.045。**

## 五、决定性证据：对题的论文其实排第 1–28

B/C 那 0.045 是不是"标注的锅"，最直接的办法是拿**明显对题**的经典论文去问同一个 query：

| query | 对题论文 | hybrid 名次 |
|---|---|---|
| security patch identification and silent fix detection | Just-in-Time Detection of Silent Security Patches | **3** |
| 同上 | PatchDiscovery / BinGo | 10 / 11 |
| dataset leakage and benchmark validity | LessLeak-Bench | 14 |
| 同上 | Data Quality for Software Vulnerability Datasets | 28 |
| memory safety sanitizer and detection | Tech-ASan / PTSan / UBfuzz | 3 / 4 / 20 |
| directed fuzzing and distance guided fuzzing | MC² / Stepwise Constraint Focusing | 8 / 14 |
| automated exploit generation | Evaluating LLMs for AEG / Prompt to Pwn | 1 / 4 |

**检索层能把对题的论文排到前 30，而 must 却写着 LexGLUE（法律基准）和 APR 论文。**
所以 0.291 测的不是"能不能找到对题论文"，是"能不能找到被引数最高的那几篇"。
这也一次性解释了：为什么换 embedder、加精排、拆多查询、加深召回池全都不动——评测在拿错答案对卷子。

三次自动清洗尝试（都失败，`goldenset/LABEL_AUDIT.md` 有记录）：

| 规则 | 命中 | 问题 |
|---|---|---|
| v1：facet query 具体词零重叠 | 18/110 | 误伤 DiverseVul、LineVD（query 本身全是泛词） |
| v2：主题级词表零重叠 | 2/110 | 太松，LexGLUE 因摘要含 "benchmark/validity" 混过 |
| v3：prefill 加主题门禁（已进代码） | 18/18 可疑项原样保留 | 摘要里有一个主题词就放行 |

加了门禁后重生成的 silver 重测（hybrid 0.200 / 0.300 / 0.147），比原来只高 0.01——
**说明问题不在"选谁"，在候选池本身就缺对题论文**（T20 的 suggested 列表里根本没有补丁识别类论文）。
这条路已经到极限，剩下的只能人工换。

## 六、试过但无效：多片段加权（agg=top3）

把论文分数从"最高分片段"改成"前 3 个片段加权（1 / 0.5 / 0.25）"，想让多处命中的论文浮上来：

| 配置 | Recall@10 | Recall@20 | MRR |
|---|---|---|---|
| hybrid + max（基准） | **0.191** | **0.291** | **0.145** |
| hybrid + top3 | 0.182 | 0.264 | 0.123 |
| sparse + max | 0.182 | 0.236 | 0.109 |
| sparse + top3 | 0.173 | 0.236 | 0.080 |

全线下滑。原因：长论文片段多，加权后"篇幅"变成了分数，实际奖励的是"这篇论文很长"而不是"这篇论文对题"。
开关留在代码里（`search_papers(agg="top3")`），默认关。

## 七、和公开基准的相对位置（别误读）

- BEIR 上 bge-small 的 nDCG@10 大致 0.4–0.5，但那是**人工标注的 query-doc 对**；
  我们这里 query 是类目名，天生比 BEIR 的 question 泛，0.2–0.3 属正常区间，不是模型坏了。
- 0.29（或清洗后的 0.34）的 Recall@20 意味着"每个子问题 2 篇必引，平均召回 0.6–0.7 篇"。
  对综述场景（要覆盖而不是 Top1 命中）还不够，但足以支撑"多轮检索 + 审稿回炉"的流程跑通。

## 八、这轮暴露的五件事

1. **评测粒度决定数字**：同一套系统，主题级 must 算出 0.17，facet 级 must 算出 0.29。
   差的那 0.12 不是能力差异，是分母差异。
2. **语料扩容不是免费午餐**：1001 → 1117 篇后 sparse 0.140→0.120、dense 0.170→0.150、hybrid 持平。
   新论文压在经典论文前面，而 must 集没变。
3. **"加深候选池"曾经是空转**：`pool or RERANK_TOP_N` 让 k 被静默截到 50，
   四个指标在 2000 和 6000 下完全相同才暴露。**指标一模一样本身就是一个可查的 bug 信号。**
4. **最大的误差源是标注，不是模型**：must 是按被引数选的，于是 LexGLUE（法律基准，899 引）占了 4 个
   漏洞数据集 facet，APR 论文占了 3 个补丁识别 facet；而同一批 query 下对题论文排第 1–28。
   这条比换 embedder、加精排、拆多查询、加深召回池加起来都重要。
5. **精排在本机 CPU 上不可用**：4.5 秒/对，55 facet 要 2.7 小时，而它只能改前 20 名的顺序。
   拿到 GPU 之前它不该出现在评测回路里。

## 九、下一步（按预期收益）

1. **人工换掉 `goldenset/LABEL_AUDIT.md` 里那 10 处**：每处都给了"对题且检索排前 30"的替代候选。
   这一步不做，后面所有数字都没有意义。
2. 冻结 55 个 facet → `eval_goldenset.py --topics goldenset` 出正式报告（唯一能对外的一步）。
3. 精排只打 21–50 名这一档：18 篇 / 16.4%；本机 4.5 秒/对，只精排 top-20 成本减半，或等 GPU。
   agg=top3 已经试过，无效。
4. 候选池重建：T20 这类 facet 的 `suggested` 里根本没有对题论文（检索能排到 3，但候选没收录），
   说明 scaffold 时的候选生成也要重做——不过要等标注先对，不然又是拿错答案对卷子。

## 十、复现

```powershell
$env:RA_INDEX_NAME="bge_small"; $env:RA_EMBED_MODEL="fastembed:BAAI/bge-small-en-v1.5"
python scripts/make_silver.py
python scripts/eval_goldenset.py --topics goldenset_silver --no-pipeline --mode hybrid --chunk-pool 2000 --out data/outputs/eval_silver.md
python scripts/eval_goldenset.py --topics goldenset_silver --no-pipeline --mode sparse --out data/outputs/eval_silver_sparse.md
python scripts/eval_goldenset.py --topics goldenset_silver --no-pipeline --chunk-pool 6000 --out data/outputs/eval_silver_pool6000.md
python scripts/eval_goldenset.py --topics goldenset_silver --no-pipeline --chunk-pool 2000 --facets data/outputs/label_audit.txt --out data/outputs/eval_silver_clean43.md
```
