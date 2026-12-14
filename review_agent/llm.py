"""LLM 客户端：OpenAI 兼容协议，一个函数覆盖 DeepSeek / Qwen / vLLM 本地。

关键设计：没有 API key 时自动落到 MockLLM，保证离线也能跑通整条流水线与单测。
Mock 输出里强制带引用标记，方便测引用核验逻辑。
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import threading
import time

import requests

import config

_RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}

# 用量台账：并发 reader 共用一个进程，所以必须带锁；按"一轮 run"为单位 reset/snapshot，
# 这样"一个主题花多少 token、多少钱"是实测值而不是估的字符数。
_LOCK = threading.Lock()
_USAGE = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}


def usage_reset() -> None:
    with _LOCK:
        _USAGE.update({"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})


def usage() -> dict:
    with _LOCK:
        snap = dict(_USAGE)
    snap["total_tokens"] = snap["prompt_tokens"] + snap["completion_tokens"]
    return snap


def _record(prompt_tokens: int, completion_tokens: int) -> None:
    with _LOCK:
        _USAGE["calls"] += 1
        _USAGE["prompt_tokens"] += prompt_tokens
        _USAGE["completion_tokens"] += completion_tokens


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


def _post_with_retry(url: str, headers: dict, payload: dict) -> requests.Response:
    """限流和 5xx 一律退避重试：4 路并发跑 55 个 facet 时，429 本来就会零星出现，
    早先一次 429 直接把整个 facet 判成失败，报告里看起来像"模型答不出来"。
    退避时间 1.5s / 3s / 6s，加抖动避免四个线程同时回来再撞一次。"""
    retries = max(1, config.LLM_RETRIES)
    last: Exception | None = None
    for attempt in range(retries):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=config.LLM_TIMEOUT)
        except requests.RequestException as exc:  # 连接超时/重置：可重试
            last = exc
        else:
            if resp.status_code in _RETRY_STATUS:
                last = requests.HTTPError(f"HTTP {resp.status_code}", response=resp)
            elif resp.status_code >= 400:
                # 401/400 这类重试也没用，直接抛，别浪费三次配额
                raise RuntimeError(f"LLM 返回 {resp.status_code}：{resp.text[:200]}")
            else:
                return resp
        if attempt == retries - 1:
            break
        time.sleep(config.LLM_BACKOFF * (2 ** attempt) + random.uniform(0, 0.4))
    raise RuntimeError(f"LLM 调用失败（重试 {retries} 次）：{last}") from last


def chat(messages: list[dict], context: list[dict] | None = None, temperature: float = 0.2) -> dict:
    """返回 {text, tokens, model, mock}。tokens 为粗略估算，用于成本核算。"""
    context = context or []
    if not is_online():
        text = _mock_answer(messages[-1].get("content", ""), context)
        tokens = sum(len(m.get("content", "")) for m in messages) // 4
        return {"text": text, "tokens": tokens, "model": "mock", "mock": True}

    resp = _post_with_retry(
        config.LLM_BASE_URL.rstrip("/") + "/chat/completions",
        {"Authorization": f"Bearer {config.LLM_API_KEY}", "Content-Type": "application/json"},
        {"model": config.LLM_MODEL, "messages": messages, "temperature": temperature},
    )
    data = resp.json()
    text = data["choices"][0]["message"]["content"]
    usage_obj = data.get("usage") or {}
    prompt_tokens = int(usage_obj.get("prompt_tokens") or 0)
    completion_tokens = int(usage_obj.get("completion_tokens") or 0)
    _record(prompt_tokens, completion_tokens)
    return {
        "text": text,
        "tokens": int(usage_obj.get("total_tokens") or (len(text) // 4)),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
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
