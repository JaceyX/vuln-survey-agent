"""全局路径与配置。所有可调参数走环境变量，方便本地/容器两套跑法。"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent          # 项目根（review-agent/）
DATA = Path(os.getenv("RA_DATA_DIR", ROOT / "data"))
RAW = DATA / "raw"
CORPUS = DATA / "corpus"
INDEX = DATA / "index"
RUNS = DATA / "runs"
OUTPUTS = DATA / "outputs"

for _d in (RAW, CORPUS, INDEX, RUNS, OUTPUTS):
    _d.mkdir(parents=True, exist_ok=True)

# 检索
TOP_K = int(os.getenv("RA_TOP_K", "20"))
RERANK_TOP_N = int(os.getenv("RA_RERANK_TOP_N", "50"))
EMBED_MODEL = os.getenv("RA_EMBED_MODEL", "hashing")  # hashing | bge-m3
RERANK_MODEL = os.getenv("RA_RERANK_MODEL", "")      # 空 = 不重排（W2 接 bge-reranker-v2-m3）

# 存储
STORE = os.getenv("RA_STORE", "local")               # local | milvus
INDEX_NAME = os.getenv("RA_INDEX_NAME", "local")     # 本地索引目录名；demo 用 "demo"，别覆盖生产索引
MILVUS_URI = os.getenv("RA_MILVUS_URI", "http://localhost:19530")
COLLECTION = os.getenv("RA_COLLECTION", "vuln_review_chunks")

# 模型
LLM_BASE_URL = os.getenv("RA_LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("RA_LLM_API_KEY", "")
LLM_MODEL = os.getenv("RA_LLM_MODEL", "")
LLM_TIMEOUT = int(os.getenv("RA_LLM_TIMEOUT", "120"))
# 并发与重试：4 路并发直接打满限流时全是 429，退避比加线程有用
LLM_CONCURRENCY = int(os.getenv("RA_LLM_CONCURRENCY", "4"))
LLM_RETRIES = int(os.getenv("RA_LLM_RETRIES", "3"))
LLM_BACKOFF = float(os.getenv("RA_LLM_BACKOFF", "1.5"))
# 送进 writer 的证据预算（字符）。按整条 claim 累加，绝不把 JSON 从中间切断
WRITE_EVIDENCE_CHARS = int(os.getenv("RA_WRITE_EVIDENCE_CHARS", "24000"))
# 成本台账用的单价（元 / 百万 token）。默认值是 2026-12 的公开价量级，
# 只用来给"一个主题多少钱"一个数量级；换模型/调价就改这两个环境变量，不改代码。
LLM_PRICE_IN = float(os.getenv("RA_LLM_PRICE_IN", "2.0"))
LLM_PRICE_OUT = float(os.getenv("RA_LLM_PRICE_OUT", "8.0"))

# 演示服务的闸门：设了 token 就必须带（?token= 或 X-Demo-Token），并把每 IP 每分钟限到 N 次。
# 默认留空 = 本机演示原样；/health 会如实报出当前是否开着闸，不假装安全。
DEMO_TOKEN = os.getenv("RA_DEMO_TOKEN", "")
DEMO_RATE_PER_MIN = int(os.getenv("RA_DEMO_RATE_PER_MIN", "0"))

# 语料规模目标（写进报告，不参与计算）
TARGET_PAPERS = int(os.getenv("RA_TARGET_PAPERS", "300"))
