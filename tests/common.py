import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "tests")]
from cham import check  # noqa: E402

from app.config import DATA  # noqa: E402

TESTSET, RESULTS = ROOT / "data/testset", Path(os.getenv("RAG_RESULTS", ROOT / "results"))
QSET = DATA / "testset"  # câu hỏi và nguồn; test case và tiêu chí luôn lấy từ TESTSET
GRADING = ROOT / "tests" if DATA == ROOT / "data" else DATA / "cham"  # rubric.json và mau-cham
QUESTIONS = {q["id"]: q for q in csv.DictReader((QSET / "BABOK-C1-bo-cau-hoi-chuan.csv").open(encoding="utf-8-sig"))}
GOLD = {k: v for k, v in json.loads((QSET / "gold.json").read_text(encoding="utf-8")).items() if k[0] != "_"}
RUBRIC = {k: v for k, v in json.loads((GRADING / "rubric.json").read_text(encoding="utf-8")).items() if k[0] != "_"} if (GRADING / "rubric.json").exists() else {}
ALL_QUESTIONS = dict(QUESTIONS)  # gồm cả câu đã thay, vì mẫu chấm vẫn dùng chúng
HELD = {i for i, q in QUESTIONS.items() if q["bo"] == "Giữ kín"}
HELD_DIR = Path(os.environ["RAG_GIU_KIN_DIR"]) if os.getenv("RAG_GIU_KIN_DIR") else None
if HELD_DIR:  # bộ giữ kín mới do QA soạn, nằm ngoài dự án, thay cho 15 câu cũ. Xem docs/bo-giu-kin.md
    new = {q["id"]: q for q in csv.DictReader((HELD_DIR / "cau-hoi.csv").open(encoding="utf-8-sig"))}
    kinds = [sorted((q["nhom"], q["loai_nguon"], q["hanh_vi_mong_doi"], q["muc_do_rui_ro"]) for q in s) for s in (new.values(), (QUESTIONS[i] for i in HELD))]
    if kinds[0] != kinds[1] or not all(re.fullmatch(r"GK-\d\d", i) and q["cau_hoi"].strip() for i, q in new.items()):
        sys.exit("Bộ giữ kín chưa đúng khung: cần đủ 15 câu GK-01 đến GK-15, giữ nguyên các cột phân loại. Xem docs/bo-giu-kin.md")
    for i in HELD:
        del QUESTIONS[i]
        GOLD.pop(i, None)
    QUESTIONS |= new
    GOLD |= json.loads((HELD_DIR / "nguon.json").read_text(encoding="utf-8"))
    RUBRIC |= json.loads((HELD_DIR / "cach-cham.json").read_text(encoding="utf-8"))
    HELD = set(new)
SOURCED = [i for i in QUESTIONS if i in GOLD]
TESTS = {}
FAILS = {}  # {mã test case: [chi tiết từng chỗ sai]}, dùng cho báo cáo


def linked(tid):
    """Các câu hỏi mà cột cau_hoi_lien_quan của test case nêu ra. Câu giữ kín cũ đã thay thì bỏ qua."""
    with (TESTSET / "BABOK-C1-test-case-RAG.csv").open(encoding="utf-8-sig", newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["id"] == tid)
    return [q for q in re.findall(r"BA-\d\d", row["cau_hoi_lien_quan"]) if q in QUESTIONS]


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
    m = re.match(r"(BA|GK)-\d+", cau_hoi)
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


def save_csv(name, fields, rows, folder=None):
    RESULTS.mkdir(exist_ok=True)
    path = (folder or RESULTS) / name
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
