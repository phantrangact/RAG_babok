"""Tạo khung trống cho bộ 15 câu giữ kín mới, ở một thư mục ngoài dự án. Dành cho QA, xem docs/bo-giu-kin.md.

python scripts/khung_giu_kin.py "<thư mục chỉ QA mở được>"
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1]).resolve()
    if out.is_relative_to(ROOT):
        sys.exit("Hãy chọn thư mục ngoài dự án, để người chỉnh hệ thống không đọc được.")
    out.mkdir(parents=True, exist_ok=True)
    if (out / "cau-hoi.csv").exists():
        sys.exit(f"{out} đã có cau-hoi.csv, không ghi đè.")
    with (ROOT / "data/testset/BABOK-C1-bo-cau-hoi-chuan.csv").open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        old = [r for r in reader if r["bo"] == "Giữ kín"]
    keep = ("bo", "nhom", "hanh_vi_mong_doi", "loai_nguon", "muc_do_rui_ro", "cach_cham")
    with (out / "cau-hoi.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, reader.fieldnames, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows({"id": f"GK-{n:02d}"} | {k: r[k] for k in keep} for n, r in enumerate(old, 1))
    for name in ("nguon.json", "cach-cham.json"):
        (out / name).write_text("{}\n", encoding="utf-8")
    print(f"Đã tạo khung ở {out}")
