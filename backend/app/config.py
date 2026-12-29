from functools import lru_cache
from pathlib import Path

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

    @property
    def index_dir(self) -> Path:
        return self.upload_dir.parent / "vector_indexes"


@lru_cache
def get_settings() -> Settings:
    return Settings()
