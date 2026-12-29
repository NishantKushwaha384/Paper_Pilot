from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_prefix="PAPERPILOT_",
    )

    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'paperpilot.db').as_posix()}"
    upload_dir: Path = BACKEND_DIR / "data" / "uploads"
    max_upload_mb: int = 25
    chunk_words: int = 220
    chunk_overlap: int = 40
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "llama3.1:8b"
    llm_api_key: str = ""
    fast_llm_base_url: str = ""
    fast_llm_model: str = ""
    fast_llm_api_key: str = ""
    max_context_words: int = 6000
    auth_required: bool = False
    auth_password: str = ""
    auth_secret: str = ""
    auth_cookie_secure: bool = False

    @model_validator(mode="after")
    def validate_auth_settings(self) -> "Settings":
        if bool(self.auth_password) != bool(self.auth_secret):
            raise ValueError("PAPERPILOT_AUTH_PASSWORD and PAPERPILOT_AUTH_SECRET must be set together.")
        if self.auth_required and not self.auth_enabled:
            raise ValueError("Authentication is required, but its password and signing secret are missing.")
        if self.auth_required and len(self.auth_password) < 20:
            raise ValueError("PAPERPILOT_AUTH_PASSWORD must be at least 20 characters when auth is required.")
        if self.auth_required and len(self.auth_secret) < 32:
            raise ValueError("PAPERPILOT_AUTH_SECRET must be at least 32 characters when auth is required.")
        return self

    @property
    def auth_enabled(self) -> bool:
        return bool(self.auth_password and self.auth_secret)

    @property
    def index_dir(self) -> Path:
        return self.upload_dir.parent / "vector_indexes"


@lru_cache
def get_settings() -> Settings:
    return Settings()
