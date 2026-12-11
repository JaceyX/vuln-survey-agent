# goldenset 标注规范

评测能不能信，全看这里的标注纪律。**先冻结标注，再跑模型**。

## 目录约定

```
goldenset/
  T01.json ... T20.json      正式主题（每主题一个人工确认的关键论文集）
  demo/T01.json, T02.json    合成语料上的冒烟样例，只验证脚本能跑
```

## 单条主题的字段

```json
{
  "topic_id": "T03",
  "name": "graph neural network vulnerability detection code property graph",
  "note": "CPG/GNN/图表示",
  "status": "draft",
  "must_cite": [],
  "facets": [
    {
      "facet_id": "T03-F0",
      "route": "主题主干",
      "query": "graph neural network vulnerability detection code property graph",
      "must_cite": [],
      "suggested": [{"paper_id": "doi:...", "title": "...", "year": 2022, "cited_by_count": 106}]
    }
  ],
  "candidates": [ ... ]
}
```

- `facets`：**评测的真正单位**。一个主题拆 2–4 个子问题，`F0` 是主题主干（query = 主题名），其余按路线拆（RAG / 图表示 / 微调 / agent / 基准 / 二进制 / 静态分析 / 模糊测试 / 补丁 / 定位 / PoC / 风险评分）。
- `facets[i].must_cite`：**这个子问题上漏了就算失败的 2–4 篇**，只能从该 facet 的 `suggested` 里挑，也可以从 `candidates` 里补。
- `query`：facet 的子查询串，可直接用，也可以改写成更贴合该路线的英文短语——但**冻结后不许再改**。
- 顶层 `must_cite` 保留作兼容，冻结时可以留空；评测读 `facets`。

### 为什么拆 facet

一个类目名在 1000 篇语料里能命中 180+ 篇同质论文，单查询的 top20 会被"最新最像"的一批占满，
Recall@20 被结构性地锁在 0.1–0.2（`data/outputs/w2_retrieval.md` 五配置实测 0.13–0.18）。
拆到子问题后每个 facet 只需 2–4 篇 must，指标才有分辨力。

注意：拆 facet 本身只带来 +0.02 的 Recall（`data/outputs/facet_ablation.md`，55 个 facet 实测 0.148→0.170），
因为多数主题名里已经含了路线词，子查询没带来新信息。**真正提升要靠人工 must 集 + 候选清洗 + 语料扩容。**

## 标注流程（每主题 30 分钟）

1. `python scripts/scaffold_facets.py` 生成 facet 骨架与候选分组，打开 `goldenset/REVIEW.md`。
2. 人工筛：近五年、任务对得上、有实验。每个 facet 勾 2–4 篇填进 `facets[i].must_cite`。
   拿不准的整个 facet 留空——**空 facet 会被评测跳过，比乱填好**。
3. 20 个主题全部勾完，把 `status` 改成 `frozen` 并加 `frozen_at`——之后不许因为跑分低而改。
4. 跑 `python scripts/eval_goldenset.py --topics goldenset`，输出正式 Recall / MRR。
5. 20 个主题里留 5 个做 holdout，调参时不准看。

## 反作弊三条

- 不许把检索结果里出现的论文直接补进 `must_cite`（那是循环论证）。
- 不许只留"容易召回的论文"；至少 2 篇是被引不高但方法关键的。
- 报告里必须写清主题数、facet 数、每个 facet 平均 must 篇数、标注日期。
