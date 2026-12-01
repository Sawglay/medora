"""Application configuration. All secrets come from environment variables."""
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://medora:medora@localhost:5432/medora"

    jwt_secret: str = "change-me-in-env-file-at-least-32-characters"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    login_max_failures: int = 5
    login_lock_minutes: int = 10

    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    hospital_timezone: str = "Asia/Bangkok"

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "medora-graph"
    neo4j_enabled: bool = True

    openai_api_key: str = ""
    openai_base_url: str = ""
    # gpt-4o-mini shuts down on 2027-01-14; OpenAI names gpt-6-luna as its replacement.
    openai_model: str = "gpt-6-luna"
    openai_temperature: float | None = None  # newer models may reject this, so it is sent only when set
    openai_timeout_seconds: float = 30.0
    ai_max_tool_rounds: int = 6
    ai_history_messages: int = 60

    conversation_retention_hours: int = 24
    knowledge_base_dir: str = Field(default="")

    @field_validator("openai_temperature", mode="before")
    @classmethod
    def blank_temperature_is_unset(cls, value):
        return None if value == "" else value

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.hospital_timezone)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
