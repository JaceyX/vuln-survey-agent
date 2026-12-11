"""A2A Agent Card：把每个阶段的 Agent 描述成可被发现的服务。

W3 接真协议时，card 直接由各服务在 /.well-known/agent.json 暴露；
现在先落成 JSON 文件，便于画架构图和写 README。
"""
from __future__ import annotations

import json
from pathlib import Path

import config

AGENTS = [
    {
        "name": "planner",
        "description": "把综述主题拆成互不依赖的检索子问题",
        "skills": [{"id": "decompose", "description": "topic -> 3-5 sub questions"}],
        "url": "http://localhost:10001",
    },
    {
        "name": "reader",
        "description": "按子问题并行精读论文片段，输出带 evidence 的 claims",
        "skills": [{"id": "extract_claims", "description": "chunks -> claims with citations"}],
        "url": "http://localhost:10002",
    },
    {
        "name": "synthesizer",
        "description": "合并证据、去重、标记冲突",
        "skills": [{"id": "merge_evidence", "description": "claims -> grouped claims + conflicts"}],
        "url": "http://localhost:10003",
    },
    {
        "name": "writer",
        "description": "按子问题成文，强制保留引用标记",
        "skills": [{"id": "draft_review", "description": "claims -> markdown review"}],
        "url": "http://localhost:10004",
    },
    {
        "name": "reviewer",
        "description": "检查引用有效性与覆盖度，未过则退回",
        "skills": [{"id": "audit", "description": "draft -> issues[]"}],
        "url": "http://localhost:10005",
    },
]


def card_for(agent: dict) -> dict:
    return {
        "schemaVersion": "0.2.0",
        "name": f"vuln-review-{agent['name']}",
        "description": agent["description"],
        "url": agent["url"],
        "version": "0.1.0",
        "capabilities": {"streaming": True, "pushNotifications": False},
        "defaultInputModes": ["text/plain", "application/json"],
        "defaultOutputModes": ["text/plain", "application/json"],
        "skills": agent["skills"],
    }


def write_all(dest: str | Path | None = None) -> list[Path]:
    dest = Path(dest or config.ROOT / "a2a_cards")
    dest.mkdir(parents=True, exist_ok=True)
    paths = []
    for agent in AGENTS:
        path = dest / f"{agent['name']}.json"
        path.write_text(json.dumps(card_for(agent), ensure_ascii=False, indent=2), encoding="utf-8")
        paths.append(path)
    return paths


if __name__ == "__main__":
    for p in write_all():
        print(p)
