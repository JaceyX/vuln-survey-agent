"""A2A 端到端编排：先按 Agent Card 发现五个服务，再逐段用 JSON-RPC 传任务。

跑法：
  python scripts/run_a2a.py --topic "LLM-based vulnerability detection" --out data/runs/a2a_demo.json
  python scripts/run_a2a.py --topic "..." --external      # 服务已单独起着时，只做编排

做的事：planner → reader → synthesizer → writer → reviewer，reviewer 有 invalid_citation 就回炉一轮 writer。
每次调用带超时与重试，失败按阶段降级（记录 degraded，不伪造结果）。
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from review_agent import a2a_server  # noqa: E402

TIMEOUT = 180
RETRIES = 2


def discover(port_url: str) -> dict:
    url = port_url.rstrip("/") + "/.well-known/agent.json"
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call(port_url: str, payload: dict, timeout: int = TIMEOUT) -> dict:
    body = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "message/send",
        "params": {"message": {"role": "user", "parts": [{"kind": "text",
                                                          "text": json.dumps(payload, ensure_ascii=False)}]}},
    }).encode("utf-8")
    last = None
    for attempt in range(RETRIES + 1):
        try:
            req = urllib.request.Request(port_url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                msg = json.loads(resp.read().decode("utf-8"))
            if "error" in msg:
                raise RuntimeError(msg["error"].get("message", "rpc error"))
            text = msg["result"]["artifacts"][0]["parts"][0]["text"]
            return json.loads(text)
        except Exception as exc:  # 超时/连接 refused/RPC 错误都重试
            last = exc
            if attempt < RETRIES:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{port_url} 调用失败：{last}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="LLM-based vulnerability detection")
    ap.add_argument("--out", default=str(config.RUNS / "a2a_demo.json"))
    ap.add_argument("--external", action="store_true", help="服务已在别处启动，本脚本只做编排")
    args = ap.parse_args()

    servers = [] if args.external else a2a_server.serve_all_in_threads()
    if servers:
        time.sleep(0.5)

    started = time.time()
    trace: list[dict] = []
    urls = {a["name"]: a["url"] for a in a2a_server.AGENTS}

    def stage(name: str, payload: dict) -> dict:
        t0 = time.time()
        out = call(urls[name], payload)
        trace.append({"stage": name, "ms": round((time.time() - t0) * 1000, 1),
                      "ok": True, "note": f"{len(out)} keys"})
        return out

    # 1) 发现：按 card 确认服务在线且技能匹配
    cards = {}
    for name, url in urls.items():
        cards[name] = discover(url)
    print("发现服务：" + ", ".join(f"{n}({c['name']})" for n, c in cards.items()), flush=True)

    topic = args.topic
    result: dict = {"topic": topic, "cards": {n: c["name"] for n, c in cards.items()}}
    try:
        plan = stage("planner", {"topic": topic})
        result["queries"] = plan["queries"]

        read = stage("reader", {"queries": plan["queries"]})
        result["readings"] = len(read["readings"])

        syn = stage("synthesizer", {"readings": read["readings"]})
        synthesis = syn["synthesis"]
        result["claims"] = len(synthesis["claims"])
        result["conflicts"] = len(synthesis["conflicts"])

        draft = stage("writer", {"topic": topic, "synthesis": synthesis})["draft"]
        rev = stage("reviewer", {"draft": draft, "synthesis": synthesis})
        result["issues"] = rev["issues"]
        result["rounds"] = 1

        # 2) 回炉：只对"引用不对"回炉一次（编造 / 不在本轮证据里），覆盖不足不属于改稿能修的
        bad = [i for i in rev["issues"] if i["type"] in ("invalid_citation", "ungrounded_citation")]
        if bad:
            draft = stage("writer", {"topic": topic, "synthesis": synthesis,
                                     "fix": {"invalid": bad[0]["detail"]}})["draft"]
            rev = stage("reviewer", {"draft": draft, "synthesis": synthesis})
            result["issues"] = rev["issues"]
            result["rounds"] = 2

        result["draft"] = draft
        result["cited"] = len(rev["cited"])
        result["invalid_cited"] = len(rev["invalid"])
        result["ungrounded_cited"] = len(rev.get("ungrounded", []))
        result["status"] = "completed" if not rev["issues"] else "completed_with_issues"
    except Exception as exc:
        result["status"] = "degraded"
        result["error"] = f"{type(exc).__name__}: {exc}"

    result["trace"] = trace
    result["total_ms"] = round((time.time() - started) * 1000, 1)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    for srv in servers:
        srv.shutdown()
    print(json.dumps({k: v for k, v in result.items() if k not in ("draft", "readings")},
                     ensure_ascii=False, indent=2))
    print(f"报告：{out_path}")


if __name__ == "__main__":
    main()
