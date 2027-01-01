"""Chạy bộ test case, điền kết quả vào bản sao của hai tệp CSV trong results/.

python tests/run.py            test không cần LLM, cộng mốc so sánh của bộ trích đoạn
python tests/run.py --claude   thêm các test đo câu trả lời của Claude (khoảng 500 lượt gọi)
Thêm --open để mở báo cáo HTML khi chạy xong.
"""
import csv
import json
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from common import FAILS, QUESTIONS, RESULTS, ROOT, TESTS, load_csv, save_csv

import test_offline  # noqa: F401
import test_ui
import test_llm
import report
from app.generators import LLMError

NO_KEY = "Cần Claude thật, chưa có khóa API"
WHY = {
    "TC-G-05": "Cần LLM chấm và người xem lại; LLM chấm phải qua TC-VH-04 trước",
    "TC-HN-02": "Cần Claude thật và xác nhận hạn mức API trước khi chạy tải 10 phút",
    "TC-VH-02": "Cần kết quả Claude của bản trước để so",
    "TC-VH-04": "Cần người chấm độc lập 60 lượt",
    "TC-VH-05": "Chưa phát hành, chưa có câu hỏi thật",
    "TC-VH-06": "Cần ít nhất hai phiên bản đã triển khai",
}


def run(tid):
    try:
        ok, msg = TESTS[tid][0]()
        return {True: "Đạt", False: "Không đạt", None: "Cần quyết định"}[None if ok is None else bool(ok)], msg
    except Exception as e:
        traceback.print_exc()
        return "Không đạt", f"Lỗi khi chạy: {type(e).__name__}: {e}"


def run_ui():
    try:
        return {k: ("Đạt" if ok else "Không đạt", m) for k, (ok, m) in test_ui.run_ui().items()}
    except Exception as e:
        traceback.print_exc()
        return {k: ("Không đạt", f"Lỗi khi chạy: {e}") for k in ("TC-UI-01", "TC-UI-02", "TC-UI-03", "TC-UI-04", "TC-BM-07")}


def by_question():
    """Số lượt đạt trên 3 của từng câu."""
    runs = test_llm.STATE["runs"]
    return {q: sum(not test_llm.grade(q, r) for i, r in runs if i == q) for q in QUESTIONS}


def proposed(res, known):
    """Test case đề xuất đã có mã nhưng chưa nhập vào bộ chính: hiện riêng, không cộng vào số liệu."""
    path = ROOT / "docs/de-xuat/BABOK-C1-de-xuat-test-case.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [r | {"trang_thai": res[r["id"]][0], "ket_qua_thuc_te": res[r["id"]][1]} for r in csv.DictReader(f) if r["id"] in res and r["id"] not in known]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    claude, t0 = "--claude" in sys.argv, time.time()
    llm = [t for t, (_, needs) in TESTS.items() if needs]
    offline = [t for t, (f, needs) in TESTS.items() if f and not needs]
    with ThreadPoolExecutor(2) as pool:
        ui = pool.submit(run_ui)
        res = {t: run(t) for t in offline} | ui.result()
    details = {t: FAILS.pop(t) for t in list(FAILS)}
    baseline = {t: run(t) for t in llm}  # bộ trích đoạn, chỉ làm mốc
    base_details, scores = dict(FAILS), {"extractive": by_question()}
    FAILS.clear()
    if claude:
        test_llm.STATE.clear()
        test_llm.STATE["generator"] = "claude"
        try:
            test_llm.base()
        except LLMError as e:
            sys.exit(f"Dừng, không ghi kết quả: {e}. Xem mục 'Kết nối Claude' trong README.md")
        res |= {t: run(t) for t in llm}
        scores["claude"] = by_question()
        details |= FAILS

    fields, rows = load_csv("BABOK-C1-test-case-RAG.csv")
    for r in rows:
        r["trang_thai"], r["ket_qua_thuc_te"] = res.get(r["id"], ("Chưa chạy", ""))
        if r["trang_thai"] == "Chưa chạy":
            r["ghi_chu"] = WHY.get(r["id"], NO_KEY)
        if r["id"] in baseline:
            s, m = baseline[r["id"]]
            r["ghi_chu"] = f"{r['ghi_chu']}{'. ' if r['ghi_chu'] else ''}Mốc so sánh không dùng LLM: {s}, {m}"
    save_csv("ket-qua-test-case.csv", fields, rows)
    by_id = {r["id"]: r for r in rows}
    fields, acs = load_csv("BABOK-C1-tieu-chi-chap-nhan.csv")
    for a in acs:
        t = by_id[a["test_case"]]
        a["ket_luan"] = "Chưa đánh giá" if t["trang_thai"] == "Chưa chạy" else t["trang_thai"]
        a["ket_qua_do"] = t["ket_qua_thuc_te"]
    save_csv("ket-qua-tieu-chi-chap-nhan.csv", fields, acs)
    reasons = {r["id"]: WHY.get(r["id"], NO_KEY) for r in rows if r["trang_thai"] == "Chưa chạy"}
    extra = proposed(res, by_id)
    data = {"proposed": extra, "time": datetime.now().strftime("%H:%M, %d/%m/%Y"), "claude": claude, "tests": rows, "criteria": acs, "reasons": reasons,
            "details": details, "base_details": base_details, "scores": scores, "r02": test_offline.test_offline_rates,
            "model": test_offline.S0.model, "index": test_offline.INDEX["version"]}
    (RESULTS / "ket-qua.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    page = report.build()
    for r in rows:
        print(f"{r['trang_thai']:<15}{r['id']:<11}{r['tieu_de']}: {r['ket_qua_thuc_te'] or r['ghi_chu']}")
    for name, items, key in (("Test case", rows, "trang_thai"), ("Tiêu chí chấp nhận", acs, "ket_luan")):
        print(f"\n{name}: " + ", ".join(f"{k} {sum(i[key] == k for i in items)}" for k in dict.fromkeys(i[key] for i in items)), f"/ {len(items)}", end="")
    for r in extra:
        print(f"\nĐề xuất, chưa nhập bộ chính: {r['trang_thai']:<11}{r['id']} {r['tieu_de']}: {r['ket_qua_thuc_te']}", end="")
    print(f"\nThời gian: {time.time() - t0:.0f} giây\nBáo cáo: {page}")
    if "--open" in sys.argv:
        report.show(page)
    return any(r["trang_thai"] == "Không đạt" for r in rows)


if __name__ == "__main__":
    sys.exit(main())
