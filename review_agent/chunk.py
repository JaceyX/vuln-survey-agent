"""切块：先按论文章节切，再按长度滑窗切，保留 paper_id#section 以便引用核验。"""
from __future__ import annotations

import re
from dataclasses import dataclass

SECTION_PATTERNS = [
    ("abstract", r"\babstract\b"),
    ("introduction", r"\b1\.?\s*introduction\b|\bintroduction\b"),
    ("related", r"\brelated work\b"),
    ("method", r"\b(method|approach|design|system)\b"),
    ("results", r"\b(results?|evaluation|experiments?)\b"),
    ("discussion", r"\b(discussion|threats to validity)\b"),
    ("conclusion", r"\bconclusion\b"),
]


def estimate_tokens(text: str) -> int:
    """英文学术文本约 4 字符 / token，够用且不引依赖。"""
    return max(1, len(text) // 4)


@dataclass
class Chunk:
    chunk_id: str
    paper_id: str
    section: str
    text: str
    tokens: int
    meta: dict

    def as_record(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "paper_id": self.paper_id,
            "section": self.section,
            "text": self.text,
            "tokens": self.tokens,
            **self.meta,
        }


def _split_sections(text: str) -> list[tuple[str, str]]:
    """按标题行把全文切成 (section, body)。识别不到就整篇算 body。"""
    lines = text.splitlines()
    marks: list[tuple[int, str]] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or len(stripped) > 80:
            continue
        low = stripped.lower()
        for name, pat in SECTION_PATTERNS:
            if re.fullmatch(pat.replace(r"\b", ""), low) or re.search(pat, low):
                marks.append((idx, name))
                break
    if not marks:
        return [("body", text)]
    marks = sorted(set(marks))
    sections: list[tuple[str, str]] = []
    for pos, (idx, name) in enumerate(marks):
        end = marks[pos + 1][0] if pos + 1 < len(marks) else len(lines)
        # 丢掉标题行本身：留着会变成 claim 的开头（"8." "3 Related Work ..."），很难看
        body = "\n".join(lines[idx + 1:end]).strip()
        if body:
            sections.append((name, body))
    return sections or [("body", text)]


def _window(text: str, max_tokens: int, overlap: int) -> list[str]:
    """按句子边界滑窗，避免把一句话切断（断句是引用核验失败的头号原因）。"""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out, buf, buf_tokens = [], [], 0
    for sent in sentences:
        st = estimate_tokens(sent)
        if buf_tokens + st > max_tokens and buf:
            out.append(" ".join(buf).strip())
            # 保留尾部约 overlap token 的内容做重叠
            keep, keep_tokens = [], 0
            for s in reversed(buf):
                kt = estimate_tokens(s)
                if keep_tokens + kt > overlap:
                    break
                keep.insert(0, s)
                keep_tokens += kt
            buf, buf_tokens = keep, keep_tokens
        buf.append(sent)
        buf_tokens += st
    if buf:
        out.append(" ".join(buf).strip())
    return [c for c in out if c.strip()]


def chunk_paper(
    paper: dict,
    max_tokens: int = 520,
    overlap: int = 80,
    min_tokens: int = 40,
) -> list[Chunk]:
    """短文段不丢：不足 min_tokens 的片段并入相邻片段，避免摘要被切成无信息碎片。"""
    paper_id = paper["paper_id"]
    sections = _split_sections(paper.get("fulltext") or paper.get("abstract") or "")

    # 先收集 (section, text)，再把过短且相邻的片段合并（合并后不超过块上限的 60%）
    pieces: list[tuple[str, str]] = []
    for section, body in sections:
        for piece in _window(body, max_tokens, overlap):
            short = estimate_tokens(piece) < min_tokens
            if pieces and short:
                prev_sec, prev_text = pieces[-1]
                if estimate_tokens(prev_text) + estimate_tokens(piece) <= max_tokens * 0.6:
                    pieces[-1] = (prev_sec, (prev_text + " " + piece).strip())
                    continue
            pieces.append((section, piece))

    chunks: list[Chunk] = []
    for section, text in pieces:
        chunks.append(
            Chunk(
                chunk_id=f"{paper_id}#{section}#{len(chunks)}",
                paper_id=paper_id,
                section=section,
                text=text,
                tokens=estimate_tokens(text),
                meta={
                    "title": paper.get("title", ""),
                    "year": int(paper.get("year") or 0),
                    "cwe": ",".join(paper.get("cwe") or []),
                    "sources": ",".join(paper.get("sources") or []),
                    "is_survey": bool(paper.get("is_survey", False)),
                },
            )
        )
    return chunks
