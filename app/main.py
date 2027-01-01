import secrets
from functools import lru_cache
from pathlib import Path

import pymupdf
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, field_validator

from .auth import DOC_SCOPE, PDF_SCOPE, create_token, limited_user, pdf_reader
from .config import Settings
from .generators import LLMError
from .limits import RateLimiter
from .pipeline import Pipeline
from .retriever import SearchUnavailable


class ChatRequest(BaseModel):
    question: str = Field(max_length=Settings.max_question_chars, description="Câu hỏi về chương 1 của BABOK v3")
    conversation_id: str | None = Field(None, max_length=64, pattern=r"^[\w-]+$", description="Gửi lại để hỏi nối tiếp")

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Câu hỏi không được để trống")
        return v.strip()


class AnswerPart(BaseModel):
    text: str
    label: str | None
    chunk_ids: list[str]


class Source(BaseModel):
    chunk_id: str
    section: str
    title: str
    pdf_pages: list[int]
    book_pages: str | None
    label: str


class RetrievedChunk(Source):
    rank: int | None
    score: float | None


class Usage(BaseModel):
    input_tokens: int
    output_tokens: int


class Versions(BaseModel):
    generator: str
    model: str | None
    prompt: str
    index: str


class ChatResponse(BaseModel):
    answer: str
    refused: bool
    parts: list[AnswerPart]
    citations: list[Source]
    chunks: list[RetrievedChunk]
    latency_ms: int
    usage: Usage
    versions: Versions
    conversation_id: str
    request_id: str


def create_app(settings: Settings | None = None, generator=None) -> FastAPI:
    s = settings or Settings()
    if not s.jwt_secret:
        if s.app_env != "dev":
            raise RuntimeError("Cần đặt JWT_SECRET khi APP_ENV khác dev")
        s.jwt_secret = secrets.token_hex(32)
    app = FastAPI(title="BABOK chương 1: chatbot RAG", version="1.0.0")
    app.state.settings, app.state.pipeline = s, Pipeline(s, generator)
    app.state.limiter = RateLimiter(s.rate_limit)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        if not request.url.path.startswith(("/docs", "/openapi")):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        return response

    @app.exception_handler(LLMError)
    async def llm_error(_, e: LLMError):
        return JSONResponse({"detail": {"code": e.code, "message": f"{e}. Vui lòng thử lại sau."}},
                            504 if e.code == "llm_timeout" else 503)

    @app.exception_handler(SearchUnavailable)
    async def search_error(_, e):
        return JSONResponse({"detail": {"code": "search_unavailable",
                                        "message": "Kho tài liệu tạm thời không dùng được. Vui lòng thử lại sau."}}, 503)

    @app.get("/health")
    def health():
        return {"status": "ok", "versions": app.state.pipeline.versions(app.state.pipeline.store.current().version)}

    @app.post("/v1/chat", response_model=ChatResponse)
    def chat(body: ChatRequest, user: str = Depends(limited_user)):
        return app.state.pipeline.ask(user, body.question, body.conversation_id)

    @lru_cache(8)
    def render(page: int) -> bytes:
        with pymupdf.open(s.pdf_path) as doc:
            return doc[page - 1].get_pixmap(dpi=110).tobytes("png")

    @app.get("/v1/pages/{page}")
    def pdf_page(page: int, _: str = Depends(pdf_reader)):
        if not 1 <= page <= 8:
            raise HTTPException(404, {"code": "not_found", "message": "Không có trang này"})
        return Response(render(page), media_type="image/png")

    if s.app_env == "dev":
        @app.post("/v1/dev/token")
        def dev_token():
            """Chỉ có ở môi trường dev: cấp mã cho giao diện thử. Người chạy dev đã có PDF trên máy nên được xem trang gốc."""
            return {"token": create_token(s.jwt_secret, "dev-" + secrets.token_hex(4), [DOC_SCOPE, PDF_SCOPE])}

    static = Path(__file__).parent / "static"

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(static / "index.html")

    @app.get("/app.js", include_in_schema=False)
    def js():
        return FileResponse(static / "app.js", media_type="text/javascript")

    return app
