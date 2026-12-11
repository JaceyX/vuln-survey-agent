# 漏洞研究综述助手（vuln-review-agent）

[![tests](https://github.com/JaceyX/vuln-survey-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/JaceyX/vuln-survey-agent/actions/workflows/tests.yml)

面向漏洞研究方向的**可核验文献综述系统**：多 Agent 编排 + MCP 工具 + 引用逐条落地到 `chunk_id`，审稿不通过就驳回重写，而不是把一堆看着像论文的段落直接吐给你。

## 当前状态（别信空话，看这张表）

| 能力 | 状态 | 说明 |
|---|---|---|
| 六阶段流水线（plan→read×N→synthesize→write→review） | ✅ 跑通 | 离线 MockLLM 与在线模型同一条路径 |
| 混合检索（BM25 + dense + RRF） | ✅ 跑通 | 零依赖自实现，单测覆盖 |
| 三键去重（arxiv_id / doi / 标题） | ✅ 跑通 | 合成语料上验证过合并与 canonical 选择 |
| MCP server（stdio，3 个工具） | ✅ 跑通 | `initialize` / `tools/list` / `tools/call` 均实测 |
| A2A 五服务（JSON-RPC `message/send`） | ✅ 跑通 | 各角色 `/.well-known/agent.json` 可发现；单主题端到端 27.3s，trace 落 `data/runs/` |
| SSE 演示服务 | ✅ 跑通 | `stage / draft / done` 事件，浏览器可直接看 |
| 评测脚本（Recall@k / MRR / 引用核验） | ✅ 跑通 | goldenset 为空时不会假装有指标 |
| 单元测试 | ✅ 32 passed | `python -m unittest` |
| 真实采集链路 | ✅ 小样验证 | arXiv 12 篇 → 138 片段；2 篇 PDF 全文抽出并重切 |
| 真实语料 | ✅ 已建 | **1117 篇**（arXiv cs.CR + OpenAlex 20 主题扩充），**43887 片段**，2021–2026 |
| 全文覆盖 | ✅ 64% | 711 篇（有 PDF 源的 711 篇 **100% 抽全**；另 406 篇为 ACM/Elsevier 非 OA，只有摘要） |
| goldenset 候选池 | ✅ 已生成 | 20 主题 × 12 篇 = 240 篇，**100% 映射到语料 `paper_id`**，`must_cite` 待人勾 |
| 端到端真实语料 | ✅ 跑通 | 3 个主题各 <1s（MockLLM），引用核验 100%，44k 片段单次检索 0.1s |
| 真实指标（Recall@20 等） | ✅ 全量 55 个 facet | `data/outputs/eval.md`：hybrid + 论文级融合 **R@10 0.391 / R@20 0.591 / MRR 0.293**（不叠融合 0.355/0.527/0.246；sparse 0.418→0.491，dense 0.455→0.545） |
| 挑选规则与 IAA 协议 | ✅ 已落 | `goldenset/_SELECTION.md`（4 纳入 / 4 排除 / 10 项 QA 8 分制）+ `scripts/selection_score.py`（语料内被引入度：must 0.80 vs 非 must 0.20，AUC 0.631；边界集 47 篇待双人复核） |
| 消融（去重 / 精排 / 审稿器） | ✅ 三组已跑 | `scripts/ablation.py --mode {collapse,rerank,review}`；去重 +0.1364、精排 −0.25、审稿器 0/10 触发（`data/outputs/ablation_*.md`） |

一句话：**链路是真的，指标也有了全量版**（55 个 facet、110 条 must、人工确认后冻结）。简历可写 hybrid Recall@20 0.591，
但要同时说明标注是单人完成、无 IAA，融合参数也是在同卷上选的——这两条是这套数字的硬伤。
第三条：挑选规则已按 SLR 三层结构写进 `goldenset/_SELECTION.md`（纳入 / 排除 / 10 项 QA 阈值 8），
并给出"只复核边界集 47 篇"的 IAA 协议——规则有据可依了，kappa 还没算。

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

- **planner**：主题 → 4 个互不依赖的子问题（在线走 LLM，离线走模板）。
- **reader**：每个子问题独立检索、论文级去重、抽 claim，**每条 claim 必须挂 evidence**。
- **synthesizer**：claim 合并去重 + 正负极性判断；同一子问题下结论矛盾就记成 conflict，并列呈现。
- **writer**：按子问题分节成文，引用标记原样保留。
- **reviewer**：三查——引用是否指向真实 chunk、每个子问题是否 ≥2 条证据、存在冲突是否写了。
- **A2A**：`review_agent/a2a_server.py` 起 5 个角色服务（planner / reader / synthesizer / writer / reviewer），
  `GET /.well-known/agent.json` 给卡片、`POST /` 收 JSON-RPC 2.0 `message/send`；
  `scripts/run_a2a.py` 先发现卡片再逐段调用，超时 180s、重试 2 次，失败按阶段降级并写 `data/runs/*.json`。
  只实现同步任务与卡片发现，没有 streaming / pushNotifications / `tasks/get`。

## 快速开始（不联网、不装模型）

```powershell
cd review-agent
python scripts/demo_offline.py          # 合成语料 → demo 索引 → 检索对比 → 流水线 → 报告（不碰生产索引）
python -m unittest tests.test_pipeline   # 全套 32 个单测（python -m unittest discover -s tests -q）
python -m review_agent.mcp_server        # MCP server，读 data/index/local（真实语料）
python scripts/run_a2a.py --topic "LLM-based vulnerability detection"   # 五服务端到端
python scripts/selection_score.py        # 挑选打分 + 语料内被引入度 → data/outputs/selection_report.md
python scripts/kappa.py --sheet ./filled.csv   # 边界集双人复核的一致性（κ 退化时会明说"不适用"）
python scripts/ablation.py --mode collapse     # 消融：片段级/去重/论文级融合三档对比（17 秒）
python scripts/ablation.py --mode rerank --facets 6    # 消融：精排 on/off（约 22 分钟）
python scripts/ablation.py --mode review --facets 10   # 消融：去掉审稿回环，需 RA_LLM_*
python -m app.server 8000                # 浏览器演示 http://127.0.0.1:8000
```

正式语料（已验证跑过一遍）：

```powershell
python scripts/scaffold_goldenset.py          # 20 主题候选（默认 --source corpus，从已有语料挑）
python scripts/build_corpus.py --max 400 --openalex --sort submittedDate
python scripts/build_corpus.py --max 500 --append --openalex --queries "topic1" "topic2" ...   # 按主题扩
python scripts/fetch_pdfs.py --limit 250      # 断点续传：已下的 PDF 复用，只睡新下载的
python scripts/build_index.py --rebuild       # 每次从 papers.jsonl 现切，全文一改就生效
python scripts/corpus_report.py               # 语料体检：覆盖不够会在报告里打 ❌
```

goldenset 现状：20 主题 × 12 候选（240 篇），**全部已映射到语料内 `paper_id`**，`must_cite` 仍为空。
必须人工勾选并把 `status` 改成 `frozen` 才能跑评测——机器挑的"必须引"等于自己给自己出题。
`eval_goldenset.py` 在全部 draft 时会直接退出、不产出数字，避免把 0 当成指标。

候选池为什么从语料里挑而不是从 OpenAlex 全网挑：全网挑的第一版只映射上 52/240（22%），
因为语料里没有的论文永远召不回，`must_cite` 填了也是死指标。

## 目录

```
config.py                  全部配置走环境变量
review_agent/
  arxiv.py openalex.py nvd.py   采集（Atom 解析 / 倒排摘要还原 / CVE 2.0）
  pdf.py                        pypdf 抽文本，识别扫描版
  dedupe.py                     arxiv_id / doi / 标题 三键合并
  chunk.py                      章节识别 → 句子边界滑窗，chunk_id = paper#section#i
  embed.py                      HashingEmbedder（零依赖）| BgeEmbedder（懒加载）
  store.py                      LocalStore（numpy+jsonl）| MilvusStore（HNSW）
  retrieval.py                  BM25(Okapi) + dense + RRF + 论文级 BM25 融合 + CrossEncoder 重排
  llm.py                        OpenAI 兼容客户端 + MockLLM
  pipeline.py                   六阶段编排 + trace + 审稿回环
  metrics.py                    Recall@k / MRR / 引用核验 / 覆盖度
  mcp_server.py                 MCP stdio server
  a2a_card.py                   5 张 agent card
app/server.py                 SSE 演示（标准库，无 fastapi 也能跑）
scripts/                      build_corpus / fetch_pdfs / build_index / demo_offline / eval_goldenset / scaffold_goldenset
goldenset/                    20 主题：T01–T20.json（候选池）+ REVIEW.md（勾选清单）+ _SPEC.md（冻结纪律）
tests/                        unittest，无网络
```

## 八个设计决策（面试就讲这些）

1. **chunk_id 就是引用单元**：`paper_id#section#index`，引用核验变成集合查询，不需要模糊匹配文本。断句用标点边界而不是定长切，否则一句话被劈开、引用就核验不过。
2. **混合检索用 RRF 而不是加权求和**：BM25 分数量纲和余弦完全不同，加权要调归一化参数，RRF 只吃排名，跨语料稳定。
3. **去重放在建索引之前**：先 dedupe 再 chunk，避免同一篇论文的近似重复贡献多份证据，把召回率虚抬上去（这正是 PrimeVul 类数据集的经典坑）。
4. **审稿是可执行的门槛，不是话术**：reviewer 输出 `issues[]`，有 `invalid_citation` 或 `thin_coverage` 就打回重跑；两轮不过就在正文标注"证据不足"。**宁可降级也不编。**
5. **核心链路零第三方依赖**：BM25 自写、LocalStore 用 numpy、embedder 有哈希兜底。目的是换机器/断网也能复现，评审不会因为装不上环境就否掉。
6. **MockLLM 是一等公民**：没有 key 时自动降级，输出仍带引用标记，所以引用核验、评测、CI 全都能离线跑。
7. **模型只做 OpenAI 兼容一种协议**：DeepSeek / Qwen / 本地 vLLM 换 base_url 即可，不写四套 SDK。
8. **评测口径先冻结再跑**：`goldenset/_SPEC.md` 明确禁止"跑分低就补 must_cite"。20 主题里 5 个 holdout，调参时不许看。

## 指标口径（当前 vs 目标）

| 指标 | 定义 | 目标 | 当前 |
|---|---|---|---|
| Recall@20 | 关键论文进前 20 的比例（按 facet 算） | ≥0.80 | **0.591**（55 个 facet 全冻结；hybrid + 论文级 BM25 融合）。同套检索不叠融合 0.527，sparse 0.418→0.491、dense 0.455→0.545 |
| 引用核验通过率 | 引用 chunk_id 在库内且语义支持该结论 | ≥95% | **存在性 1.000**（DeepSeek 真实模型，55 facet 全量，按整库判；55/55 草稿都挂了引用）。准确率未测 |
| 引用准确率 | 人工抽检 100 条，结论与原文一致的比例 | ≥0.85 | 未测 |
| 冲突检出 | 人工构造的 10 组矛盾结论被并列呈现的比例 | ≥0.7 | 未测（极性靠词规则，偏保守） |
| 去重有效率 | 合并后人工抽检无误合并比例 | ≥0.98 | 未测（语料 dedupe_rate 23%，未抽检） |
| P95 端到端 | 单主题从检索到成文 | ≤8 min | 未测（MockLLM <1s，接真模型后测） |
| 结果级去重收益 | 片段级 top-20 vs 按论文聚合 | — | **+0.1364**（0.3909→0.5273）；平均 7.13/20 个槽位被同一篇论文的相邻片段占掉 |
| 精排增益 | 40 候选 cross-encoder 重排 | 正 | **−0.25**（6 facet，无一提升，218 s/facet）→ 默认关闭 |
| 审稿器触发率 | 首轮草稿命中三类规则的比例 | — | **0/10**（DeepSeek 真实模型）→ 定位为回归守卫，不产生指标 |

## 可直接引用的结论（能写 / 不能写）

**能写**（都是本仓库里跑通过的东西）：

> 多 Agent 漏洞研究综述系统｜独立开发
> - 设计 planner→reader→synthesizer→writer→reviewer 五角色编排，reader 按子问题并行，审稿不通过自动回炉两轮，证据不足时降级标注而非编造
> - 自建 1117 篇 / 43887 片段语料（arXiv + OpenAlex 三键去重，全文抽取 711 篇、有源 100% 抽全），检索层自实现 BM25F 标题加成 + bge 向量召回 + RRF 融合，抽象 LocalStore/Milvus 双后端
> - 以 `paper#section#i` 为引用单元做逐条核验，把"引用是否真实存在"变成可执行断言；接 DeepSeek 真实模型跑通 55 个 facet 全量，引用核验通过率 **1.000**（引用的 chunk_id 全部命中整库，55/55 草稿都挂引用），约一半引用落在本次 top-20 窗口内
> - 靠这轮真实跑批修掉两个系统性失败模式：16.4% 的草稿整篇不挂引用（审稿器只查"引用对不对"、不查"有没有引用"）、冲突结论被写作阶段丢弃（MockLLM 分支有、真实模型分支没有），修后均归零
> - 自建 55 个 facet / 110 条 must 的评测集（20 主题 × 子问题），hybrid + 论文级 BM25 融合检索 **Recall@20 0.591 / Recall@10 0.391 / MRR 0.293**，相对稀疏单路 0.418、稠密单路 0.455
> - 定位到"评测粒度错配"：片段级排序回答"这 300 词像不像问题"，评测问"这篇该不该出现"，摘要被切碎后整篇对题的论文被压到 22–85 名；补一层论文级 BM25（title+abstract）做 RRF，@20 +0.064，不增延迟、不调权重
> - 把"为什么选这篇 must"从主观判断变成可复核判据：按 SLR 三层结构写纳入/排除/10 项 QA（阈值 8/10），并用**语料内被引入度**（他人全文引用其 arXiv/DOI 的次数）做代表性代理——must 0.80 vs 非 must 0.20、AUC 0.631，据此把需双人复核的边界样本从 110 条收敛到 47 条（43%）
> - 做过 11 组消融并给出负结果解释：三档对照证明**主结果里 0.20 的 @20 增益有一多半（+0.1364）只是把 20 个位置分给 20 篇论文**——片段级 top-20 平均被同一篇论文的相邻片段吃掉 7.13 个槽位；靠"两档指标完全相同"定位到融合层把候选集静默截断在 50 片段的 bug（修复后 top-10 +0.036）；`title_boost` 三档零差异，查代码确认加成加在同一集合上、只改绝对分不改次序；6 个正常 facet 上精排 @20 **−0.25** 且无一提升，逐条诊断出"判的是 300 词窗口而不是论文"+600 字符截断+分数离群三处失配；换 embedder、拆多查询、加深召回池均无量级收益
> - 把五个阶段拆成 5 个 A2A 服务（Agent Card 发现 + JSON-RPC `message/send`），编排端带超时/重试/按阶段降级，单主题端到端 27.3s、trace 落盘；另暴露 MCP stdio server（3 工具）可被 Cursor 直接挂载，SSE 逐阶段流式演示

**不能写**：把 0.591 说成"跟 GPT-4 级系统比"或"业内领先"——语料只有 1117 篇、标注只有一个人做、没有第二标注员一致性检验；而且融合层的开关与深度是在这 55 个 facet 上选的，属于同卷调参，真实增益按 +0.03~+0.06 说更稳。
"有挑选规则"能写，"规则经双人验证"不能写——`_SELECTION.md` 是事后整理，kappa 还没算；被引入度 AUC 0.631 只能当"边界信号"，写成"按被引量筛出 must"就是造假。
也不能把引用通过率 1.000 说成"模型从不出错"——它只证明"没编不存在的 chunk_id"；引用**准确率**（结论是否被原文支持）没测。
能说的是"自建 55 个 facet 的评测集上，混合检索 Recall@20 0.591，相对单路 +0.05~+0.17"。

**面试时主动讲这 11 条负结果**（比报一个漂亮数字可信）：

1. 换模型没用："我以为 embedding 弱，换了 bge、加了 cross-encoder、又拆成 55 个子问题做多查询，
   主题级 Recall@20 只从 0.14 挪到 0.17。把关键论文的真实排名挖到 3000 深才发现它们在 21–316 名——
   同一类目下 180+ 篇同质论文抢 20 个位置，这不是模型问题，是评测单位没设计对。"
2. 指标一模一样就是 bug："chunk_pool 从 2000 加到 6000，四个指标一位小数都不差。我没当成'饱和'放过，
   而是去读代码，发现融合层 `pool = pool or RERANK_TOP_N` 把 k 静默截到 50，所谓'加深召回'一直是空转。
   修复后 top-10 召回 +0.036。这条经验写进了我的评测习惯：**先怀疑管道，再怀疑模型**。"
3. 别拿错答案对卷子："silver 集的 must 是我用启发式预填的，分数里被引数权重最大，
   于是 LexGLUE（法律基准，899 引）进了 4 个漏洞数据集 facet，APR 论文进了 3 个补丁识别 facet。
   我拿真正对题的论文去问同一批 query，它们排第 1–28 名——所以 0.29 反映的不是检索能力，
   而是标注跑题。这条让我把评测集的人工确认排到了所有调参前面。"
4. 零差异的参数往往是空转的："`title_boost` 取 6/10/14，55 个 facet 的三项指标一位小数都不差。
   读代码才看清：加成是给'标题覆盖全部查询词'的整个集合加同一个常数，只抬绝对分、不改相对次序，
   这个旋钮在当前实现里根本拧不动。要么改成按覆盖比例加权，要么删掉——留着会让人以为它有效。
   后来真正起作用的是换了**粒度**（论文级 BM25），不是调参数。"
5. 精排是最后才该动的杠杆："剩下 11 个召不回的 facet，我用 bge-reranker 对 40 篇候选精排，
   @20 只从 0 到 0.182，救回 4 条 must、7 个 facet 仍是 0，花了 33 分钟；
   按全量推算收益 +0.03、成本 2.7 小时。而改一次评测粒度（论文级融合）是 0 成本 +0.064。
   这让我把'先改表示和粒度，再改排序器'变成了默认顺序。"
6. 扩查询会越扩越窄："伪相关反馈扩 6/8/12 个词，@20 从 0.591 掉到 0.518/0.500/0.509；
   把 8 个 facet 里的中文子路线标签翻成英文，@20 掉到 0.555。方向是反的——短查询更宽，
   加词只会把查询钉死在我以为的那个说法上。真正的修法是重写查询规格，而不是在检索端加料。"
7. 引用核验的"通过率"算错过一次："最初把 valid 定义成本次检索的 top-20 片段，
   于是 35% 真实存在的引用被判成编造，通过率被压到 0.65。存在性必须按整库判，
   '是否支持结论'才是要人判的那一层。指标定义写错，比模型错更致命。"
8. 接真实模型才暴露的两种"静默失败"："DeepSeek 全量跑完，55 个 facet 里 9 个整篇没挂一个引用——
   审稿器只检查'引用对不对'，不检查'有没有引用'，这种稿子直接过审；另有 52 个被判审稿未通过，
   全是'冲突结论没呈现'，因为 MockLLM 分支会自己补冲突小节，真实模型分支的 prompt 里根本没写。
   两处都在系统侧修掉（writer 硬性要求 + 新增 `no_citations` 问题类型 + 冲突显式进 prompt），
   复跑后都归零。经验：离线 mock 跑通不代表真模型跑通，约束必须写进 prompt 与审稿器两处。"
9. "评测集的挑选规则我坦诚说是事后整理的：goldenset 冻结时我没写标准，所以后来补了一份纳入/排除/10 项 QA 的表，
   再用'语料内被引量'给代表性做了个可算的代理——must 0.80、非 must 0.20，AUC 0.631。
   我没拿它当筛选器，只拿它把需要第二个人复核的范围从 110 条压到 47 条，kappa 还没算，所以报告里我仍然写'单人标注'。
   这段的真正结论是：规则写得再细，只要没有第二个人跑一遍，它就是声明不是证据。"
10. "最值钱的那一刀不在模型里：我把'按论文去重'关掉重跑，@20 从 0.5273 掉到 0.3909——**−0.1364**。
    查下去发现片段级 top-20 平均只覆盖 12.87 篇不同论文，**7.13 个位置被同一篇论文的相邻片段占掉**，
    55 个 facet 里 51 个都有这种占位。所以主结果那 0.20 的增益有一多半根本不是'更强的检索'，
    是'把 20 个位置分给 20 篇论文'。这条改变了我做实验的顺序：先确认度量单位，再去看模型。
    算法上它零成本、零延迟——比任何精排都便宜。"
11. "审稿器其实没在干活：我把 review 回环整个关掉，用 DeepSeek 跑 10 个 facet 的首轮草稿，
    结果是 0 篇无引用、0 条无效引用、0 处冲突漏写，三类规则一次都没触发，产物跟'有 reviewer'逐字相同。
    也就是说 v1→v3 那个通过率从 0.977 到 1.000 的改善，功劳在 writer prompt 的两条硬约束上，不在审稿回环。
    我没把 reviewer 删掉，而是把它重新定位成**回归守卫**——纯规则、零 LLM 调用，
    买的是'以后改 prompt 或换模型时退化能被发现'，它买不到分数。加一个模块不等于加一个指标，这个区分得自己说清楚。"

**面试时主动讲这三个负结果**（比报一个漂亮数字可信）：

## 路线（对齐《Agent 岗能力补齐计划》第 7 节）

- **W1**：语料 300 篇 + 全文补全 + 本地索引；20 主题标注冻结；跑出第一版 Recall@20。
- **W2**：切 Milvus + 上 bge（本机走 `fastembed:BAAI/bge-small-en-v1.5`，有 GPU 再换 bge-m3）+ reranker，
  出 baseline / hybrid / hybrid+rerank 对比表（**已完成第一版**：`data/outputs/w2_retrieval.md`，五配置 0.13–0.18，
  结论是"改评测单位比换模型重要"）；接 NVD 数据做 CWE 维度切片。
- **W3**：把五个阶段拆成真实 A2A 服务（各自 `/.well-known/agent.json`），加超时、重试、降级；trace 落 `data/runs/*.json`。
  **已完成**：`a2a_server.py` + `scripts/run_a2a.py`，单主题端到端 27.3s，`data/runs/a2a_demo.json`。
- **W4**：评测扩到 20 主题 + holdout，做 3 组消融（去 dedupe / 去 rerank / 去 reviewer），写 2 页技术报告；接一个前端。
  **部分完成**：引用存在性核验已在 55 facet 上跑通，并把口径从"top-20 内"改成"整库内"；
  真实模型的核验率还缺 key，3 组消融未做。

## 面试会被追问的 10 个问题

1. **为什么不是一个大 prompt 直接写综述？** 单 prompt 无法保证"每条结论都有出处"，也没法定位是哪一步错了；拆成角色后每步有明确产物和断言。
2. **引用核验怎么防模型瞎编 chunk_id？** 生成后正则抽引用，逐个查库；不在库里直接判 invalid 并回炉。模型没见过 chunk_id 表，编不出来合法的。
3. **RRF 的 k 取 60 有依据吗？** 经验值（原论文 60），偏大时排名差异被压平，偏小时头部两路独占；我们的语料规模下 60 起，W2 做 20/60/100 对比。
4. **为什么 chunk 不是固定 512 token？** 学术论文段落边界强，按章节切能保住语义完整性；固定长度会把 Related Work 和 Method 混一块，检索时互相污染。
5. **去重会不会误合并？** 三键里标题要求归一化后长度 >12 才作为键，短标题不参与；误合并靠 `dedupe_rate` 抽检，目标 ≥0.98 无误合并。
6. **reader 并行有什么坑？** 共享 embedder 的线程安全（numpy 只读没问题）、API 限流（要信号量）、以及某个子问题失败不能拖垮全局（异常要收敛成空 claims + 标记）。
7. **怎么知道综述写得好不好？** 分两层：可自动的（引用有效率、覆盖度、冲突检出）和必须人工的（引用准确率、结论是否被原文支持）。自动指标只当筛子。
8. **成本怎么控？** 单主题 4 子问题 × 6 篇 ≈ 24 次精读 + 1 次写作，用 deepseek-chat 单主题约 0.05–0.1 元；20 主题评测一次 2 元以内。
9. **Milvus 和 LocalStore 怎么做到同接口？** 都只暴露 `build / load / search(vec, k)`，上层 Retriever 只依赖 `records` 列表做 BM25，换后端不用改检索逻辑。
10. **这套东西迁移到别的领域要改什么？** 只换 `DEFAULT_QUERIES`、goldenset 和 chunk 的章节词表；编排、检索、核验、评测全部复用——这也是它比"论文助手"更值钱的地方。

## 已知限制

- **检索质量是当前最大短板**：`data/outputs/w2_retrieval.md` 记了完整实验——BM25 / dense / hybrid / +rerank / 多查询
  五种配置在真实语料上的 Recall@20 全落在 0.13–0.18，关键论文的论文级排名是 21–316。
  根因不是模型：同一类目下有 180+ 篇同质论文抢 20 个位置，且 must 集未冻结、候选池含噪声。
  **换 bge-m3 之前先把标注单位改成子问题，否则换什么模型都是这个数。**
- 本机（23GB 内存、无独显、commit 常年 80/82GB）跑不了 torch 版 bge，用 fastembed int8 替代，37 分钟建 43887 片段（32 分钟 / 36668 片段）。
- 只做了 CVE/论文文本，未做代码级证据（补丁 diff 级引用留给 W2 之后）。
- 冲突检测靠极性词规则，召回有限；W3 换 LLM judge 前不要对外声称冲突检出率。
- `LocalStore` 全量内存 + 暴力内积：43887 片段加载 5s、单次混合检索 0.1s；10 万片段以上必须上 Milvus。
- 406 篇 ACM/Elsevier 论文只有摘要（非 OA，无合法 PDF 源），摘要级片段做不了引用准确率抽检。
- 单机单进程，无鉴权无配额；`app/server.py` 是演示用，别直接暴露公网。
