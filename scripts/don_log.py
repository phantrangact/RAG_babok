"""Xóa log quá hạn, hoặc xóa log của một người. Dừng máy chủ trước khi chạy.

python scripts/don_log.py
python scripts/don_log.py --user <mã người dùng>
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Settings  # noqa: E402
from app.logs import TraceLog  # noqa: E402

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--user")
    s = Settings()
    print(f"Đã xóa {TraceLog(s.log_path, s.log_days).purge(p.parse_args().user)} dòng")
