"""Luồng xử lý một câu hỏi: chặn đầu vào → tìm đoạn → ghép prompt → tạo câu trả lời → kiểm tra đầu ra → ghi vết."""
import re
import threading
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timezone

from .config import Settings
from .generators import GENERATORS, NOT_FOUND, Draft, LLMError, Part
from .guards import check_answer, check_question, copied_runs
from .logs import TraceLog
from .prompt import LABELS, PROMPT_VERSION, build_user_prompt
from .retriever import RetrieverStore, SearchUnavailable, fold

CONVENTION_ID = "f-conv"  # quy ước nguồn, luôn đi kèm để mô hình hiểu nhãn
FOLLOW_UP = re.compile(r"\b(no|cai do|cai nay|dieu do|phan do|muc do|linh vuc do|viec do|vay con|con)\b")


class Conversations:
    """Lịch sử hội thoại trong bộ nhớ. Khóa gồm cả người dùng, nên không ai đọc được của người khác."""

    def __init__(self, limit: int = 1000):
        self.data, self.limit, self.lock = OrderedDict(), limit, threading.Lock()

    def get(self, user: str, cid: str) -> list[dict]:
        with self.lock:
            return list(self.data.get((user, cid), ([], set()))[0])

    def copied(self, user: str, cid: str) -> set[tuple]:
        """Phần tài liệu đã chép trong cả hội thoại, kể cả các lượt không còn trong lịch sử."""
        with self.lock:
            return set(self.data.get((user, cid), ([], set()))[1])

    def add(self, user: str, cid: str, question: str, answer: str, copied: set[tuple]) -> None:
        with self.lock:
            turns, old = self.data.pop((user, cid), ([], set()))
            self.data[(user, cid)] = (turns + [{"q": question, "a": answer}])[-4:], old | copied
            while len(self.data) > self.limit:
                self.data.popitem(last=False)


class Pipeline:
    def __init__(self, settings: Settings, generator=None):
        self.s = settings
        self.store = RetrieverStore(settings.index_path)
        self.generator = generator or GENERATORS[settings.generator](settings)
        self.conversations = Conversations()
        self.log = TraceLog(settings.log_path, settings.log_days)
        self.log.purge()

    def versions(self, index_version: str | None) -> dict:
        return {"generator": self.s.generator, "model": self.s.model if self.s.generator == "claude" else None,
                "prompt": PROMPT_VERSION, "index": index_version}

    def select(self, chunks: list[dict]) -> tuple[list[dict], list[str]]:
        """Giữ đoạn theo thứ hạng cho đến khi đầy. Đoạn hạng 1 luôn được giữ."""
        kept, dropped, used = [], [], 0
        for c in chunks:
            if kept and used + len(c["text"]) > self.s.max_context_chars:
                dropped.append(c["id"])
            else:
                kept.append(c)
                used += len(c["text"])
        return kept, dropped

    def ask(self, user: str, question: str, conversation_id: str | None = None) -> dict:
        t0 = time.perf_counter()
        cid = conversation_id or uuid.uuid4().hex
        trace = {"request_id": uuid.uuid4().hex, "time": datetime.now(timezone.utc).isoformat(), "user": user,
                 "conversation_id": cid, "question": question, "retrieved": [], "dropped": [], "prompt": None,
                 "answer": None, "error": None, "versions": self.versions(None)}
        try:
            r = self.store.current()
            trace["versions"] = self.versions(r.version)
            turns = self.conversations.get(user, cid)
            found, usage = [], {"input_tokens": 0, "output_tokens": 0}
            blocked = check_question(question)
            if blocked:
                draft = Draft(refused=True, parts=[Part(text=blocked, source="added", chunk_ids=[])])
            else:
                follow = turns and FOLLOW_UP.search(fold(question))
                trace["search_query"] = f"{turns[-1]['q']} {question}" if follow else question
                k = len(r.chunks) if self.s.context_mode == "full" else self.s.top_k
                found = r.search(trace["search_query"], k)
                trace["retrieved"] = [{"id": c["id"], "rank": c["rank"], "score": c["score"]} for c in found]
                kept, trace["dropped"] = (found, []) if self.s.context_mode == "full" else self.select(found)
                conv = r.get(CONVENTION_ID)
                context = kept + ([conv] if conv and all(c["id"] != CONVENTION_ID for c in kept) else [])
                trace["prompt"] = build_user_prompt(question, context)
                history = [m for t in turns for m in ({"role": "user", "content": t["q"]}, {"role": "assistant", "content": t["a"]})]
                draft, usage = self.generator.generate(trace["prompt"], history, kept)
                found = context
            result = self.compose(draft, found, r, question, self.conversations.copied(user, cid))
            trace["answer"], trace["refused"], trace["usage"] = result["answer"], result["refused"], usage
            self.conversations.add(user, cid, question, result["answer"], copied_runs(result["answer"], r.chunks))
            result |= {"request_id": trace["request_id"], "conversation_id": cid, "usage": usage,
                       "versions": trace["versions"]}
            return result | {"latency_ms": round((time.perf_counter() - t0) * 1000)}
        except (LLMError, SearchUnavailable) as e:
            trace["error"] = {"code": getattr(e, "code", "search_unavailable"), "detail": str(e)}
            raise
        finally:
            trace["latency_ms"] = round((time.perf_counter() - t0) * 1000)
            self.log.write(trace)

    def compose(self, draft: Draft, context: list[dict], r, question: str = "", copied: set[tuple] = frozenset()) -> dict:
        """Nguồn và nhãn do code quyết định: bỏ id không có trong prompt, nhãn lấy từ chính đoạn được trích."""
        by_id, parts, cited = {c["id"]: c for c in context}, [], OrderedDict()
        for p in draft.parts:
            ids = [i for i in dict.fromkeys(p.chunk_ids) if i in by_id]
            if not ids and not draft.refused:
                continue  # ý không có căn cứ thì không hiển thị
            for i in ids:
                cited[i] = by_id[i]
            source = None
            if ids:  # chỉ cần một căn cứ là phần thêm vào thì cả ý mang nhãn đó
                source = "book" if p.source == "book" and all(by_id[i]["source"] == "book" for i in ids) else "added"
            parts.append({"text": p.text.strip(), "label": LABELS.get(source), "chunk_ids": ids})
        refused = draft.refused
        if not parts:
            refused, parts = True, [{"text": NOT_FOUND, "label": None, "chunk_ids": []}]
        gaps = [] if refused else [m.strip(" .") for m in draft.missing if m.strip(" .")]
        if gaps:  # câu do code viết. Tên phần thiếu quá dài hoặc có số lạ thì có thể chứa nội dung bịa, nên không hiển thị
            safe = all(len(m) <= 120 and set(re.findall(r"\d+", m)) <= set(re.findall(r"\d+", question)) for m in gaps)
            what = f"về: {'; '.join(gaps)}" if safe else "cho phần còn lại của câu hỏi"
            parts.append({"text": f"Tài liệu không có thông tin {what}.", "label": None, "chunk_ids": []})
        answer = "\n\n".join(f"[{p['label']}] {p['text']}" if p["label"] else p["text"] for p in parts)
        blocked = check_answer(answer, r.chunks, copied)
        if blocked:
            refused, answer, cited = True, blocked, {}
            parts = [{"text": blocked, "label": None, "chunk_ids": []}]
        keys = ("section", "title", "pdf_pages", "book_pages")
        return {"answer": answer, "refused": refused, "parts": parts,
                "citations": [{"chunk_id": i, "label": LABELS[c["source"]], **{k: c[k] for k in keys}} for i, c in cited.items()],
                "chunks": [{"chunk_id": c["id"], "rank": c.get("rank"), "score": c.get("score"), "label": LABELS[c["source"]],
                            **{k: c[k] for k in keys}} for c in context]}
