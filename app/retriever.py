"""Tìm kiếm lai: BM25 trên từ và cụm hai từ, cộng với độ giống theo ba ký tự để chịu lỗi gõ."""
import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

STOP = set("la gi cua co khong va cac nhung mot duoc trong cho voi ve thi ma nay do nao the o nhu hay bao nhieu "
           "phai dung khi den tu ra vay a toi ban noi what is the of a an in how are does do and to".split())
# Từ viết tắt và thuật ngữ Anh thường gặp trong nghề BA.
GLOSSARY = {
    "ba": "nhà phân tích nghiệp vụ", "stakeholder": "bên liên quan", "stakeholders": "bên liên quan",
    "elicitation": "khơi gợi", "po": "product owner", "requirement": "yêu cầu", "requirements": "yêu cầu",
    "technique": "kỹ thuật", "techniques": "kỹ thuật", "task": "nhiệm vụ", "tasks": "nhiệm vụ",
    "perspective": "góc nhìn", "perspectives": "góc nhìn", "competencies": "năng lực nền tảng",
    "need": "nhu cầu", "value": "giá trị", "solution": "giải pháp", "change": "thay đổi",
}


class SearchUnavailable(Exception):
    """Không đọc được chỉ mục, nên không được phép trả lời."""


def fold(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(c for c in text if not unicodedata.combining(c))


def terms(text: str) -> list[str]:
    raw = re.findall(r"\w+(?:\.\d+)*", unicodedata.normalize("NFC", text).lower())
    flat = [fold(w) for w in raw]
    out = [f for f in flat if f not in STOP]
    out += ["=" + w for w, f in zip(raw, flat) if w != f and f not in STOP]  # dạng còn dấu, để phân biệt nghĩa
    out += [f"{a}_{b}" for a, b in zip(flat, flat[1:]) if not (a in STOP and b in STOP)]
    return out


def grams(text: str) -> Counter:
    return Counter(w[i:i + 3] for t in re.findall(r"\w+", fold(text)) if t not in STOP
                   for w in [f" {t} "] for i in range(len(w) - 2))


def query_terms(query: str) -> dict[str, float]:
    """Từ trong câu hỏi có trọng số 1, từ suy ra từ bảng thuật ngữ chỉ 0,3 để không lấn át câu hỏi."""
    w = {t: .3 for k, v in GLOSSARY.items() if re.search(rf"\b{k}\b", query.lower()) for t in terms(v)}
    return w | {t: 1. for t in terms(query)}


class Retriever:
    def __init__(self, index: dict):
        self.version, self.chunks = index["version"], index["chunks"]
        self.docs = [Counter(terms(c["text"]) + terms(c["title"]) * 2 + terms(c["section"])) for c in self.chunks]
        self.len = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.len) / len(self.len)
        n = len(self.docs)
        df = Counter(t for d in self.docs for t in d)
        self.idf = {t: math.log(1 + (n - f + .5) / (f + .5)) for t, f in df.items()}
        self.g = [grams(c["title"] + " " + c["text"]) for c in self.chunks]
        gdf = Counter(t for d in self.g for t in d)
        self.gidf = {t: math.log(1 + n / f) for t, f in gdf.items()}
        self.gmax = math.log(1 + n)
        self.gnorm = [math.sqrt(sum((v * self.gidf[t]) ** 2 for t, v in d.items())) for d in self.g]

    def search(self, query: str, k: int) -> list[dict]:
        """Trả về k đoạn tốt nhất. coverage (0 đến 1) là phần ý của câu hỏi mà đoạn đó chứa."""
        qt, qg = query_terms(query), grams(query)
        qn = math.sqrt(sum((v * self.gidf.get(t, self.gmax)) ** 2 for t, v in qg.items())) or 1
        words = {t: self.idf.get(t, self.gmax) for t in terms(query) if t[0] != "=" and "_" not in t}
        weight = sum(words.values()) or 1
        bm, ch = [], []
        for i, d in enumerate(self.docs):
            norm = 1.2 * (.25 + .75 * self.len[i] / self.avg)
            bm.append(sum(w * self.idf[t] * d[t] * 2.2 / (d[t] + norm) for t, w in qt.items() if t in d))
            ch.append(sum(v * self.g[i][t] * self.gidf[t] ** 2 for t, v in qg.items() if t in self.g[i])
                      / (qn * self.gnorm[i]))
        bmax, cmax = max(bm) or 1, max(ch) or 1
        ranked = sorted(range(len(self.docs)), key=lambda i: -(.7 * bm[i] / bmax + .3 * ch[i] / cmax))
        return [{**self.chunks[i], "rank": r, "score": round(.7 * bm[i] / bmax + .3 * ch[i] / cmax, 4),
                 "coverage": round(sum(v for t, v in words.items() if t in self.docs[i]) / weight, 4)}
                for r, i in enumerate(ranked[:k], 1)]

    def get(self, chunk_id: str) -> dict | None:
        return next((c for c in self.chunks if c["id"] == chunk_id), None)


class RetrieverStore:
    """Nạp lại chỉ mục ngay khi tệp đổi, để nội dung cũ không còn được dùng."""

    def __init__(self, path: Path):
        self.path, self.stamp, self.cached = Path(path), None, None

    def current(self) -> Retriever:
        try:
            st = self.path.stat()
            stamp = (st.st_mtime_ns, st.st_size)
            if stamp != self.stamp:
                self.cached = Retriever(json.loads(self.path.read_text(encoding="utf-8")))
                self.stamp = stamp
            return self.cached
        except (OSError, ValueError, KeyError, ZeroDivisionError) as e:
            raise SearchUnavailable(str(e)) from e
