"""A2A 服务层：把五个阶段做成可被发现的 HTTP Agent（JSON-RPC `message/send`）。

只用标准库，不引第三方框架：
- `GET /.well-known/agent.json` 暴露 Agent Card（与 `a2a_card.py` 同一份定义）
- `POST /` 收 JSON-RPC 2.0，`message/send` 的 text part 是一个 JSON 字符串，回同样形状的 artifact

范围说明（写进 README，别让面试官以为这是完整 A2A 实现）：
只实现 message/send 同步任务 + Agent Card 发现；没有 streaming / pushNotifications / tasks/get。
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from review_agent import pipeline
from review_agent.a2a_card import AGENTS, card_for

_PORTS = {a["name"]: int(a["url"].rsplit(":", 1)[1]) for a in AGENTS}
_CARDS = {a["name"]: card_for(a) for a in AGENTS}

_retriever = None
_retriever_lock = threading.Lock()


def _get_retriever():
    """只有 reader 需要检索；懒加载，避免五个进程各自把 4.4 万条向量读进来。"""
    global _retriever
    with _retriever_lock:
        if _retriever is None:
            from review_agent.retrieval import Retriever

            _retriever = Retriever()
        return _retriever


def _planner(payload: dict) -> dict:
    topic = payload.get("topic") or payload.get("query") or ""
    trace = pipeline.Trace()
    return {"queries": pipeline.plan_queries(topic, trace), "trace": trace.dump()}


def _reader(payload: dict) -> dict:
    queries = payload.get("queries") or []
    trace = pipeline.Trace()
    readings = pipeline.read_parallel(queries, _get_retriever(), trace)
    return {"readings": readings, "trace": trace.dump()}


def _synthesizer(payload: dict) -> dict:
    trace = pipeline.Trace()
    return {"synthesis": pipeline.synthesize(payload.get("readings") or [], trace), "trace": trace.dump()}


def _writer(payload: dict) -> dict:
    trace = pipeline.Trace()
    synthesis = payload.get("synthesis") or {}
    fix = payload.get("fix") or {}
    if fix.get("invalid"):
        # 回炉时真的改稿：把引用了无效 chunk 的证据剔掉再写，而不是原样重写一遍
        bad = set(fix["invalid"])
        claims = [c for c in synthesis.get("claims", []) if c.get("evidence") not in bad]
        by_topic: dict[str, list[dict]] = {}
        for c in claims:
            by_topic.setdefault(c.get("query", ""), []).append(c)
        synthesis = {**synthesis, "claims": claims, "by_topic": by_topic}
    out = pipeline.write_review(payload.get("topic", ""), synthesis, trace)
    return {"draft": out["draft"], "tokens": out["tokens"], "trace": trace.dump()}


def _reviewer(payload: dict) -> dict:
    trace = pipeline.Trace()
    # 五个服务里只有 reviewer 也要判"这条引用在库里真的存在"，所以同样持有检索器；
    # 拿不到时退回只判 grounded（写进 existence_checked=False，不假装检查过）
    try:
        valid = _get_retriever().all_chunk_ids
    except Exception:  # noqa: BLE001 — 无索引的部署仍要能起 reviewer
        valid = None
    out = pipeline.review(payload.get("draft", ""), payload.get("synthesis") or {}, trace, valid)
    return {**out, "trace": trace.dump()}


ROLES = {
    "planner": _planner,
    "reader": _reader,
    "synthesizer": _synthesizer,
    "writer": _writer,
    "reviewer": _reviewer,
}


class _Handler(BaseHTTPRequestHandler):
    role = "planner"

    def log_message(self, fmt, *args):  # 少刷屏
        return

    def _send(self, code: int, body: dict) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path.rstrip("/") in ("/.well-known/agent.json", "/.well-known/agent-card.json"):
            return self._send(200, _CARDS[self.role])
        self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            msg = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})

        req_id = msg.get("id")
        if msg.get("method") != "message/send":
            return self._send(200, {"jsonrpc": "2.0", "id": req_id,
                                    "error": {"code": -32601, "message": f"unsupported method {msg.get('method')}"}})
        params = msg.get("params") or {}
        parts = ((params.get("message") or {}).get("parts") or [])
        text = next((p.get("text") for p in parts if p.get("kind") == "text"), "{}")
        try:
            payload = json.loads(text or "{}")
        except json.JSONDecodeError:
            return self._send(200, {"jsonrpc": "2.0", "id": req_id,
                                    "error": {"code": -32602, "message": "text part 必须是 JSON 字符串"}})
        try:
            result = ROLES[self.role](payload)
        except Exception as exc:  # 服务内失败要如实回错，不假装成功
            return self._send(200, {"jsonrpc": "2.0", "id": req_id,
                                    "error": {"code": -32000, "message": f"{type(exc).__name__}: {exc}"}})
        return self._send(200, {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "id": f"task-{self.role}",
                "status": {"state": "completed"},
                "artifacts": [{"parts": [{"kind": "text", "text": json.dumps(result, ensure_ascii=False)}]}],
            },
        })


def make_handler(role: str):
    if role not in ROLES:
        raise ValueError(f"未知角色 {role}，可选 {list(ROLES)}")
    return type(f"Handler_{role}", (_Handler,), {"role": role})


def serve(role: str, port: int | None = None, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    """起一个角色服务，返回 server（调用方负责 shutdown）。"""
    srv = ThreadingHTTPServer((host, _PORTS[role] if port is None else port), make_handler(role))
    srv.daemon_threads = True
    return srv


def serve_all_in_threads(host: str = "127.0.0.1") -> list:
    servers = []
    for role in ROLES:
        srv = ThreadingHTTPServer((host, _PORTS[role]), make_handler(role))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
    return servers
