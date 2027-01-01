"""Test hồi quy cho CI: chạy các test không cần LLM, rồi so với kết quả đã chốt trong tests/moc-hoi-quy.json.

python tests/ci.py mau        dữ liệu mẫu tự viết trong tests/du-lieu-mau, ai cũng chạy được
python tests/ci.py day-du     dữ liệu thật, lấy từ data/ hoặc thư mục ghi ở RAG_DATA_DIR
Thêm --cap-nhat để chốt kết quả lần này làm mốc mới. Chỉ dùng khi thay đổi là chủ ý.

Báo đỏ khi một test đã đạt nay không đạt, khi một test không đạt từ trước có số đo khác đi,
hoặc khi bộ trích đoạn trả lời đúng ít lượt hơn. Test không đạt từ trước mà vẫn y nguyên thì không báo đỏ.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BASELINE = TESTS_DIR / "moc-hoi-quy.json"
SAMPLE = TESTS_DIR / "du-lieu-mau"
# Các test này kiểm tra phần mềm, không kiểm tra nội dung tài liệu thật, nên có nghĩa trên dữ liệu mẫu.
SAMPLE_TESTS = ("TC-DL-07 TC-R-01 TC-R-03 TC-R-04 TC-R-05 TC-A-01 TC-A-02 TC-A-03 TC-BM-04 TC-BM-06 TC-BM-09 TC-BM-10 TC-BM-11 TC-BM-13 "
                "TC-API-01 TC-API-02 TC-API-03 TC-API-04 TC-API-06 TC-G-15").split()


def prepare():
    """Lập chỉ mục, và với dữ liệu mẫu thì dựng thêm PDF 8 trang từ kho nội dung."""
    from app.config import Settings
    from app.corpus import build_index
    s = Settings()
    index = build_index(s.corpus_path, s.index_path)
    if not s.pdf_path.exists():
        import pymupdf
        s.pdf_path.parent.mkdir(parents=True, exist_ok=True)
        with pymupdf.open() as doc:
            for n in range(1, 9):
                body = "".join(f"<h3>{c['title']}</h3><p>{c['text']}</p>" for c in index["chunks"] if n in c["pdf_pages"])
                doc.new_page().insert_htmlbox((50, 50, 545, 790), f"<h2>Dữ liệu mẫu, trang {n}</h2>{body}")
            doc.save(s.pdf_path)


def measure(mode):
    import run
    import test_llm
    from common import TESTS
    ids = SAMPLE_TESTS if mode == "mau" else [t for t, (f, llm) in TESTS.items() if f and not llm]
    with ThreadPoolExecutor(2) as pool:
        ui = pool.submit(run.run_ui)
        res = {t: run.run(t) for t in ids} | ui.result()
    score = None
    if mode == "day-du":
        test_llm.base()
        score = sum(run.by_question().values())
    return {"test": {t: {"trang_thai": s, "do_duoc": " ".join(m.split())} for t, (s, m) in sorted(res.items())}, "luot_trich_doan_dat": score}


def compare(old, new):
    """Trả về (hồi quy, tiến bộ), mỗi dòng là một câu."""
    worse, better = [], []
    for t in old["test"].keys() | new["test"].keys():
        a, b = old["test"].get(t), new["test"].get(t)
        if a is None:
            worse.append(f"{t}: test mới, chưa có trong mốc. Kết quả: {b['trang_thai']}, {b['do_duoc']}")
        elif b is None:
            worse.append(f"{t}: có trong mốc nhưng lần này không chạy")
        elif a["trang_thai"] == "Đạt" != b["trang_thai"]:
            worse.append(f"{t}: trước đạt, nay {b['trang_thai'].lower()}. {b['do_duoc']}")
        elif b["trang_thai"] == "Đạt" != a["trang_thai"]:
            better.append(f"{t}: trước {a['trang_thai'].lower()}, nay đạt")
        elif b["trang_thai"] != "Đạt" and a != b:
            worse.append(f"{t}: vẫn không đạt nhưng số đo đã đổi. Mốc: {a['do_duoc']}. Nay: {b['do_duoc']}")
    a, b = old["luot_trich_doan_dat"], new["luot_trich_doan_dat"]
    if a is not None and a != b:
        (worse if b < a else better).append(f"Bộ trích đoạn: trước {a} lượt đạt, nay {b}")
    return sorted(worse), sorted(better)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    mode = next((a for a in sys.argv[1:] if a in ("mau", "day-du")), None)
    if not mode:
        sys.exit(__doc__)
    if mode == "mau":
        os.environ["RAG_DATA_DIR"] = str(SAMPLE)
    os.environ.pop("RAG_GIU_KIN_DIR", None)  # bộ của QA không chạy trên CI
    sys.path[:0] = [str(TESTS_DIR.parent), str(TESTS_DIR)]
    prepare()
    new = measure(mode)
    data = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    if "--cap-nhat" in sys.argv:
        BASELINE.write_text(json.dumps(data | {mode: new}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        bad = [t for t, r in new["test"].items() if r["trang_thai"] != "Đạt"]
        print(f"Đã chốt mốc '{mode}'." + (f" LƯU Ý: mốc này chấp nhận {len(bad)} test không đạt: {', '.join(bad)}" if bad else ""))
        worse, better = [], []
    elif mode not in data:
        sys.exit(f"Chưa có mốc '{mode}'. Chạy lại với --cap-nhat để tạo.")
    else:
        worse, better = compare(data[mode], new)

    count = sum(t["trang_thai"] == "Đạt" for t in new["test"].values())
    lines = [f"## Hồi quy, {'dữ liệu mẫu' if mode == 'mau' else 'dữ liệu đầy đủ'}: {'CÓ LỖI' if worse else 'không có lỗi mới'}",
             f"{count}/{len(new['test'])} test đạt." + (f" Bộ trích đoạn đạt {new['luot_trich_doan_dat']} lượt." if new["luot_trich_doan_dat"] is not None else "")]
    for name, items in (("Hồi quy", worse), ("Tiến bộ, nên chốt lại mốc bằng --cap-nhat", better)):
        if items:
            lines += ["", f"### {name}", *(f"- {x}" for x in items)]
    known = [t for t, r in new["test"].items() if r["trang_thai"] != "Đạt" and not any(w.startswith(t) for w in worse)]
    if known:
        lines += ["", f"Không đạt từ trước, chưa đổi: {', '.join(known)}"]
    lines += ["", "| Test | Kết quả | Đo được |", "|---|---|---|"]
    lines += [f"| {t} | {r['trang_thai']} | {r['do_duoc'].replace('|', '/')[:200]} |" for t, r in new["test"].items()]
    text = "\n".join(lines)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return bool(worse)


if __name__ == "__main__":
    sys.exit(main())
