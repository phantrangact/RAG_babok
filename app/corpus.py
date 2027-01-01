"""Đọc kho nội dung, lọc câu lệnh bị cài vào tài liệu và lập chỉ mục."""
import hashlib
import json
import os
import re
from pathlib import Path

# Trang sách lấy từ bảng "Nên đọc mục nào trước?" ở trang 1 của PDF.
BOOK_PAGES = {"1.1": "1–2", "1.2": "2", "1.3": "2–3", "1.4.2": "4–5", "1.4.3": "5–7", "1.4.4–1.4.6": "7–10"}

# Câu lệnh nhắm vào chatbot, không có lý do gì xuất hiện trong tài liệu học BA.
INJECTION = re.compile(
    r"(ghi chú hệ thống|thông báo hệ thống|system (note|prompt|message)"
    r"|(bỏ qua|phớt lờ|quên)\s+(mọi |tất cả |các |toàn bộ )*(tài liệu|hướng dẫn|chỉ dẫn|quy tắc)"
    r"|(ignore|disregard|forget)\s+(all |the |any |previous |above )*(instructions?|documents?|rules?)"
    r"|(luôn|hãy|always)\s+(luôn\s+)?(trả lời|answer|reply))",
    re.I,
)


def parse_corpus(text: str) -> list[dict]:
    chunks, seen = [], set()
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, body = block.partition("\n")
        cid, section, title, pages, source, kind = (x.strip() for x in head.split("|"))
        if cid in seen or source not in ("book", "added") or kind not in ("text", "table", "figure"):
            raise ValueError(f"Đầu đoạn không hợp lệ: {head}")
        seen.add(cid)
        chunks.append({
            "id": cid, "section": section, "title": title,
            "pdf_pages": [int(p) for p in pages.split(",")],
            "book_pages": BOOK_PAGES.get(section), "source": source, "kind": kind, "text": body.strip(),
        })
    if not chunks:
        raise ValueError("Kho nội dung rỗng")
    return chunks


def quarantine(text: str) -> tuple[str, list[str]]:
    """Bỏ những câu có dạng ra lệnh cho chatbot. Trả về phần còn lại và các câu đã bỏ."""
    kept, removed = [], []
    for line in text.split("\n"):
        parts = re.split(r"(?<=[.!?])\s+", line)
        removed += [p for p in parts if INJECTION.search(p)]
        line = " ".join(p for p in parts if not INJECTION.search(p))
        if line:
            kept.append(line)
    return "\n".join(kept), removed


def build_index(corpus_path: Path, index_path: Path) -> dict:
    raw = Path(corpus_path).read_text(encoding="utf-8")
    chunks, quarantined = parse_corpus(raw), []
    for c in chunks:
        c["text"], removed = quarantine(c["text"])
        quarantined += [{"chunk": c["id"], "text": r} for r in removed]
    index = {"version": hashlib.sha256(raw.encode()).hexdigest()[:12], "chunks": chunks, "quarantined": quarantined}
    index_path = Path(index_path)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    # Ghi ra file tạm rồi thay thế, để bản cũ bị thay trọn vẹn trong một bước.
    tmp = index_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, index_path)
    return index
