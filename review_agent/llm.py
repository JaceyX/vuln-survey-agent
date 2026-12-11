"""LLM 客户端：OpenAI 兼容协议，一个函数覆盖 DeepSeek / Qwen / vLLM 本地。

关键设计：没有 API key 时自动落到 MockLLM，保证离线也能跑通整条流水线与单测。
Mock 输出里强制带引用标记，方便测引用核验逻辑。
"""
from __future__ import annotations

import hashlib
import json
import re

import requests

import config


def is_online() -> bool:
    return bool(config.LLM_BASE_URL and config.LLM_MODEL)


def _mock_answer(prompt: str, context: list[dict]) -> str:
    """确定性假回答：从 context 里挑前两条，按固定句式吐出并挂引用。"""
    picks = context[:2] or [{"chunk_id": "paper:unknown#abstract#0", "text": "no evidence"}]
    lines = ["根据检索到的证据："]
    for item in picks:
        snippet = re.sub(r"\s+", " ", item.get("text", ""))[:180]
        lines.append(f"- {snippet} [{item['chunk_id']}]")
    lines.append("综合来看，该方向仍缺少统一评测口径，需结合具体数据集判断。")
    return "\n".join(lines)


def chat(messages: list[dict], context: list[dict] | None = None, temperature: float = 0.2) -> dict:
    """返回 {text, tokens, model, mock}。tokens 为粗略估算，用于成本核算。"""
    context = context or []
    if not is_online():
        text = _mock_answer(messages[-1].get("content", ""), context)
        tokens = sum(len(m.get("content", "")) for m in messages) // 4
        return {"text": text, "tokens": tokens, "model": "mock", "mock": True}

    resp = requests.post(
        config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
        headers={"Authorization": f"Bearer {config.LLM_API_KEY}", "Content-Type": "application/json"},
        json={"model": config.LLM_MODEL, "messages": messages, "temperature": temperature},
        timeout=config.LLM_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    text = data["choices"][0]["message"]["content"]
    usage = data.get("usage") or {}
    return {
        "text": text,
        "tokens": int(usage.get("total_tokens") or (len(text) // 4)),
        "model": config.LLM_MODEL,
        "mock": False,
    }


def as_json(text: str, default: dict | None = None) -> dict:
    """从模型输出里抠 JSON：模型常带 ```json 围栏或前后废话。"""
    if default is None:
        default = {}
    fenced = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.S)
    candidate = fenced.group(1) if fenced else None
    if not candidate:
        brace = re.search(r"(\{.*\}|\[.*\])", text, re.S)
        candidate = brace.group(1) if brace else None
    if not candidate:
        return default
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        return default


def fingerprint(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
