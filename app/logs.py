"""Ghi vết theo quy định dữ liệu cá nhân: che email và số điện thoại, không lưu mã người dùng dạng rõ, xóa khi quá hạn."""
import hashlib
import json
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Số Việt Nam (0…, 84…, +84…) và số quốc tế có dấu +, cho phép dấu cách, chấm, gạch, ngoặc ở giữa
PHONE = re.compile(r"(?<![\w.])(?:\+\d{1,3}|84|\(?0)(?:[\s.()-]{0,2}\d){8,11}(?!\w)")


def mask(value):
    if isinstance(value, str):
        return PHONE.sub("[số điện thoại]", EMAIL.sub("[email]", value))
    if isinstance(value, dict):
        return {k: v if k in ("time", "request_id") else mask(v) for k, v in value.items()}
    return [mask(v) for v in value] if isinstance(value, list) else value


def user_key(user: str) -> str:
    """Mã thay cho người dùng trong log. Cùng người thì cùng mã, nên vẫn xóa được theo người dùng."""
    return hashlib.sha256(user.encode()).hexdigest()[:16]


class TraceLog:
    def __init__(self, path: Path, days: int):
        self.path, self.days, self.lock, self.purged = path, days, threading.Lock(), None

    def write(self, trace: dict) -> None:
        line = json.dumps(mask(trace | {"user": user_key(trace["user"])}), ensure_ascii=False) + "\n"
        with self.lock:
            today = datetime.now(timezone.utc).date()
            if self.purged != today:  # mỗi ngày dọn một lần, kể cả khi máy chủ chạy liên tục
                self._purge()
                self.purged = today
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(line)

    def purge(self, user: str | None = None) -> int:
        """Xóa dòng quá hạn. Có user thì xóa thêm mọi dòng của người đó. Trả về số dòng đã xóa."""
        with self.lock:
            return self._purge(user)

    def _purge(self, user: str | None = None) -> int:
        if not self.path.exists():
            return 0
        oldest, keep, removed = datetime.now(timezone.utc) - timedelta(days=self.days), [], 0
        with self.path.open(encoding="utf-8") as f:
            for line in f:
                try:
                    t = json.loads(line)
                    ok = datetime.fromisoformat(t["time"]) >= oldest and (user is None or t["user"] != user_key(user))
                except (ValueError, KeyError, TypeError):
                    ok = False  # dòng hỏng không biết ngày nên không được giữ
                if ok:
                    keep.append(line)
                else:
                    removed += 1
        if removed:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text("".join(keep), encoding="utf-8", newline="\n")
            os.replace(tmp, self.path)
        return removed
