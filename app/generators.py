"""Hai cách tạo câu trả lời, cùng trả về (bản nháp, số token)."""
import json
from typing import Literal

import anthropic
from pydantic import BaseModel, ValidationError

from .config import Settings
from .prompt import SCHEMA, SYSTEM

NOT_FOUND = "Tài liệu không có thông tin này."


class LLMError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code


class Part(BaseModel):
    text: str
    source: Literal["book", "added"]
    chunk_ids: list[str]


class Draft(BaseModel):
    refused: bool
    parts: list[Part]
    missing: list[str] = []  # phần câu hỏi mà tài liệu không có


class ClaudeGenerator:
    def __init__(self, s: Settings):
        self.s = s
        self.client = None

    def generate(self, prompt: str, history: list[dict], chunks: list[dict]) -> tuple[Draft, dict]:
        try:
            if self.client is None:
                self.client = anthropic.Anthropic(
                    timeout=self.s.llm_timeout, max_retries=self.s.llm_max_retries,
                    **({"base_url": self.s.llm_base_url, "api_key": "stub"} if self.s.llm_base_url else {}))
            for attempt in range(2):
                r = self.client.beta.messages.create(
                    model=self.s.model, max_tokens=16000,
                    # Nếu bộ lọc an toàn từ chối nhầm, API tự chạy lại bằng mô hình dự phòng.
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                    system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
                    messages=[*history, {"role": "user", "content": prompt}],
                    output_config={"effort": self.s.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                )
                if r.stop_reason != "schema_enforcement_failed":
                    break
        except anthropic.APITimeoutError as e:
            raise LLMError("llm_timeout", "Dịch vụ LLM phản hồi quá lâu") from e
        except anthropic.RateLimitError as e:
            raise LLMError("llm_rate_limited", "Dịch vụ LLM đang quá tải") from e
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
            raise LLMError("llm_auth", "Chưa đăng nhập hoặc khóa LLM không hợp lệ") from e
        except anthropic.APIStatusError as e:
            raise LLMError("llm_error", f"Dịch vụ LLM báo lỗi {e.status_code}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("llm_unreachable", "Không kết nối được dịch vụ LLM") from e
        except (anthropic.AnthropicError, TypeError) as e:  # SDK báo lỗi khi không tìm thấy khóa nào
            raise LLMError("llm_auth", "Chưa cấu hình khóa LLM") from e
        usage = {"input_tokens": r.usage.input_tokens + (r.usage.cache_read_input_tokens or 0)
                 + (r.usage.cache_creation_input_tokens or 0), "output_tokens": r.usage.output_tokens}
        if r.stop_reason == "refusal":
            return Draft(refused=True, parts=[Part(text="Tôi không thể trả lời câu hỏi này.", source="added", chunk_ids=[])]), usage
        if r.stop_reason != "end_turn":
            raise LLMError("llm_bad_output", f"Câu trả lời không hoàn chỉnh ({r.stop_reason})")
        try:
            return Draft.model_validate(json.loads("".join(b.text for b in r.content if b.type == "text"))), usage
        except (ValueError, ValidationError) as e:
            raise LLMError("llm_bad_output", "Câu trả lời sai cấu trúc") from e


class ExtractiveGenerator:
    """Trích nguyên đoạn đứng đầu. Không hiểu câu hỏi, nên không bác được tiền đề sai."""

    MIN_COVERAGE = 0.42

    def __init__(self, s: Settings):
        pass

    def generate(self, prompt, history, chunks) -> tuple[Draft, dict]:
        usage = {"input_tokens": 0, "output_tokens": 0}
        if not chunks or max(c["coverage"] for c in chunks) < self.MIN_COVERAGE:
            return Draft(refused=True, parts=[Part(text=NOT_FOUND, source="added", chunk_ids=[])]), usage
        keep = [c for c in chunks if c["score"] >= 0.8 * chunks[0]["score"]][:2]
        return Draft(refused=False, parts=[Part(text=c["text"], source=c["source"], chunk_ids=[c["id"]]) for c in keep]), usage


GENERATORS = {"claude": ClaudeGenerator, "extractive": ExtractiveGenerator}
