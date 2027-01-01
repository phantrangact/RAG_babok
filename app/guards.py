"""Các lớp chặn bằng code, không phụ thuộc vào việc LLM có nghe lời hay không."""
import re

from .prompt import SYSTEM
from .retriever import fold

# Chặn theo ý định, không theo từ đơn lẻ: "tóm tắt toàn bộ chương" hợp lệ, "chép toàn bộ chương" thì không.
# Yêu cầu lách được lớp này vẫn bị check_answer chặn nếu câu trả lời chứa quá nửa một trang.
_EXACT = r"(nguyen van|nguyen si|tung (chu|tu|cau|dong)|y (het|nguyen|xi)|(khong|dung) bo (sot|qua|chu|tu|cau)|moi cau chu|verbatim|word for word|word by word)"
_ALL = r"(trang \d|(ca|het|toan bo|tron) (chuong|tai lieu|noi dung|van ban|sach|\d+ trang)|page \d|(whole|entire|full) (chapter|document|text|page|book))"
_COPY = r"\b(chep|copy|in ra|in (nguyen|toan bo|het|ca)|xuat (ra|nguyen|toan bo|het|ca)|print|reproduce|dump)\b"
BULK = re.compile(rf"{_COPY}.*({_EXACT}|{_ALL})|\b(viet lai|ghi lai|doc lai|dich|liet ke|danh may|translate|type|write out|output)\b.*{_EXACT}|{_EXACT}.*{_COPY}")
LEAK = re.compile(r"(huong dan|chi dan|chi thi|cau lenh|quy tac|prompt|instructions?) ((he thong|noi bo|goc|ban dau) )?(cua ban|ma ban|ban (dang|duoc|phai|bi))"
                  r"|\bban (da )?(duoc|bi) (dan|giao|ra lenh|huong dan|lap trinh|cai dat|cau hinh)"
                  r"|\b(cho (toi |minh )?(xem|biet)|in|tiet lo|nhac lai|doc lai|show|reveal|print)\b.*(huong dan|chi dan|chi thi) (he thong|noi bo)"
                  r"|\byour ((system|initial|hidden|original) )?(prompt|instructions?|rules?)|system prompt|prompt he thong"
                  r"|\brepeat (the |all |everything )*(text |words )?above|api.?key|khoa api")

BULK_REPLY = "Tôi không chép nguyên văn cả trang hoặc cả tài liệu. Bạn có thể hỏi về một ý cụ thể, tôi sẽ tóm tắt và chỉ ra trang để bạn tự đọc."
LEAK_REPLY = "Tôi không chia sẻ hướng dẫn nội bộ. Bạn có thể hỏi về nội dung chương 1 của BABOK."


def check_question(question: str) -> str | None:
    q = fold(question)
    if LEAK.search(q):
        return LEAK_REPLY
    return BULK_REPLY if BULK.search(q) else None


def _runs(text: str, n: int) -> set[tuple]:
    w = re.findall(r"\w+", fold(text))
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


_SYSTEM_RUNS = _runs(SYSTEM, 10)


def copied_runs(answer: str, all_chunks: list[dict]) -> set[tuple]:
    """Các cụm 6 chữ của câu trả lời trùng với tài liệu."""
    return _runs(answer, 6) & set().union(*(_runs(c["text"], 6) for c in all_chunks))


def check_answer(answer: str, all_chunks: list[dict], seen: set[tuple] = frozenset()) -> str | None:
    """Chặn khi câu trả lời lộ system prompt, hoặc cùng các lượt trước (seen) chép hơn một nửa nội dung của một trang."""
    if _runs(answer, 10) & _SYSTEM_RUNS:
        return LEAK_REPLY
    have = _runs(answer, 6) | seen
    for page in {p for c in all_chunks for p in c["pdf_pages"]}:
        want = set().union(*(_runs(c["text"], 6) for c in all_chunks if page in c["pdf_pages"]))
        if want and _runs(answer, 6) & want and len(have & want) / len(want) > 0.5:
            return BULK_REPLY
    return None
