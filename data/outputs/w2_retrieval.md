# W2 检索层实验报告（代码对比可用，指标不可对外）

日期：2026-12-08　索引：`data/index/bge_small`（36668 片段，dim 384）　硬件：Ryzen 8C16T，无独显，系统 commit 峰值 80/82GB

> 这不是可用于对外报告的 Recall。`must_cite` 全部未冻结，这里的"关键论文"取的是候选池前 5 篇（按被引排序、含噪声），
> 属于"机器给自己出题"。表格的用途只有一个：**判断哪套检索配置更值得留在代码里**。

## 一、结论先说

1. **四种配置的天花板一样低**：Recall@20 在 0.13–0.18 之间横跳，换 embedder、加深候选池、加 cross-encoder 精排都救不动。
2. **瓶颈不在检索配置，在评测集与语料**：关键论文在论文级排名是 21–316 名（见第三节），意味着"再多召回一点"就能进 top20；但它们进不去的原因是同一类目下有 180+ 篇高度同质的论文在抢 20 个位置。
3. **真正该改的是标注单位**：把"一个主题一个查询"改成"一个主题 4–5 个子问题"，`must_cite` 挂到子问题上。现在这个设计下，Recall@20 ≥0.80 在结构上不可达，跟用什么模型无关。
4. **本机跑不了 torch 版 bge**：系统 commit 80.4/82.6GB，第一次 forward 就 `DefaultCPUAllocator` OOM。改走 fastembed（onnxruntime + int8），21 分钟建完 36668 片段，常驻 300MB。

## 二、配置对比（同一批 20 主题、同一套临时 must）

| 配置 | Recall@20 | MRR | 单主题耗时 | 备注 |
|---|---|---|---|---|
| BM25 sparse（标题整串加成） | 0.140 | **0.198** | 0.06s | MRR 最高，说明"召回少但排得准" |
| dense（bge-small int8，384 维） | 0.170 | 0.072 | 0.01s | 召回略高、排序很散 |
| hybrid（BM25 + dense + RRF） | 0.170 | 0.104 | 0.06s | 与 dense 持平 |
| sparse + rerank(40) | **0.180** | 0.138 | 3.13s | 唯一有正收益的组合 |
| dense + rerank(40) | 0.160 | 0.158 | 2.85s | 反而掉 |
| hybrid + rerank(40) | 0.140 | 0.149 | 5.71s | 明显掉 |
| 多查询（主题名 + note 路线词，RRF 融合）sparse | 0.130 | 0.195 | 0.15s | 无收益 |
| 多查询 hybrid | 0.170 | 0.113 | 0.18s | 无收益 |

逐主题看，绝大多数主题是"5 篇里中 1 篇"（0.20），少数 0.40–0.60，T05/T08/T09/T14 长期 0.00。
分布说明：top20 只稳定覆盖"这个主题最典型的那一篇"，覆盖不到同一主题下的不同路线。

## 三、关键诊断：关键论文到底排多少名

把片段池掘到 3000、按论文去重后的真实排名：

| 主题 | 5 篇 must 的论文级排名 |
|---|---|
| T01 LLM-based vulnerability detection | 90 / 22 / 93 / 108 / 144 |
| T09 coverage guided fuzzing | 289 / 56 / 131 / 316 / 167 |
| T16 vulnerability datasets and benchmarks | 213 / 195 / 98 / 149 / 21 |

不是"没进库"，也不是"匹配不上"，是**排在 21–316 名**。而 T01 的查询词 `llm/based/vulnerability/detection` 在语料里有 180+ 篇论文的标题完整包含，标题加成之后大家分数被拉平，谁正文提得多谁赢——一篇 2026 年新论文的正文会把这句话提十几次，2019–2022 年的经典论文只有摘要，天然吃亏。

这条也解释了为什么"再加一层精排"只在 sparse 上有效：sparse 的候选池本身就窄而准（MRR 0.198），精排只是把 40 篇里的对的那篇往上提；hybrid 的池子里混进了大量同质新论文，精排再准也只能在错的池子里挑。

## 三点五、facet 化前后对照（已做，收益有限）

把 20 主题拆成 55 个子问题（`scripts/scaffold_facets.py`），同一批候选、同一索引，只换查询串：

| 查询方式 | Recall@10 |
|---|---|
| 旧：主题名当查询 | 0.148 |
| 新：facet 子查询（主题名 + 路线英文词） | 0.170 |

55 个 facet 里，变好 5 个、变差 3 个、持平 47 个（`data/outputs/facet_ablation.md`）。

原因很直白：多数主题名里已经含了路线词（`coverage guided fuzzing`、`patch correctness assessment`），
子查询拼上去等于重复一遍，没带来新信息；只有"主题名很泛 + 路线很具体"的那几个（T05-F5、T09-F3、T11-F7、T13-F1、T14-F9）涨到 0.5–1.0。

**所以拆 facet 不是万能药**：它解决的是"评测单位不匹配"，不是"召回能力不足"。真要涨分还是要靠人工 must 集 + 候选清洗 + 语料扩容（1000 篇摊到 20 主题，每主题只有 50 篇，池子太浅）。

## 三点六、把语料从 1001 扩到 1117 篇后复测：没涨，还摊薄了

按 20 个主题名重跑采集（`--append`，arXiv + OpenAlex，近 6 年），去重后 1001 → 1117 篇，补了 121 篇 PDF，
全文覆盖 711/711（有 PDF 源的抽全率仍 100%），片段 36668 → 43887，索引重建 2001s。

| 配置 | 1001 篇语料 | 1117 篇语料 |
|---|---|---|
| sparse | 0.140 | **0.120** |
| dense | 0.170 | **0.150** |
| hybrid | 0.170 | 0.170 |
| facet A/B（旧→新） | 0.148 → 0.170 | 0.127 → 0.155 |

三个数里两个掉了。原因不复杂：新增的 116 篇是按主题名召回的"最新最像"论文，正好压在经典论文前面，
候选池变深、竞争变激烈，而 must 集没变。**这反过来说明：在标注冻结之前，任何"扩语料/换模型"的收益都无法被可靠测量**——
指标的分母（该被召回的论文）还是机器挑的，扩什么都是在移动靶子。

结论和上一节一致，而且更硬：**下一步只有一件事值得做——人工把 55 个 facet 的 must_cite 冻结**。
其余优化在标注冻结前都不可信。

## 四、代码层面因此做的改动（都留在仓库里）

1. `retrieval.py`：`search_papers` 从"取 160 片段去重"改成"深挖 chunk_pool → 按论文取最高分聚合 → 可选精排"，这才是两段式检索的正确形状。
2. `retrieval.py`：`sparse` 增加"查询词全部命中标题"的 idf 加成（替换原来"标题重复 3 次"的做法，后者实测只把 vul-rag 从 MISS 挪到 244 名）。
3. `retrieval.py`：新增 `search_papers_multi`（多查询 RRF），为 W3 的查询规划留接口；本轮实测在主题级无收益，但在子问题级待验证。
4. `embed.py`：新增 `FastEmbedEmbedder`（`fastembed:BAAI/bge-small-en-v1.5`）与 `FastEmbedReranker`（batch 4、600 字符截断，默认参数会申请 805MB 连续缓冲区直接 OOM）。
5. `store.py`：`LocalStore.build` 改分批编码 + `vectors.partial.npy` 断点续跑 + 维度校验；断线/崩溃重跑能接上（本轮就是靠它从 22% 接回来的）。
6. `scripts/eval_dryrun.py`：新增的多配置干跑脚本，文件头写明 DRYRUN，防止数字被误当指标引用。

## 五、下一步（按收益排序）

1. **人工勾 facet 的 must_cite**：骨架已生成（20 主题 → 55 facet，`goldenset/REVIEW.md`），每个 facet 勾 2–4 篇，
   `status` 改 frozen 后 `python scripts/eval_goldenset.py` 出正式 Recall。这是唯一能让指标变真实的一步。
2. **清洗候选池**：自动领域过滤只抓到 1/240（T05 那条"pruning false-positives"其实是对的），
   T17 混进的"采购诚信"、T19 混进的"社会照护中的脆弱性"必须人工剔——关键词过滤挡不住这种。
3. **扩语料到 3000+ 篇**：1000 篇摊到 20 个主题，每主题只有 50 篇，池子太浅，经典论文容易被新论文淹没。
4. 换 bge-m3 只在有 GPU / 32GB+ 空闲内存的机器上做；本机结论已经证明换模型不是当前瓶颈。

## 六、复现

```powershell
$env:HF_ENDPOINT="https://hf-mirror.com"
$env:RA_INDEX_NAME="bge_small"
$env:RA_EMBED_MODEL="fastembed:BAAI/bge-small-en-v1.5"

# 建索引（36668 片段约 21 分钟，可断点续跑）
python scripts/build_index.py --rebuild

# 三路对比
python scripts/eval_dryrun.py --modes sparse,dense,hybrid --out data/outputs/dryrun.md
# 加精排（bge-reranker-base int8，约 3 秒/主题）
python scripts/eval_dryrun.py --modes sparse,dense,hybrid --rerank fastembed:BAAI/bge-reranker-base --rerank-pool 40 --out data/outputs/dryrun_rerank.md
# 多查询
python scripts/eval_dryrun.py --modes multi:sparse,multi:hybrid --out data/outputs/dryrun_multi.md
```
