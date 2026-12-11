"""最小的 MCP server（stdio 传输），零第三方依赖。

协议要点：JSON-RPC 2.0，每条消息一行，stdout 只写协议消息（日志一律走 stderr）。
暴露三个工具：search_papers / fetch_paper / get_citations。

跑法：
    python -m review_agent.mcp_server
在 Cursor 的 mcp.json 里配置 command=python, args=["-m","review_agent.mcp_server"]。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from review_agent.retrieval import Retriever  # noqa: E402

PROTOCOL = "2024-11-05"
SERVER_INFO = {"name": "vuln-review-literature", "version": "0.1.0"}

TOOLS = [
    {
        "name": "search_papers",
        "description": "按语义+关键词混合检索论文片段，返回 chunk_id 级别的证据。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索问题，英文效果更好"},
                "k": {"type": "integer", "default": 8, "minimum": 1, "maximum": 50},
            },
            "required": ["query"],
        },
    },
    {
        "name": "fetch_paper",
        "description": "按 paper_id 取回该论文的所有片段，用于精读。",
        "inputSchema": {
            "type": "object",
            "properties": {"paper_id": {"type": "string"}},
            "required": ["paper_id"],
        },
    },
    {
        "name": "get_citations",
        "description": "取该论文的引文关系（若语料里带 referenced_works）。",
        "inputSchema": {
            "type": "object",
            "properties": {"paper_id": {"type": "string"}},
            "required": ["paper_id"],
        },
    },
]

_RETRIEVER: Retriever | None = None


def _retriever() -> Retriever:
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = Retriever()
    return _RETRIEVER


def _search(query: str, k: int = 8) -> dict:
    hits = _retriever().search(query, k=k)
    return {
        "query": query,
        "results": [
            {
                "chunk_id": hit["chunk_id"],
                "paper_id": hit["paper_id"],
                "title": hit.get("title", ""),
                "section": hit.get("section", ""),
                "year": hit.get("year", 0),
                "score": round(float(hit.get("score", 0)), 6),
                "snippet": hit["text"][:600],
            }
            for hit in hits
        ],
    }


def _fetch(paper_id: str) -> dict:
    chunks = [r for r in _retriever().records if r["paper_id"] == paper_id]
    return {
        "paper_id": paper_id,
        "chunks": [{"chunk_id": c["chunk_id"], "section": c["section"], "text": c["text"]} for c in chunks],
    }


def _citations(paper_id: str) -> dict:
    for rec in _retriever().records:
        if rec["paper_id"] == paper_id:
            refs = rec.get("referenced_works") or []
            return {"paper_id": paper_id, "referenced_works": refs, "note": "" if refs else "语料未带引文关系"}
    return {"paper_id": paper_id, "referenced_works": [], "note": "paper_id 不存在"}


HANDLERS = {"search_papers": _search, "fetch_paper": _fetch, "get_citations": _citations}


def _reply(msg_id, result=None, error=None) -> dict:
    body = {"jsonrpc": "2.0", "id": msg_id}
    if error:
        body["error"] = error
    else:
        body["result"] = result
    return body


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    msg_id = msg.get("id")

    if method == "initialize":
        return _reply(msg_id, {"protocolVersion": PROTOCOL, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER_INFO})
    if method == "notifications/initialized":
        return None  # 通知不需要回包
    if method == "tools/list":
        return _reply(msg_id, {"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if not handler:
            return _reply(msg_id, error={"code": -32602, "message": f"unknown tool: {name}"})
        try:
            result = handler(**args)
            return _reply(msg_id, {
                "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                "isError": False,
            })
        except Exception as exc:  # 工具异常要回给客户端，而不是 crash
            return _reply(msg_id, {
                "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                "isError": True,
            })
    return _reply(msg_id, error={"code": -32601, "message": f"unknown method: {method}"})


def main() -> None:
    print(f"[mcp] serving on stdio, store={config.STORE}, embed={config.EMBED_MODEL}", file=sys.stderr)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            print("[mcp] bad json, skipped", file=sys.stderr)
            continue
        resp = handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
