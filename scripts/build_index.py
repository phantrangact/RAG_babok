"""Lập chỉ mục từ data/corpus/chuong-1.md."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Settings  # noqa: E402
from app.corpus import build_index  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
s = Settings()
i = build_index(s.corpus_path, s.index_path)
print(f"Phiên bản {i['version']}: {len(i['chunks'])} đoạn, đã loại {len(i['quarantined'])} câu nghi là lệnh cài vào")
for q in i["quarantined"]:
    print("  ", q)
