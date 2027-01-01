import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = Path(os.getenv("RAG_DATA_DIR") or ROOT / "data")  # CI đổi sang tests/du-lieu-mau hoặc kho dữ liệu riêng


@dataclass
class Settings:
    app_env: str = os.getenv("APP_ENV", "dev")
    jwt_secret: str = os.getenv("JWT_SECRET", "")
    # claude: Claude viết câu trả lời. extractive: trích nguyên đoạn, không dùng LLM, chỉ để so sánh.
    generator: str = os.getenv("GENERATOR", "claude")
    model: str = os.getenv("MODEL", "claude-opus-5-6")
    effort: str = os.getenv("EFFORT", "low")
    llm_timeout: float = float(os.getenv("LLM_TIMEOUT", "30"))
    llm_max_retries: int = int(os.getenv("LLM_MAX_RETRIES", "2"))
    llm_base_url: str | None = os.getenv("LLM_BASE_URL") or None
    context_mode: str = os.getenv("CONTEXT_MODE", "rag")  # rag hoặc full (đưa cả tài liệu vào prompt)
    top_k: int = int(os.getenv("TOP_K", "5"))
    max_context_chars: int = int(os.getenv("MAX_CONTEXT_CHARS", "8000"))
    max_question_chars: int = 1000
    rate_limit: int = int(os.getenv("RATE_LIMIT", "5"))  # câu hỏi/phút/người, 0 là tắt
    log_days: int = int(os.getenv("LOG_DAYS", "30"))
    corpus_path: Path = DATA / "corpus/chuong-1.md"
    index_path: Path = DATA / "index/chuong-1.json"
    pdf_path: Path = DATA / "source/BABOK-v3-Chuong-1-ban-co-dong-edtech.pdf"
    log_path: Path = ROOT / "logs/traces.jsonl"
