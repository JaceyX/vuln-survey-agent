# 漏洞研究综述助手 · vuln-survey-agent

[![tests](https://github.com/JaceyX/vuln-survey-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/JaceyX/vuln-survey-agent/actions/workflows/tests.yml)
[![python](https://img.shields.io/badge/python-3.13-3776AB.svg)](https://www.python.org/)

一个把"每条结论必须落到原文片段"当硬约束的文献综述系统。五种角色分工编排，引用核验不过就驳回重写，证据不足时降级标注而不是补一句看起来合理的话。

A verifiable literature-survey agent for vulnerability research: five-role orchestration, per-citation grounding to `paper#section#i` chunk ids, and a review loop that rejects instead of hallucinating.

---

## 要解决的问题

用 LLM 写综述，坏的不是文笔，是三件事同时发生：段落读起来像论文但没有出处；引用是编的，形式上对、库里查不到；原文互相矛盾的结论被抹平成一句"研究表明"。

这个项目只围绕一件事设计：**把"有没有依据"变成可执行断言**。所以引用单元是构建索引时就固定的 `paper_id#section#i`，生成到核验是同一个字符串比对，不靠语义相似度猜。

## 实测结果

语料 1117 篇、43887 个片段（arXiv cs.CR + OpenAlex，2021–2026，三键去重后入库），评测集 20 个主题 / 55 个子问题 / 110 条必须引用论文，全部人工确认后冻结。

**检索（55 个 facet，bge-small，片段池 2000，top-20）**

| 配置 | Recall@10 | Recall@20 | MRR |
|---|---|---|---|
| 稀疏单路（BM25F） | 0.300 | 0.418 | 0.174 |
| 稠密单路（bge-small） | 0.327 | 0.455 | 0.210 |
| 混合 + RRF | 0.355 | 0.527 | 0.246 |
| 稀疏 + 论文级融合 | 0.400 | 0.491 | 0.289 |
| 稠密 + 论文级融合 | 0.373 | 0.545 | 0.280 |
| **混合 + 论文级融合（默认）** | **0.391** | **0.591** | **0.293** |

补一层论文级稀疏通道后三路差距被压平：稀疏+融合的 @10 甚至反超混合（0.400 vs 0.391），@20 与 MRR 仍是混合最好。也就是说，稠密通道的边际价值只剩 @20 上那一点。

**但 0.591 对截断线极其敏感**（`scripts/recall_curve.py`）

| 截断 | v1 Recall | v1 零召回 facet | v2 Recall | v2 零召回 facet |
|---|---|---|---|---|
| top-10 | 0.391 | 22 | 0.464 | 18 |
| top-20 | 0.591 | 12 | 0.600 | 9 |
| top-50 | **0.827** | 3 | 0.836 | 2 |
| top-100 | **0.918** | 1 | 0.918 | 0 |

口径不变（仍是 top-20，20 个位置分给 20 篇论文），但这张表拆掉了一个含糊说法：**大部分 must 论文语料里都有、也排进了前 100，问题是挤在 21–50 名**。所以"9 个零召回"里真正属于"检索不到"的只有 1 篇（T14/F2 的那条 must 根本没入库），其余是截断线外几名。

**查询式第二版（`goldenset_v2/`，同一批 must，只重写"怎么问"）**

v1 的查询是"子问题名直接当检索式"，描述的是综述要讨论什么，不是摘要会怎么写。按一套固定规则重写全部 55 条（写明研究对象 + 任务动作 + 摘要术语，8–12 词，`scripts/rewrite_queries.py`），两版都冻结、都报：

| 口径 | Recall@10 | Recall@20 | MRR | @20 零召回 facet |
|---|---|---|---|---|
| v1（原名） | 0.391 | 0.591 | 0.293 | 12 |
| v2（重写） | 0.464 | 0.600 | 0.446 | 9 |

7 个 facet 涨、6 个跌、42 个不动。**结论不是"重写更好"**：@20 只多 0.009，落在单 facet 抖动（±0.05）内；真正的变化是 MRR +0.153——改写让对题论文排得更前，而不是让更多对题论文挤进 top-20。三个零召回 facet 换成具体对象后恢复（0 → 0.5），另外两个反而掉出 top-20，说明措辞既有救回来的也有踩坏的。两版快照都在 `data/outputs/snapshot_top20{,_v2}.json`。

**多查询融合探到这条路的顶**（`scripts/ablation_multiquery.py`）

"7 涨 6 跌"意味着两种措辞各自踩坏不同的 facet，于是自然的问题是：不选版本，把两路结果 RRF 合起来能不能吃掉两边的正收益？答案是可以，但只吃掉一小口：

| 口径 | Recall@10 | Recall@20 | MRR |
|---|---|---|---|
| v2 单路 | 0.464 | 0.600 | **0.446** |
| 两路 RRF 融合 | **0.473** | **0.609** | 0.420 |
| （作弊上界）逐 facet 取两路最优 | 0.500 | 0.655 | 0.508 |

融合在 50/55 个 facet 上和 v2 单路同分——它并没有"自动挑出更好的那版措辞"，只是偶尔被 v1 拉一把。相对 v2 净收益 +0.009，而作弊上界是 +0.055，也就是**只能拿到 17%**，代价是 MRR 掉 0.027（RRF 让两路共识的中等论文压在单路高分论文之上，5 个 facet 因此掉 0.5）。所以瓶颈不在问法：同一批 must 换两种人类措辞，能捞回来的上限就是 0.655，融合只实现六分之一。再往下得动检索单元（全文级）或按子问题类型分流，不是继续造句。

**端到端（DeepSeek `deepseek-chat`，55 个 facet 全量）**

| 指标 | 值 |
|---|---|
| 引用存在性核验通过率（按整库判） | **1.000**，55/55 草稿都挂了引用 |
| 引用落在本次检索 top-20 内 | 0.499 |
| 引用支撑率（抽检 100 条，分层各 50） | **0.73**，partial 0.27，unsupported 0 |
| 随机换片段的负对照 | supported **0 / 50** |
| 整篇无引用 / 审稿未通过 | 0 / 0 |

支撑率是 2026-12-14 补测的：8 个 facet 的草稿里取全部引用（按引用句去重共 171 条），按"证据是否落在本次 top-20"分层各抽 50 条，判据要求**逐字摘出支持原句**，摘不到只能算 partial。负对照把结论句配上别人的片段，50 条里没有一条被判 supported——说明判定器不是顺着结论读原文。结论：引用不是编的、也不是贴错；真正的问题在覆盖（一半证据在 top-20 之外），不在引用质量。详见 [`data/outputs/cite_audit_strict.md`](data/outputs/cite_audit_strict.md)。

**三组消融**：按论文去重 +0.1364（@20 0.3909 → 0.5273）、论文级融合 +0.0636（→ 0.591）、cross-encoder 精排 −0.25（0.5833 → 0.3333，默认关闭）、审稿回环 10 facet 零触发（产物逐字相同，定位为回归守卫）。

三处必须一起说的口径：检索增益的一半以上来自"把 20 个位置分给 20 篇论文"而不是模型；融合层的开关与深度是在这 55 个 facet 上选的，属同卷调参，真实增益按 +0.03~+0.06 说更稳；**标注只有一人完成，没有第二标注员一致性（IAA）**。完整报告见 [`data/outputs/eval.md`](data/outputs/eval.md)。

**成品级覆盖率：检索到了 ≠ 写进去了**（`scripts/eval_goldenset.py`，10 个 facet 抽样）

早先所有指标都停在检索层，`recall@20` 回答的是"该引的论文在不在候选里"，不回答"有没有写进文章"。中间隔着 reader 抽 claim、synthesizer 合并、writer 落笔三道，每一道都可能把论文丢掉。补上 `must_coverage`（按 `chunk_id` 还原到论文、再看正文引没引）后，同一批 10 个 facet（故意含 4 个零召回）上：`recall@20` **0.30**、成品覆盖 **0.25**。

两个方向的偏差都出现了，比均值更能说明问题：

- **T13/F1**：检索把 2 篇 must 全排进 top-20（`recall@20` 1.0），正文一篇都没引（覆盖 **0.0**）——检索全中，成品全丢。
- **T03/F0**：`recall@20` 只有 0.5，成品覆盖 **1.0**——reader 自己往下捞到的证据超出了 top-20，反而把另一篇引上了。

所以两个数谁高谁低不固定，唯一确定的是它们不是同一个指标。成本也一并记了（实测 usage，不按字符估）：**9.6k token / facet、约 ¥0.034 / facet**（输入 2 元/M、输出 8 元/M 的估计价），跑完 55 个 facet 的模型花销在 2 元以内。

> 55 个 facet 的全量数字还没跑完：DeepSeek 账户余额在开跑时就不够了（HTTP 402），只留下这 10 个。评测脚本现在支持逐 facet 落盘（`--checkpoint` + `--resume`），充值后可以直接续，不用从头再花一遍钱。

**零召回归因：18 条 must 逐条查**（`scripts/zero_recall_diagnosis.py`，v2 的 9 个零召回 facet）

之前只有一句"问的概念和摘要写的对象对不上"，现在每条 must 都有名次和词覆盖：

| 归因 | 篇数 | 含义 |
|---|---|---|
| 21–50 名 | **9** | 差一口气，动排序能救 |
| 51–100 名 | 6 | 主题沾边但整篇排不上来 |
| 101 名以外 | 2 | 摘要里几乎不提这个问法 |
| 未收录 | 1 | 采集漏了（T14/F2 那条 must 不在语料里） |

查询词与该论文标题+摘要**零重叠**的只有 1/18 篇；词覆盖率中位数在 0.5 以上。所以"改问法救不了"这个判断是错的——数据说一半的 must 就在 21–50 名，是排序与截断的边界问题，不是语料缺失。

## 架构

```
                ┌──────────────── MCP（stdio）────────────────┐
                │ search_papers / fetch_paper / get_citations │
                └───────────────────┬─────────────────────────┘
                                    │
  主题 ──► planner ──► reader ×N（线程并行）──► synthesizer ──► writer ──► reviewer
             │             │                      │              │           │
         子问题 3–5    每子问题 6 篇          合并去重/标冲突    成文带引用   引用核验
                                    │                                      │
                                    └──────── 有 issue 就回炉（最多 2 轮）◄─┘
```

- **planner** 把主题拆成 4 个互不依赖的子问题，在线走模型，离线走模板。
- **reader** 每个子问题独立检索、论文级去重、抽 claim，每条 claim 必须带 `evidence`（一个真实 chunk_id）。
- **synthesizer** 合并 claim、按极性词判正负，同一子问题下结论矛盾就记成 conflict，留到正文并列呈现。
- **writer** 按子问题分节，引用标记原样保留；prompt 里硬性要求每节至少 2 处引用、冲突单列一节。
- **reviewer** 三查：引用是否指向库里真实 chunk、每个子问题是否 ≥2 条证据、检出的冲突是否写了。输出 `issues[]`，有 `invalid_citation` / `no_citations` / `thin_coverage` / `missing_conflict` 就回炉。

**A2A 层**：五个角色各起一个 stdlib HTTP 服务，`GET /.well-known/agent.json` 返回 Agent Card，`POST /` 收 JSON-RPC 2.0 `message/send`；编排端先发现卡片再逐段调用，超时 180 s、重试 2 次，失败按阶段降级并落 trace。只实现同步任务与卡片发现，没有 streaming / pushNotifications / `tasks/get`。单主题端到端 27.3 s（reader 最重 8.8 s）。

## 快速开始

不联网、不装模型也能跑完整链路（自动降级到 MockLLM + 哈希向量）：

```bash
python scripts/demo_offline.py            # 合成语料 → demo 索引 → 检索对比 → 流水线 → 报告
python -m unittest discover -s tests -q   # 81 个单测，约 3 秒
python -m app.server 8000                 # 浏览器演示 http://127.0.0.1:8000（SSE 逐阶段）
python -m review_agent.mcp_server         # MCP stdio server，供 Cursor 等客户端挂载
```

接真实模型和真实语料：

```bash
cp .env.example .env                      # 填 RA_LLM_BASE_URL / RA_LLM_MODEL / RA_LLM_API_KEY
export RA_INDEX_NAME=bge_small
export RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5

python scripts/build_corpus.py --max 400 --openalex --sort submittedDate
python scripts/fetch_pdfs.py --limit 250  # 断点续传，已下的 PDF 复用
python scripts/build_index.py --rebuild   # 从 papers.jsonl 现切，全文一改就生效
python scripts/corpus_report.py           # 语料体检，覆盖不够会打 ❌

python scripts/eval_goldenset.py --topics goldenset --mode hybrid --chunk-pool 2000 --out data/outputs/eval.md
python scripts/eval_goldenset.py --topics goldenset --no-pipeline --no-paper-fuse    # 复现旧基线
python scripts/eval_goldenset.py --topics goldenset --checkpoint data/outputs/eval.jsonl --resume  # 断了续跑
python scripts/ablation.py --mode collapse                                            # 17 秒
python scripts/review_injection.py                                                    # 审稿门槛注入实验
python scripts/recall_curve.py                                                        # R@10/20/50/100 曲线
python scripts/zero_recall_diagnosis.py --topics goldenset_v2                         # 零召回逐条归因
python scripts/run_a2a.py --topic "LLM-based vulnerability detection"                 # 五服务端到端
```

`--checkpoint` 是逐 facet 追加写：模型余额耗尽、Ctrl-C、断网都只损失当前这一条，已跑完的钱不会白花。

评测集为空或全部还是 `draft` 时，`eval_goldenset.py` 会直接退出，不产出数字——不把 0 当指标。

## 复现指标

语料和索引都不入库（全文 235 MB、向量 43887×384），但仓库里带了 `data/outputs/snapshot_top20.json`
（168 KB）：55 个 facet 的 query、`must_cite`、按名次排好的 top-20 `paper_id`，加上这 459 篇论文的
标题 / 年份 / DOI，must 论文另附 400 字摘要——判标注的人不用下语料也能看。

```bash
python scripts/verify_snapshot.py     # 只用标准库，约 3 秒
```

输出与本页的 0.3909 / 0.5909 / 0.2932 逐位相同，同时校验三件事：逐 facet 存的数字与按名次重算一致
（防手改）、`retrieved` 无重复 id（去重真的做了）、每条 `must` 都能在 `papers` 里查到（无悬空 id）。
`tests/test_snapshot.py` 里有一个用例直接跑这份快照，CI 每次提交都验。

重算不等于复跑。要重新产出快照（换语料、换模型、改查询措辞），先建库，再
`python scripts/export_snapshot.py`（`--topics goldenset_v2` 出第二版）。这是有意分层的：**让人能验证结果，又不要求人先下载 235 MB**。

## 目录

```
config.py                      全部配置走环境变量
review_agent/
  arxiv.py openalex.py nvd.py  采集：Atom 解析 / 倒排摘要还原 / CVE 2.0
  pdf.py                       pypdf 抽文本，识别扫描版
  dedupe.py                    arxiv_id / doi / 标题 三键合并
  chunk.py                     章节识别 → 句子边界滑窗，chunk_id = paper#section#i
  embed.py                     HashingEmbedder（零依赖）| BgeEmbedder（懒加载）
  store.py                     LocalStore（numpy + jsonl）| MilvusStore（HNSW），同接口
  retrieval.py                 BM25F + dense + RRF + 论文级 BM25 融合 + CrossEncoder 重排
  llm.py                       OpenAI 兼容客户端 + MockLLM
  pipeline.py                  五阶段编排 + trace + 审稿回环
  metrics.py                   Recall@k / MRR / 引用核验 / 覆盖度
  mcp_server.py                MCP stdio server（3 个工具）
  a2a_card.py a2a_server.py    五张 Agent Card + 五个角色服务
app/server.py                  SSE 演示（标准库，无 fastapi 也能跑）
scripts/                       采集 / 建库 / 评测 / 消融 / 标注 / 一致性 / A2A 编排
goldenset/                     T01–T20.json + _SPEC.md（冻结纪律）+ _SELECTION.md（挑选规则）
tests/                         unittest，零网络
data/outputs/                  全部评测报告 + 逐 facet 明细 + snapshot_top20.json（可复算快照）
LICENSE                        MIT
```

## 设计取舍

**引用单元在建索引时就固定。** `chunk_id = paper_id#section#index`，核验退化成集合查询。断句按标点边界而不是定长切，否则一句话被劈开、引用就永远核验不过。

**融合用 RRF，不做加权求和。** BM25 分数量纲和余弦完全不同，加权要额外调归一化参数且换语料就失效；RRF 只吃排名。

**排序单位是论文，不是片段。** 评测问的是"这篇该不该出现"，片段级只能回答"这 300 词像不像问题"。两种粒度各建一条 BM25，做 RRF 融合，不调权重、不加延迟。

**去重放在切块之前。** 先 dedupe 再 chunk，避免同一篇论文的近似重复贡献多份证据、把召回虚抬上去（PrimeVul 一类数据集的经典坑）。

**审稿是可执行门槛，不是话术。** reviewer 输出的 issue 决定是否打回；两轮不过就在正文标注"证据不足"。宁可降级也不编。

**核心链路零第三方依赖。** BM25 自写、LocalStore 用 numpy、embedder 有哈希兜底，BM25 分词与打分都有单测。目的是换机器、断网、无 GPU 也能复现。

**MockLLM 是一等公民。** 没有 key 时自动降级，输出仍带引用标记，所以引用核验、评测、CI 全都能离线跑。

**"引用不对"是两种错，不是一个。** 编造（chunk_id 库里不存在，判据是整库）和没出处（chunk 存在、但不在本轮喂给 writer 的证据里，判据是那批证据）——早先共用一个 `invalid_citation` 名字，审稿器判后者、评测报告报前者，同一个词两个含义。现在 `CITE_RE` 全项目只有一份定义，`citation_stats` 只判存在性，`grounded_rate` 只判出处，`review()` 分别报 `invalid_citation` 与 `ungrounded_citation`；远程 reviewer 拿不到整库时返回 `existence_checked=false`，不把"没检查"说成"检查通过"。

**证据按整条装，不按字符切。** 送进 writer 的证据早先是 `json.dumps(claims)[:12000]`——切断点之后是坏 JSON 和整片消失的子问题，模型照样往下写。现在只送 claim / evidence / query / polarity 四个字段，装不下的整条丢弃并在 prompt 里显式写"另有 N 条未列出"，所以 JSON 永远可解析、丢了几条心里有数。

**限流分两层治。** 并发上限（信号量）在 `read_parallel`，退避重试在 `llm.chat`。线程数不等于 API 配额，只调线程数会在 55 个 facet 上零星吃 429，而一次 429 原本会把整个 facet 判成"模型答不出来"。

**模型只走 OpenAI 兼容一种协议。** DeepSeek / Qwen / 本地 vLLM 换 `base_url` 即可，不写四套 SDK。

## 实验记录

20 组实验，包括没成的。逐条明细在 `data/outputs/` 下同名报告里。

| # | 改动 | 结果 | 一句话 |
|---|---|---|---|
| 1 | 换 embedder + 加精排 + 多查询（主题级） | @20 0.14 → 0.17 | 瓶颈不在模型，在评测单位 |
| 2 | chunk_pool 2000 → 6000 | 四项指标一位小数不差 | 不是饱和，是 `pool or RERANK_TOP_N` 把 k 静默截到 50；修完 top-10 +0.036 |
| 3 | 换人工确认标注（旧 silver → frozen） | 0.291 → 0.527 | 0.29 测的不是检索，是标注跑题 |
| 4 | `title_boost` 6 / 10 / 14 | 三档零差异；**关掉**则 @20 −0.0091 | 量级无用，开关有用：只影响 T01-F0 一个 facet（0.5→0.0），不能当死参数删 |
| 5 | 论文级 BM25 融合 | +0.064 | 真收益，零延迟；但开关与深度在本卷上选的 |
| 6 | cross-encoder 精排 40 候选 | 6 facet 无一提升，**−0.25** | 判的是 300 词窗口、600 字符截断、分数离群三处失配叠加 |
| 7 | 伪相关反馈扩词 6 / 8 / 12 | 0.518 / 0.500 / 0.509 | 短查询更宽，加词只会更窄 |
| 8 | 中文子路线标签翻英文 | 0.591 → 0.555 | 中文在 BM25 分词里本就等于不存在，翻成英文反而把查询钉死 |
| 9 | 去掉结果级去重 | **−0.1364** | top-20 平均只有 12.87 篇不同论文，7.13 个槽位被相邻片段占掉 |
| 10 | 去掉审稿回环 | 10 facet 零触发 | 通过率改善来自 writer 的硬约束，不来自 reviewer |
| 11 | 引用核验口径：top-20 → 整库 | 0.65 → 1.000 | 指标定义写错比模型错更致命 |
| 12 | 边界集 47 篇交模型独立复核 | 31 留 / 4 删 / 12 不确定，po = 0.660 | 争议集中在“子问题边界”，不是论文质量 |
| 13 | 第二轮只补读新增子问题 | 10 facet 复审仍 0 触发；盲补查询原来一条都没发出过 | `by_topic` 只收有证据的子问题，`thin_coverage` 里永远没有具体子问题名，补检索是死代码 |
| 14 | 查询式重写（55 条，v2 冻结） | @20 +0.009、@10 +0.073、MRR +0.153，7 升 6 降 | 改写让对的排更前，没让更多对的进来 |
| 15 | 两版措辞 RRF 融合（不选版本） | @20 0.609、@10 0.473、MRR −0.027 | 只拿到作弊上界（0.655）的 17%，50/55 个 facet 等于 v2 单路 |
| 16 | 审稿器注入 5 类错误草稿 | 5/5 全部点名，干净稿 0 误报 | "零触发"是守卫沉默，不是守卫失灵 |
| 17 | 补成品级 must 覆盖率（10 facet） | 检索 0.30 → 成品 0.25；T13/F1 检索 1.0 而覆盖 0.0 | 检索指标测的不是成品，两个数必须分开报 |
| 18 | 9 个零召回 facet 逐条归因（18 条 must） | 9 条在 21–50 名、6 条 51–100、2 条 101+、1 条未收录 | 一半是"差一口气"，不是语料缺失 |
| 19 | 召回曲线 R@10/20/50/100 | 0.391 / 0.591 / 0.827 / 0.918；零召回 12 → 3 → 1 | 0.591 是严格截断，不是系统上限 |
| 20 | 论文级精排（query × title+abstract，top-50 候选） | @20 0.591→**0.609**、@10 0.391→0.446、MRR +0.038；零召回 12→10；7 抬 4 掉；12.6 s/facet | 排序能捞回一点，代价约 200× 延迟，默认不开 |

三个值得展开的：

**粒度错配是这轮最大的发现，也是最便宜的修正。** 摘要被切成 5–8 个片段后，整篇主题对的论文常被排到 22–85 名。补一层论文级 BM25 后 @20 从 0.527 到 0.591，零延迟。反向验证更说明问题：去掉结果级去重（按论文聚合）、只用片段级 top-20，@20 掉回 0.3909——**主结果那 0.20 的增益里，0.1364 只是"把 20 个位置分给 20 篇论文"**，与模型能力无关。

**精排的负收益能落到机制上（片段级），正收益很小（论文级）。** 片段级精排：拿 T08-F4 逐条对名次，送进 cross-encoder 的是正文中段 300 词窗口（该引论文落在 Related Work，字面完全不像 query）；本机为省内存截到 600 字符，PDF 抽出还是 `mem-\norization` 这种断词；分数压成离群值（top1 1.766、第 2 名 0.392、其余全负），排序实际由某一片段的偶然命中决定，20 名与 base 20 名几乎是两批论文，净 −0.25。论文级重排（query 对 title+abstract，top-50 候选）修掉了这三个失配，@20 从 0.591 到 0.609、MRR +0.038、零召回 12→10——但 7 个 facet 抬进来、4 个被挤出去，净收益不足以抵 12.6 s/facet 的延迟，所以只作为可复现实验保留，不设默认。

**接真实模型才暴露的两种静默失败。** 55 个 facet 首轮跑完，16.4% 的草稿整篇没挂引用——审稿器只查"引用对不对"、不查"有没有引用"，`citation_stats` 还把零引用算成 0% 通过；另有 52/55 被判未通过，全是"冲突结论没呈现"，因为 MockLLM 分支会自己补冲突小节，真实模型分支的 prompt 里根本没写。两处都在系统侧修掉，复跑归零。离线 mock 跑通不代表真模型跑通，约束得同时写进 prompt 和审稿器。

## 已知限制

- **单人标注，无 IAA**。规则按 SLR 三层结构写进了 `goldenset/_SELECTION.md`（4 纳入 / 4 排除 / 10 项 QA，阈值 8/10），并用"语料内被引入度"（他人全文引用其 arXiv/DOI 的次数）做代表性代理：must 0.80 vs 非 must 0.20，AUC 0.631。这只用来收敛待复核范围（110 条 → 47 条），不当筛选器。
  2026-12-14 把 47 条边界样本交给 DeepSeek 独立复核（同一份判据、盲评、temperature 0）：31 留 / 4 删 / 12 不确定，原始一致率 **0.660**；κ 因首标注标签恒定而无识别力（一方恒定时 κ 上界为 0）。判删的 4 条里 2 条看标题就像子问题错配、1 条是观点文（违反自定的"纯 survey 不算"），已记入待议，**未改动冻结集**——一改就要重跑全部指标。见 `data/outputs/llm_ias.md`。
  **这仍不是双人标注**：第二标注员是模型，与首标注相关性偏高；另外 12 条不确定全部来自"500 字摘要里看不到量化数值"，属截断产物而非真分歧。
- **引用准确率只能说到 0.73，且判定者仍是模型**。100 条分层抽检（严格判据要求逐字摘原句）支撑率 0.73、partial 0.27、unsupported 0，负对照 0/50。三个限度必须一起讲：判定者与 writer 同族、只喂 1200 字符片段、只覆盖 8 个 facet；partial 那 27% 里多数是"原文只支持结论的一部分"。见 `data/outputs/cite_audit_strict.md`。
- **零召回不等于检索不到**。v2 有 9 个 facet 在 top-20 里一个 must 都没有，但逐条追下去：18 条 must 里 9 条排 21–50 名、6 条 51–100、2 条 101 名外、1 条根本没入库；查询词与论文标题+摘要零重叠的只有 1 条。放到 top-100 看，v2 的零召回是 **0**。所以这 9 个是"截断线外几名"的问题，不是语料缺失——之前的说法（"问的概念和摘要写的对象对不上"）只对少数几条成立。改问法已经到顶（上界 0.655、融合只拿 17%），论文级重排也只能把零召回从 12 压到 10 且代价 200×，**最后几名靠现有信号区分不开**。见 `data/outputs/zero_recall.md`、`recall_curve.md`、`ablation_paperrerank.md`。
- **只有检索指标能离线复算**。快照覆盖 Recall@k 与 MRR；引用通过率、成品级 must 覆盖率、成本台账、消融里的模型行为（reviewer 是否触发、writer 约束的效果）都要真模型 + 真语料，clone 的人只能读报告，不能重跑。
- **成品级覆盖率目前只有 10 个 facet**。补这个指标时 DeepSeek 余额不够（402），55 个 facet 的全量没跑完，README 里那个 0.25 来自 10 个抽查 facet（含 4 个零召回），不是全量均值；脚本已支持 `--checkpoint/--resume`，充值后能续跑补齐。
- **Milvus 分支跑通了，但只验证了数据通路**。43887 × 384 灌进 milvus-lite，与 LocalStore 在 10 个 facet 上对拍：top-20 重合率 1.0、分数逐位相同，说明字段、metric、批量插入都没问题；也说明 milvus-lite 下 HNSW 没体现近似行为（或恰好全召回）。**近似检索在真实规模下的表现仍未验证**，那要连真 Milvus 服务。见 `data/outputs/milvus_smoke.md`。
- 本机 23 GB 内存、无独显（commit 常年 80/82 GB），torch 版 bge 必 OOM，改用 fastembed int8；43887 片段建库 2001 s，加载 3.6 s，单次混合检索 0.06 s。
- 406 篇 ACM/Elsevier 论文非 OA、只有摘要，摘要级片段做不了引用准确率抽检。
- 单机单进程，无队列；`app/server.py` 是演示用。已加两道闸：设 `RA_DEMO_TOKEN` 就要求 `?token=` 或 `X-Demo-Token`，`RA_DEMO_RATE_PER_MIN` 按 IP 限速，`/health` 会如实报出闸门状态（默认两者都空，只在本机演示）。真要上公网仍需 FastAPI + 队列 + 会话隔离。

## 许可

MIT（见 [LICENSE](LICENSE)）。语料版权归原作者，`data/raw` 与索引不入库；`data/outputs/` 里的快照只带标题、年份、DOI 与短摘要节选，用于复核。
