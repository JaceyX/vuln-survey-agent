"""演示服务：浏览器里输入主题，SSE 逐阶段推进。

    python -m app.server            # http://127.0.0.1:8000

只用标准库，方便在没装 fastapi 的机器上演示。
生产版换 FastAPI + 队列是为了并发与鉴权，接口形状不变。
"""
from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from review_agent import metrics, pipeline  # noqa: E402
from review_agent.retrieval import Retriever  # noqa: E402

_RETRIEVER: Retriever | None = None


def get_retriever() -> Retriever:
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = Retriever()
    return _RETRIEVER


PAGE = """<!doctype html><html lang="zh"><meta charset="utf-8">
<title>漏洞研究综述助手</title>
<style>
body{font:15px/1.6 -apple-system,Segoe UI,sans-serif;max-width:820px;margin:40px auto;padding:0 20px;color:#222}
pre{background:#f6f7f9;padding:14px;border-radius:8px;white-space:pre-wrap;font-size:13px}
button{padding:8px 16px;border:1px solid #ccc;border-radius:6px;background:#fff;cursor:pointer}
input{width:60%;padding:8px;border:1px solid #ccc;border-radius:6px}
.stage{color:#666;font-size:13px}
</style>
<h2>漏洞研究综述助手</h2>
<p><input id="q" value="LLM vulnerability detection" /> <button onclick="go()">生成综述</button></p>
<div id="log" class="stage"></div><pre id="out"></pre>
<script>
function go(){
  const q=document.getElementById('q').value, log=document.getElementById('log'), out=document.getElementById('out');
  log.textContent=''; out.textContent='';
  const es=new EventSource('/api/review?topic='+encodeURIComponent(q));
  es.addEventListener('stage', e=>{const d=JSON.parse(e.data); log.textContent+=`[${d.stage}] ${d.note||''} ${d.ms}ms\\n`;});
  es.addEventListener('draft', e=>{out.textContent=JSON.parse(e.data).text;});
  es.addEventListener('done', e=>{const d=JSON.parse(e.data); log.textContent+=`完成：${d.rounds}轮，降级=${d.degraded}\\n`; es.close();});
  es.addEventListener('error', e=>{log.textContent+='连接中断\\n'; es.close();});
}
</script>
"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 安静点
        pass

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/health"):
            return self._json({"ok": True, "chunks": len(get_retriever().records)})
        if self.path.startswith("/api/review"):
            topic = "vulnerability detection"
            if "?" in self.path:
                from urllib.parse import parse_qs, unquote, urlparse

                qs = parse_qs(urlparse(self.path).query)
                topic = unquote(qs.get("topic", [topic])[0])
            return self._stream(topic)
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _stream(self, topic: str) -> None:
        self.close_connection = True  # 一轮综述结束就断开，客户端 read 能正常收到 EOF
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()

        def send(event: str, data: dict) -> None:
            self.wfile.write(f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8"))
            self.wfile.flush()

        retriever = get_retriever()
        trace = pipeline.Trace()
        try:
            queries = pipeline.plan_queries(topic, trace)
            send("stage", trace.steps[-1])

            readings = pipeline.read_parallel(queries, retriever, trace)
            send("stage", trace.steps[-1])

            synthesis = pipeline.synthesize(readings, trace)
            send("stage", trace.steps[-1])

            draft = pipeline.write_review(topic, synthesis, trace)["draft"]
            send("draft", {"text": draft})
            send("stage", trace.steps[-1])

            result = pipeline.review(draft, synthesis, trace, retriever.all_chunk_ids)
            send("stage", trace.steps[-1])

            # 存在性按整库判（含 #abstract），与评测同口径
            send("done", {
                "topic": topic,
                "rounds": 1,
                "degraded": bool(result["issues"]),
                "issues": result["issues"],
                "citations": metrics.citation_stats(draft, retriever.all_chunk_ids),
                "trace": trace.dump(),
            })
        except Exception as exc:
            send("error", {"message": f"{type(exc).__name__}: {exc}"})


def serve(port: int = 8000) -> None:
    # port=0 由系统分配：Windows 上部分端口段被保留，直接绑会 PermissionError
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    real = server.server_address[1]
    print(f"http://127.0.0.1:{real}  (store={config.STORE}, embed={config.EMBED_MODEL})")
    server.serve_forever()


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8000)
