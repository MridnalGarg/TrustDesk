
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    LLM_PROVIDER: str = "openai-compatible"
    LLM_API_KEY: str | None = None
    LLM_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_MODEL_NAME: str = "google/gemma-4-26b-a4b-it-20260403"
    LLM_MODEL_VERSION: str = "google/gemma-4-26b-a4b-it-20260403"
    LLM_HTTP_REFERER: str | None = None
    LLM_APP_TITLE: str = "TrustDesk"
    LLM_TIMEOUT_SECONDS: float = 30.0
    LLM_MAX_RETRIES: int = 1
    TRIAGE_MAX_TICKET_CHARS: int = 12_000
    TRIAGE_PROMPT_VERSION: str = "triage-v3"
    TRIAGE_CATEGORY_CONFIDENCE_THRESHOLD: float = 0.6
    TRIAGE_INTENT_CONFIDENCE_THRESHOLD: float = 0.6
    TRIAGE_PRIORITY_CONFIDENCE_THRESHOLD: float = 0.6
    TRIAGE_OVERALL_CONFIDENCE_THRESHOLD: float = 0.5
    TRIAGE_DECISION_CONFIDENCE_HIGH_THRESHOLD: float = 0.8
    TRIAGE_EVIDENCE_STRENGTH_MIN_COVERAGE: float = 0.5
    RESPONSE_PROMPT_VERSION: str = "response-v1"
    RESPONSE_MAX_TICKET_CHARS: int = 12_000
    RESPONSE_MAX_ACTIVITIES: int = 100
    RESPONSE_MAX_KNOWLEDGE_CHUNKS: int = 8
    RESPONSE_GENERATION_MAX_RETRIES: int = 1

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    KNOWLEDGE_STORAGE_DIR: str = "storage/documents"
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    OCR_LANGUAGE: str = "eng"


settings = Settings()
