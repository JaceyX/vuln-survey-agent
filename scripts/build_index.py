"""建索引：papers.jsonl（或已有 chunks.jsonl）→ LocalStore / Milvus。

    python scripts/build_index.py --rebuild
    RA_STORE=milvus RA_EMBED_MODEL=bge-m3 python scripts/build_index.py --rebuild

片段一律从 papers.jsonl 现切：补完全文后重新跑本脚本就能生效，
避免"改了全文但 chunks.jsonl 还是旧的"这种静默数据不一致。
"""
from __future__ import annotations

import argparse
import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

import config
from review_agent.chunk import chunk_paper
from review_agent.jsonl import read_jsonl
from review_agent.store import LocalStore, MilvusStore


def load_chunks() -> list[dict]:
    papers_path = config.CORPUS / "papers.jsonl"
    chunks_path = config.CORPUS / "chunks.jsonl"
    if papers_path.exists():
        papers = read_jsonl(papers_path)
        chunks: list[dict] = []
        for paper in papers:
            chunks.extend(c.as_record() for c in chunk_paper(paper))
        chunks_path.write_text(
            "\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf-8"
        )
        print(f"从 {len(papers)} 篇论文现切出 {len(chunks)} 个片段（已写回 chunks.jsonl）")
        return chunks
    if chunks_path.exists():
        chunks = read_jsonl(chunks_path)
        print(f"没有 papers.jsonl，直接读 chunks.jsonl：{len(chunks)} 个片段")
        return chunks
    sys.exit("data/corpus 下既没有 papers.jsonl 也没有 chunks.jsonl，先跑 scripts/build_corpus.py")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default=config.INDEX_NAME, help="本地索引目录名（默认 RA_INDEX_NAME）")
    ap.add_argument("--rebuild", action="store_true", help="先清空旧索引再建")
    args = ap.parse_args()

    chunks = load_chunks()
    print(f"embedder={config.EMBED_MODEL}，store={config.STORE}")

    if config.STORE == "milvus":
        store = MilvusStore(collection=config.COLLECTION)
        where = config.MILVUS_URI
    else:
        store = LocalStore(args.name)
        where = store.dir
        if args.rebuild:
            for f in ("vectors.npy", "records.jsonl"):
                (store.dir / f).unlink(missing_ok=True)

    t0 = time.time()
    info = store.build(chunks)
    print(f"建索引完成：{info}，耗时 {time.time() - t0:.1f}s")
    print(f"索引位置：{where}")


if __name__ == "__main__":
    main()
