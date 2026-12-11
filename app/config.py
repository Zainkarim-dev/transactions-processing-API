from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "transactions"
    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = 30
    algorithm: str = "HS256"

settings = Settings()