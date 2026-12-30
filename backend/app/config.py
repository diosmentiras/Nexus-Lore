"""Nexus-Lore 应用配置"""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ---- Database ----
    database_url: str = "sqlite+aiosqlite:///./data/dev.db"

    # ---- AI Provider ----
    ai_provider: str = "ollama"
    ai_api_key: str | None = None
    ai_endpoint: str = "http://localhost:11434"
    ai_model: str = "auto"

    # ---- App ----
    app_name: str = "Nexus-Lore API"
    debug: bool = False
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
