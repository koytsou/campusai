from __future__ import annotations
from typing import List

def chunk_text(text: str, max_chars: int = 900, overlap: int = 120) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []

    # απλό chunking by paragraphs, μετά fallback σε window
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: List[str] = []
    buf = ""

    for p in paras:
        if len(buf) + len(p) + 2 <= max_chars:
            buf = (buf + "\n\n" + p).strip()
        else:
            if buf:
                chunks.append(buf)
            buf = p

    if buf:
        chunks.append(buf)

    # Αν κάποιο chunk είναι τεράστιο, κάνε split με overlap
    out: List[str] = []
    for ch in chunks:
        if len(ch) <= max_chars:
            out.append(ch)
            continue
        i = 0
        while i < len(ch):
            out.append(ch[i : i + max_chars].strip())
            i += max(1, max_chars - overlap)

    return [c for c in out if c]