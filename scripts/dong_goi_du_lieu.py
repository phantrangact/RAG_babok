"""Chép dữ liệu không công khai sang một thư mục, để đưa lên repo RIÊNG TƯ cho CI. Xem docs/ci.md.

python scripts/dong_goi_du_lieu.py "<thư mục của repo riêng tư>"
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = {"data/corpus": "corpus", "data/source": "source", "data/testset/BABOK-C1-bo-cau-hoi-chuan.csv": "testset", "data/testset/gold.json": "testset",
        "tests/rubric.json": "cham", "tests/mau-cham": "cham/mau-cham"}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1]).resolve()
    if out.is_relative_to(ROOT):
        sys.exit("Hãy chọn thư mục ngoài dự án, để không lỡ đẩy lên repo công khai.")
    for src, dst in COPY.items():
        src, dst = ROOT / src, out / dst
        dst.mkdir(parents=True, exist_ok=True)
        for f in [src] if src.is_file() else src.glob("*.*"):
            shutil.copy2(f, dst)
            print(f"  {(dst / f.name).relative_to(out)}")
    (out / ".gitignore").write_text("index/\n", encoding="utf-8")
    print(f"Đã chép sang {out}")
