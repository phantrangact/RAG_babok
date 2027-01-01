import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "tests")]
from app.retriever import fold  # noqa: E402
from cham import check  # noqa: E402

TESTSET, RESULTS = ROOT / "data/testset", Path(os.getenv("RAG_RESULTS", ROOT / "results"))
QUESTIONS = {q["id"]: q for q in csv.DictReader((TESTSET / "BABOK-C1-bo-cau-hoi-chuan.csv").open(encoding="utf-8-sig"))}
GOLD = {k: v for k, v in json.loads((TESTSET / "gold.json").read_text(encoding="utf-8")).items() if k[0] != "_"}
RUBRIC = {k: v for k, v in json.loads((ROOT / "tests/rubric.json").read_text(encoding="utf-8")).items() if k[0] != "_"}
HELD = {i for i, q in QUESTIONS.items() if q["bo"] == "Giữ kín"}
SOURCED = [i for i in QUESTIONS if i in GOLD]
TESTS = {}
FAILS = {}  # {mã test case: [chi tiết từng chỗ sai]}, dùng cho báo cáo


def tc(tid, llm=False):
    """llm=True: kết quả phụ thuộc mô hình thật, nên chỉ chạy khi có khóa."""
    def deco(f):
        TESTS[tid] = (f, llm)
        return f
    return deco


def judge(qid: str, res: dict) -> dict:
    return check(RUBRIC[qid], res, RUBRIC[qid].get("premise", False))


def grade(qid: str, res: dict) -> list[str]:
    """Trả về danh sách lỗi. Rỗng là đạt."""
    r = judge(qid, res)
    return [f"thiếu ý {i + 1}" for i in r["missing"]] + ["có điều cấm"] * r["forbidden"] + ([r["refusal"]] if r["refusal"] else [])


def fail(tid, cau_hoi, sai, tang, nguyen_nhan, de_xuat="", mong_doi="", thuc_te=""):
    """Ghi một chỗ sai. Câu chạy nhiều lần mà sai giống nhau thì gộp lại và đếm."""
    m = re.match(r"BA-\d+", cau_hoi)
    if m and m[0] in HELD:  # TC-G-11: dev chỉ được biết nhóm lỗi, không được xem câu hỏi và đáp án
        cau_hoi, sai = f"Câu thuộc bộ giữ kín, nhóm {QUESTIONS[m[0]]['nhom']}", "Không đạt (nội dung được che)"
        mong_doi = thuc_te = "QA xem trong results/cau-tra-loi-giu-kin-*.csv"
        nguyen_nhan = {"R": "Không tìm ra đủ đoạn đúng.", "A": "Đoạn đúng không vào được prompt.", "G": "Đã có đoạn đúng nhưng trả lời chưa đạt."}.get(tang, "")
    row = {"cau_hoi": cau_hoi, "sai": sai, "tang": tang, "nguyen_nhan": nguyen_nhan, "de_xuat": de_xuat,
           "mong_doi": mong_doi, "thuc_te": re.sub(r"\s+", " ", thuc_te)[:260]}
    for old in FAILS.setdefault(tid, []):
        if (old["cau_hoi"], old["sai"]) == (cau_hoi, sai):
            old["so_lan"] += 1
            return
    FAILS[tid].append(row | {"so_lan": 1})


def shown(ids):
    """Liệt kê mã câu, câu giữ kín chỉ đếm số lượng."""
    dev, held = [i for i in ids if i not in HELD], sum(i in HELD for i in ids)
    return ", ".join(dev + ([f"{held} câu giữ kín"] if held else [])) or "không"


def load_csv(name):
    with (TESTSET / name).open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def save_csv(name, fields, rows):
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / name
    try:
        f = path.open("w", encoding="utf-8-sig", newline="")
    except PermissionError:  # tệp đang mở trong Excel: ghi sang tên khác để không mất kết quả
        path = path.with_stem(path.stem + "-moi")
        print(f"{name} đang mở ở chương trình khác, kết quả được ghi vào {path.name}")
        f = path.open("w", encoding="utf-8-sig", newline="")
    with f:
        w = csv.DictWriter(f, fields, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(rows)
