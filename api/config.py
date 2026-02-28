"""
Application configuration — loaded from environment variables.
All secrets must be provided via .env (never hardcoded).
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str

    # Redis / Celery
    celery_broker_url: str
    celery_result_backend: str

    # Qdrant
    qdrant_host: str = "qdrant"
    qdrant_port: int = 6333
    qdrant_api_key: str
    qdrant_collection: str = "knowledge_base"

    # JWT
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480

    # LLM
    anthropic_api_key: str
    llm_model: str = "claude-sonnet-4-6"
    llm_max_tokens: int = 8192

    # Embedding
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024

    # File storage
    file_store_path: str = "/app/file_store"
    max_upload_size_mb: int = 100

    # Security
    allowed_origins: str = "http://localhost:3000"
    secret_salt: str

    # Chunking
    chunk_size: int = 512
    chunk_overlap: int = 64

    # Web search (research worker)
    search_api_key: str = ""
    search_provider: str = "brave"

    # Audit
    log_level: str = "INFO"
    audit_log_file: str = "/app/logs/audit.log"

    # Mode (enforced at startup)
    allow_egress: str = "false"

    @property
    def egress_allowed(self) -> bool:
        return self.allow_egress.lower() == "true"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]


@lru_cache
def get_settings() -> Settings:
    return Settings()
