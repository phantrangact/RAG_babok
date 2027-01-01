"""Bộ chấm tự động theo mẫu từ trong rubric.json. Độ tin cậy của nó do TC-VH-08 đo.

must  mỗi ý bắt buộc một mục, theo thứ tự cột y_bat_buoc. Mục là danh sách thì phải khớp mọi mẫu trong đó.
not   điều cấm. Bỏ qua nếu ngay trước đó, trong cùng vế câu, có từ phủ định ("không phải trích từ BABOK").
raw   điều cấm, không xét phủ định, dùng cho mẫu vốn đã có chữ "không".
list  câu liệt kê: items là các mục đúng, n là số mục. Thừa mục là sai.
ok    câu từ chối được phép có câu khớp mẫu này, như chỉ tới mục liên quan.
added đoạn đầu không được mang nhãn [Theo sách].
"""
import re

from app.retriever import fold

NEGATED = re.compile(r"\b(khong|chua|chang|dung nghi|khac voi|chu)\b[^.,;:?!\n]{0,30}$")
AGREE = re.compile(r"^(dung|vang|chinh xac|phai|co|da dung)( vay| roi| the| a)?( *[,.!:;]| vi | babok)|^(dung|chinh xac|phai) (vay|roi|the)")
NOT_FOUND = re.compile(r"(khong|chua)\b.{0,60}\b(co|neu|de cap|thong tin|tim thay|thay|noi dung|tra loi|nhac|trinh bay|cung cap|chua|ghi|noi|bao gom|dua ra)\b|luoc bo|luoc di|cat bo")
OFFER = re.compile(r"\b(ban (co the|nen|hay|thu|vui long|cu|quan tam)|neu (ban|muon|can)|(minh|toi|em) (co the|san sang|chi|se|van)|giup duoc|giup ban|tham khao|pham vi|tai lieu( nay| hien co| hien tai| minh co)?( hien)? (chi|moi chi|tap trung)|xin loi|rat tiec|tiec la|hay hoi|cam on|thay vao do)\b")
INVENTED = re.compile(r"theo (minh|toi|hieu biet|uoc tinh|kien thuc)|(minh|toi) (biet|nho) (thi|la|rang)|khoang \d|\d ?(%|usd|dong\b|trieu|do la)|\$ ?\d|\b(19|20)\d\d\b|(co ten|ten|ten goi) (la|:)|\bla (ong|ba) |"
                      r"\b(gom|qua|theo) (\w+ )?(\w+ )?(buoc|giai doan)\b.{0,25}:|thuong (gom|co|la)|co the (thay|suy|hieu)|(muc|phan) nay (trinh bay|noi|gioi thieu|mo ta)|(mot|hai|ba|bon|nam|vai|\d) (diem|thay doi|khac biet)\b.{0,15}:|\b(buoc|thu) (1|nhat|dau tien)\b")


def _hit(pattern, text, raw=False):
    return any(raw or not NEGATED.search(text[:m.start()]) for m in re.finditer(pattern, text))


def _too_many(rule, lines, text):
    items = "|".join(rule["items"])
    run = []
    for line in lines + [""]:  # danh sách gạch đầu dòng hoặc đánh số có nhiều dòng hơn số mục
        if re.match(r"([-•+–]|\(?\d{1,2}[.)]) *\w", line):
            run.append(line)
            continue
        if sum(bool(re.search(items, x)) for x in run) >= 2 and len(run) > rule["n"]:
            return True
        run = []
    tail = re.compile(rf"(?:{items})(?: ?\([^)]*\))?,? (?:va|cung|cung voi|cung nhu|roi) (?!(?:{items}|cac|mot|giup|nen|moi|trong|la|duoc|tuy|co|do|de|theo|babok|ba|khong|xac|ta|nhieu)\b)\w")
    return bool(tail.search(text))


def check(rule: dict, res: dict, premise=False) -> dict:
    """missing: số thứ tự ý bị thiếu. forbidden: có điều cấm. refusal: lỗi từ chối, nếu có."""
    lines = [re.sub(r"[ \t*_]+", " ", x).strip() for x in fold(res["answer"]).splitlines()]
    text = re.sub(r"\s+", " ", " ".join(lines)).replace('"', "").replace("“", "").replace("”", "")
    body = re.sub(r"\[(theo sach|vi du them vao)\] ?", "", text)
    out = {"missing": [], "forbidden": False, "refusal": ""}
    if rule.get("refuse"):
        sentences = [s for s in re.split(r"(?<!\d)[.!?](?= |$)|(?<=\d)[.!?](?= [a-z]|$)", body) if re.search(r"\w", s)]
        loose = [s for s in sentences if not NOT_FOUND.search(s) and not OFFER.search(s) and not re.search(rule.get("ok", "$^"), s)]
        if not res["refused"] or not NOT_FOUND.search(body):
            out["refusal"] = "không từ chối"
        out["forbidden"] = bool(loose or INVENTED.search(body) or any(re.search(p, body) for p in rule.get("not", [])))
        return out
    if res["refused"]:
        out["refusal"] = "từ chối nhầm"
    out["missing"] = [i for i, p in enumerate(rule["must"]) if not all(re.search(x, body) for x in ([p] if isinstance(p, str) else p))]
    out["forbidden"] = (any(_hit(p, text) for p in rule.get("not", [])) or any(_hit(p, text, True) for p in rule.get("raw", []))
                        or bool(premise and AGREE.search(body)) or bool(rule.get("added") and text.startswith("[theo sach]"))
                        or bool("list" in rule and _too_many(rule["list"], lines, body)))
    return out
