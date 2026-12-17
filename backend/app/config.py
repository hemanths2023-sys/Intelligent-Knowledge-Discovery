"""Application configuration and secure environment management."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import dotenv_values, load_dotenv, set_key

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
ENV_PATH = ROOT_DIR / ".env"

# Load root .env if present, then backend/.env as fallback
if ENV_PATH.exists():
    load_dotenv(ENV_PATH, override=False)
elif (BACKEND_DIR / ".env").exists():
    ENV_PATH = BACKEND_DIR / ".env"
    load_dotenv(ENV_PATH, override=False)


class Settings:
    """Mutable runtime settings backed by environment variables and .env."""

    def __init__(self) -> None:
        self.data_dir = BACKEND_DIR / "data"
        self.upload_dir = self.data_dir / "uploads"
        self.vector_dir = self.data_dir / "vectors"
        self.report_dir = self.data_dir / "reports"
        self.graph_path = self.data_dir / "knowledge_graph.json"
        self.db_path = self.data_dir / "ikd.db"
        self.sample_dir = ROOT_DIR / "sample_dataset"

        for directory in (self.data_dir, self.upload_dir, self.vector_dir, self.report_dir):
            directory.mkdir(parents=True, exist_ok=True)

        self.reload()

    def reload(self) -> None:
        if ENV_PATH.exists():
            values = dotenv_values(ENV_PATH)
            for k, v in values.items():
                if v is not None and k not in os.environ:
                    os.environ[k] = v

        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        self.max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "25"))
        self.chunk_size: int = int(os.getenv("CHUNK_SIZE", "750"))
        self.chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "150"))
        self.embedding_model: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip() or "all-MiniLM-L6-v2"
        self.spark_enabled: bool = os.getenv("SPARK_ENABLED", "false").lower() == "true"
        raw_origins = os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        )
        self.allowed_origins: list[str] = [o.strip() for o in raw_origins.split(",") if o.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and len(self.gemini_api_key) >= 10)

    def masked_api_key(self) -> str:
        if not self.gemini_api_key:
            return ""
        if len(self.gemini_api_key) <= 8:
            return "****"
        return f"{self.gemini_api_key[:4]}...{self.gemini_api_key[-4:]}"

    def update_env(self, updates: dict[str, str]) -> None:
        """Persist safe configuration changes into root .env without exposing secrets."""
        if not ENV_PATH.exists():
            ENV_PATH.write_text("", encoding="utf-8")
        for key, value in updates.items():
            set_key(str(ENV_PATH), key, str(value))
            os.environ[key] = str(value)
        self.reload()


settings = Settings()
