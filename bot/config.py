from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

ROOT_ENV = Path(__file__).resolve().parents[1] / ".env"   # <-- абсолютный путь

class Settings(BaseSettings):
    bot_token: str = Field(..., alias="BOT_TOKEN")
    database_path: Path = Field(Path("storage") / "bot.sqlite3", alias="DATABASE_PATH")
    payment_provider_token: Optional[str] = Field(default=None, alias="PAYMENT_PROVIDER_TOKEN")
    data_dir: Path = Field(default=Path("storage"))
    free_daily_requests: int = Field(default=5)
    premium_daily_requests: int = Field(default=20)
    block_duration_minutes: int = Field(default=5)

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV),            # <-- используем абсолютный .env
        env_file_encoding="utf-8",
        populate_by_name=True,
    )

    @property
    def database_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.database_path.as_posix()}"

@lru_cache
def get_settings() -> Settings:
    s = Settings()
    dd = s.data_dir if s.data_dir.is_absolute() else (Path.cwd() / s.data_dir).resolve()
    dd.mkdir(parents=True, exist_ok=True)
    object.__setattr__(s, "data_dir", dd)
    dbp = s.database_path if s.database_path.is_absolute() else (Path.cwd() / s.database_path).resolve()
    dbp.parent.mkdir(parents=True, exist_ok=True)
    object.__setattr__(s, "database_path", dbp)
    return s
