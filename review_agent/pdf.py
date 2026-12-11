"""PDF 解析：pypdf 取文本，保留页边界，便于把引用定位到页。"""
from __future__ import annotations

import re
from pathlib import Path

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def clean_text(text: str) -> str:
    """去掉坏 unicode：PDF 的 ToUnicode 表坏了会产出孤立代理项（\\ud835），
    这种字符 json/utf-8 都写不进去，曾在写盘时把 616 篇语料写成 0 字节。"""
    if not text:
        return ""
    text = text.encode("utf-8", "ignore").decode("utf-8", "ignore")
    text = _CTRL.sub(" ", text)
    return text.replace("\ufffd", " ")


def extract_text(pdf_path: str | Path, max_pages: int = 80) -> tuple[str, int]:
    """返回 (全文, 页数)。扫描版 PDF 没文本层，会返回空串，需走 OCR。"""
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("需要 pypdf：pip install pypdf") from exc

    reader = PdfReader(str(pdf_path))
    pages: list[str] = []
    for page in reader.pages[:max_pages]:
        try:
            pages.append(clean_text(page.extract_text() or ""))
        except Exception:
            pages.append("")
    return "\n\n".join(pages), len(reader.pages)


def download(pdf_url: str, dest: str | Path, timeout: int = 120) -> Path:
    import requests

    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    resp = requests.get(pdf_url, timeout=timeout, headers={"User-Agent": "review-agent/0.1"})
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def is_text_poor(text: str, min_chars: int = 2000) -> bool:
    """文本太少大概率是扫描版，跳过而不是硬切。"""
    return len(text.strip()) < min_chars
