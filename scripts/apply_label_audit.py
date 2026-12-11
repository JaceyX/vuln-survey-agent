"""把 LABEL_AUDIT.md 里的 10 处替换落进 goldenset/，并把这 10 个 facet 标成 frozen。

    python scripts/apply_label_audit.py

只在人工（或用户明确授权）确认后跑。脚本做的事：
1. 按 REPLACE 表改写 facet.must_cite；
2. 给这些 facet 加 status="frozen" 与 note；
3. 重写 goldenset/REVIEW.md（frozen / draft 分开标）；
4. 产出 goldenset/frozen_facets.txt，供 eval_goldenset.py --facets 使用。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from scripts.scaffold_facets import render_review

# facet_id -> (新的 must_cite, 备注)
REPLACE = {
    "T02-F0": (["doi:10.1145/3607199.3607242", "doi:10.48550/arxiv.2502.06215"],
               "去 LexGLUE（法律基准）；换 LessLeak-Bench（数据泄漏，检索名次 14）"),
    "T02-F5": (["doi:10.1145/3607199.3607242", "doi:10.1109/icse48619.2023.00022"],
               "去 LexGLUE；换 Data Quality for Software Vulnerability Datasets（名次 28）"),
    "T16-F0": (["doi:10.1109/icse48619.2023.00022", "doi:10.1145/3607199.3607242"],
               "去 LexGLUE；换 Data Quality for SV Datasets + DiverseVul"),
    "T16-F5": (["doi:10.1109/icse48619.2023.00022", "doi:10.48550/arxiv.2502.06215"],
               "去 LexGLUE；换 Data Quality + LessLeak-Bench"),
    "T10-F0": (["arxiv:2208.14530", "arxiv:2303.14895"],
               "去 ThinkRepair/FuzzLLM（都不是定向模糊测试）；换 MC²（名次 8）+ Stepwise Constraint Focusing（14）"),
    "T11-F0": (["doi:10.1145/3510003.3510219", "arxiv:2506.05022"],
               "去 AgentLeak（隐私泄漏）；留 MVD，换 Tech-ASan（内存安全 sanitizer，名次 3）"),
    "T18-F9": (["arxiv:2508.01371", "arxiv:2505.01065"],
               "原 must 全是 APR，与 automated exploit generation 不符；换 Prompt to Pwn（名次 4）+ Evaluating LLMs for AEG（1）"),
    "T20-F0": (["arxiv:2312.01241", "doi:10.1109/tse.2023.3332732"],
               "去两篇高被引 APR；换 Silent Security Patches（名次 3）+ PatchDiscovery（10）"),
    "T20-F9": (["arxiv:2312.01241", "arxiv:2312.07921"],
               "去两篇 APR；换 Silent Security Patches + BinGo（11）"),
    "T08-F2": (["openalex:W7197134613", "arxiv:2612.04546"],
               "去 SpecDetect4ML（ML 代码坏味）；换 Hyenas（仓级漏洞发现，待你复核）"),
    # ---- 第二批：T01 / T05 / T09（2026-12-09，按"对题 + 领域重要性"挑，未参考检索名次）----
    "T01-F0": (["doi:10.1145/3797277", "doi:10.1109/access.2025.3546700"],
               "主题主干：vul-rag（LLM+知识级 RAG）+ Finetuning LLMs for VD；未选 LineVD/Dataflow（非 LLM）"),
    "T01-F2": (["doi:10.48550/arxiv.2507.16585", "doi:10.1145/3524842.3527949"],
               "代码图分支：LLMxCPG（CPG 引导 LLM）+ LineVD（图神经网络代表）"),
    "T05-F0": (["doi:10.1109/tse.2023.3329667", "doi:10.1145/3611643.3613078"],
               "主题主干：误报抑制综述（TSE 2023）+ 用 LLM 辅助静态分析（ICSE 2023）"),
    "T05-F7": (["doi:10.1145/3510003.3510153", "doi:10.1145/3597503.3623321"],
               "告警降噪：Learning to reduce FPs in analytic bug detectors + FuzzSlice（函数级剪枝）"),
    "T05-F5": (["doi:10.1109/icse-seip52600.2021.00020", "doi:10.1007/978-3-031-98208-8_15"],
               "基准与数据集：D2A（差分分析造数据集）+ CASTLE（静态分析器/LLM 的 CWE 基准）"),
    "T09-F0": (["arxiv:2406.04517", "arxiv:2208.14530"],
               "主题主干：原 suggested 里没有一篇覆盖率引导模糊测试；换 FOX（覆盖率引导随机控制）+ MC²（定向灰盒）"),
    "T09-F8": (["arxiv:2406.04517", "arxiv:2402.12222"],
               "模糊测试分支：FOX + CovRL（覆盖率引导强化学习，JS 引擎）"),
    "T09-F3": (["arxiv:2312.17677", "arxiv:2505.03425"],
               "prompt/微调分支：Prompt Fuzzing for Fuzz Driver Generation + LLM 驱动的定向灰盒模糊测试"),
    # ---- 第三批：T03–T20 剩余 37 个 facet（2026-12-09，按主题相关性挑，不参考检索名次）----
    "T03-F0": (["doi:10.1145/3524842.3527949", "doi:10.1145/3510454.3516865"], "GNN 检测主干：LineVD + ReGVD"),
    "T03-F2": (["doi:10.1145/3510454.3516865", "doi:10.1016/j.infsof.2021.106576"], "图表示分支：ReGVD + BGNN4VD（双向图）"),
    "T04-F0": (["doi:10.14722/ndss.2023.24415", "doi:10.1145/3585386"], "二进制检测主干：VulHawk（跨架构）+ VulANalyzeR（可解释）"),
    "T04-F6": (["doi:10.14722/ndss.2023.24415", "doi:10.48550/arxiv.2505.22010"], "二进制/固件分支：VulHawk + VulBinLLM（去符号二进制）"),
    "T06-F0": (["doi:10.1109/icse48619.2023.00129", "doi:10.1145/3631974"], "APR 主干：LLM 时代 APR + 学习型 APR 综述"),
    "T06-F9": (["doi:10.1145/3540250.3549101", "doi:10.1145/3611643.3616271"], "补丁生成分支：Less training more repairing + Copiloting the Copilots"),
    "T06-F3": (["doi:10.1109/ase56229.2023.00181", "doi:10.1145/3540250.3549101"], "微调/prompt 分支：代码 LLM 微调 APR 实证 + 迁移学习式修复"),
    "T07-F0": (["doi:10.1109/tse.2023.3255177", "doi:10.1145/3505247"], "补丁正确性主干：Invalidator + 上下文感知代码变更嵌入"),
    "T07-F9": (["doi:10.1145/3511096", "doi:10.1145/3551349.3556914"], "补丁分支：失败测试相似度预测 + 描述-变更相关性"),
    "T07-F3": (["doi:10.1109/tse.2024.3354969", "doi:10.48550/arxiv.2303.00202"], "微调/prompt 分支：APPT（微调）+ PatchZero（零样本）"),
    "T08-F0": (["arxiv:2612.04546", "arxiv:2612.11350"], "仓级 agent 主干：Hyenas（仓级协作发现）+ SWE-Fuzz（编码 agent 做 fuzz）；原 suggested 全是跑题论文"),
    "T08-F4": (["arxiv:2510.02389", "arxiv:2610.23109"], "agent 工具使用：Trace-to-Line（OSS 漏洞定位 agent）+ 仓库投毒攻击"),
    "T08-F9": (["doi:10.1145/3691620.3695537", "doi:10.1109/icst69053.2026.00041"], "补丁/修复分支：Solution Design APR + LLM 设计补丁正确性评估"),
    "T10-F8": (["arxiv:2510.23101", "arxiv:2601.22772"], "覆盖率引导分支：Trace-Guided 定向灰盒 + LibAFL-DiFuzz"),
    "T11-F6": (["doi:10.48550/arxiv.2505.22010", "doi:10.23919/wac50355.2021.9559467"], "二进制分支：VulBinLLM + LSTM 二进制漏洞挖掘"),
    "T11-F4": (["doi:10.1109/ibcast71075.2026.11762223", "doi:10.48550/arxiv.2605.05000"], "agent 分支：VulnAgent + Agentic Vulnerability Reasoning on COTS"),
    "T11-F7": (["doi:10.48550/arxiv.2605.04000", "arxiv:2506.05022"], "静态分析分支：Rust 内存安全误报抑制 + Tech-ASan"),
    "T12-F0": (["doi:10.1109/icse48619.2023.00088", "doi:10.1145/3508352.3549369"], "CWE 分类主干：CWE 树细粒度类型预测 + Don't CWEAT It"),
    "T13-F0": (["doi:10.48550/arxiv:2502.01821".replace("arxiv:", "arxiv."), "arxiv:2607.22076"], "复现与 PoC 主干：Agentic Bug Reproduction + PoCEvolve（从补丁生成 PoC）"),
    "T13-F4": (["doi:10.48550/arxiv.2605.05000", "doi:10.1109/ibcast71075.2026.11762223"], "agent 分支：COTS 二进制 agentic 推理 + VulnAgent"),
    "T13-F1": (["doi:10.1145/3797277", "doi:10.1109/access.2026.3676577"], "RAG 分支：vul-rag + RAG 用于漏洞检测的评估"),
    "T14-F0": (["doi:10.1145/3468264.3468597", "doi:10.1109/icse55347.2025.00038"], "定位主干：细粒度解释（LineVul）+ 代码 LLM 能力边界"),
    "T14-F9": (["doi:10.1145/3510003.3510177", "doi:10.1145/3715004"], "补丁/修复分支：DEAR + LLM 混合 APR"),
    "T14-F2": (["doi:10.1007/s10515-023-00379-9", "doi:10.1145/3597503.3623345"], "图分支：bjXnet（CPG 定位）+ 数据流启发式 DL"),
    "T14-F10": (["doi:10.1145/3551349.3560428", "doi:10.1109/tse.2025.3649250"], "切片分支：重入漏洞定位 + 行级定位 LLM 评估"),
    "T15-F0": (["doi:10.1109/tkde.2021.3095196", "doi:10.1109/tps-isa58951.2023.00044"], "合约检测主干：GNN+专家知识 + LLM 驱动的合约漏洞检测"),
    "T15-F3": (["doi:10.1145/3639478.3643065", "doi:10.1109/tps-isa58951.2023.00044"], "prompt 分支：Prompt-Enhanced ChatGPT 检测 + LLM 驱动的合约检测"),
    "T15-F2": (["doi:10.1109/tkde.2021.3095196", "doi:10.1145/3597503.3623345"], "图分支：GNN+专家知识（合约图）+ 数据流启发式 DL（跨域借力，候选池里没有第二篇合约图工作）"),
    "T17-F0": (["doi:10.48550/arxiv.2506.05692", "arxiv:2402.11208"], "主干：SafeGenBench + agent 后门威胁"),
    "T17-F4": (["arxiv:2510.14700", "arxiv:2610.27383"], "agent 分支：Web 漏洞复现 agent 评估 + AgenticVulHunter"),
    "T17-F3": (["arxiv:2506.05739", "arxiv:2610.09264"], "prompt 分支：提示注入防御 + 编码 agent 包幻觉攻击"),
    "T18-F0": (["arxiv:2505.01065", "arxiv:2011.07862"], "AEG 主干：LLM 自动利用生成评估 + 代码复用利用综述；原 suggested 全是 APR 论文"),
    "T19-F0": (["arxiv:2610.13071", "arxiv:2506.01220"], "优先级主干：CAPE 评分引擎 + 漏洞管理链式框架"),
    "T19-F12": (["arxiv:2610.13071", "arxiv:2506.01220"], "优先级与风险评分：CAPE + 链式管理（与主干同源，候选池只有这几篇）"),
    "T19-F2": (["doi:10.1109/icassp49660.2025.10890652", "doi:10.48550/arxiv.2604.22176"], "图分支：VulKiller（CPG）+ FixV2W（知识图谱修 CVE-CWE）"),
    "T19-F5": (["arxiv:2302.14172", "arxiv:2504.10713"], "基准分支：利用预测驱动的优先级数据 + LLM 计算 CVE 严重度"),
    "T20-F6": (["doi:10.1109/tse.2023.3332732", "arxiv:2312.07921"], "二进制/跨架构：PatchDiscovery + BinGo"),
}


def main() -> None:
    root = config.ROOT / "goldenset"
    papers = set()
    for line in (config.CORPUS / "papers.jsonl").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            papers.add(json.loads(line)["paper_id"])
        except json.JSONDecodeError:
            continue

    frozen = []
    for path in sorted(root.glob("T*.json")):
        topic = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for facet in topic.get("facets", []):
            fid = facet["facet_id"]
            if fid not in REPLACE:
                continue
            new_must, note = REPLACE[fid]
            missing = [m for m in new_must if m not in papers]
            if missing:
                print(f"!! {fid} 的候选不在语料里：{missing}，跳过")
                continue
            facet["must_cite"] = new_must
            facet["status"] = "frozen"
            facet["note"] = note
            facet["confirmed_by"] = "用户 2026-12-09 授权按 LABEL_AUDIT 建议替换"
            frozen.append(fid)
            changed = True
        if changed:
            path.write_text(json.dumps(topic, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    topics = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("T*.json"))]
    (root / "REVIEW.md").write_text(render_review(topics), encoding="utf-8")
    (root / "frozen_facets.txt").write_text("\n".join(frozen) + "\n", encoding="utf-8")
    print(f"已改 {len(frozen)} 个 facet：{', '.join(frozen)}")
    print(f"清单重写：{root / 'REVIEW.md'}")
    print(f"frozen 列表：{root / 'frozen_facets.txt'}")


if __name__ == "__main__":
    main()
