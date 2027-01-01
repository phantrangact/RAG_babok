"""Chỉ ra tầng lỗi đầu tiên của một câu trả lời: dữ liệu → R → A → G."""


def diagnose(trace: dict, index: dict, pdf_problems: set[str], gold: list[list[str]], answer_ok: bool) -> str:
    by_id = {c["id"]: c for c in index["chunks"]}
    need = {i for group in gold for i in group}
    if any(all(i not in by_id for i in g) for g in gold) or need & pdf_problems:
        return "Dữ liệu"
    got = [r["id"] for r in trace["retrieved"]]
    if not any(i in got for i in need):
        return "R"
    prompt = trace["prompt"] or ""
    if not any(f'"id": "{i}"' in prompt for i in got if i in need):
        return "A"
    return "Không lỗi" if answer_ok else "G"
