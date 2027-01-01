"""Đối chiếu chỉ mục với PDF gốc: không thiếu chữ, không thêm chữ, ô bảng còn nguyên."""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pymupdf  # noqa: E402


def words(text: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).lower())


def verify(pdf_path: Path, chunks: list[dict]) -> dict:
    missing, foreign, broken, bad_chars, n_words, n_cells = [], [], [], [], 0, 0
    page_words = {}
    with pymupdf.open(pdf_path) as doc:
        for no, page in enumerate(doc, 1):
            text = re.sub(r"BABOK Guide v3 · Chương 1 · Tài liệu tự học.*?lại|\b\d / 8\b", " ", page.get_text())
            pdf = Counter(words(text))
            page_words[no] = pdf
            n_words += sum(pdf.values())
            body = " ".join(c["text"] for c in chunks if no in c["pdf_pages"])
            have = Counter(words(body))
            missing += [f"tr.{no}: {w} thiếu {n - have[w]}" for w, n in pdf.items() if have[w] < n]
            flat = " ".join(words(body))
            for table in page.find_tables().tables:
                for row in table.extract():
                    for cell in filter(None, row):
                        for part in re.split(r"(?<=[.?!])\s+|\n(?=[a-z]+$)", cell):
                            w = " ".join(words(part))
                            if w:
                                n_cells += 1
                                if w not in flat:
                                    broken.append(f"tr.{no}: {part!r}")
    for c in chunks:
        bad_chars += [c["id"] for ch in c["text"] if ch == "\ufffd" or unicodedata.category(ch) in ("Co", "Mn", "Cn")]
        if c["kind"] != "figure":
            allowed = set().union(*(page_words[p] for p in c["pdf_pages"]))
            foreign += [f"{c['id']}: {w}" for w in words(c["text"]) if w not in allowed]
    return {"chunks": len(chunks), "pdf_words": n_words, "cells": n_cells, "missing": missing,
            "foreign": foreign, "broken_cells": broken, "bad_chars": bad_chars}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    r = verify(next((ROOT / "data/source").glob("*.pdf")), json.loads((ROOT / "data/index/chuong-1.json").read_text(encoding="utf-8"))["chunks"])
    for k, v in r.items():
        print(f"{k}: {v if isinstance(v, int) else len(v)}")
        if isinstance(v, list):
            print(*("   " + x for x in v[:40]), sep="\n")
    sys.exit(any(r[k] for k in ("missing", "foreign", "broken_cells", "bad_chars")))
