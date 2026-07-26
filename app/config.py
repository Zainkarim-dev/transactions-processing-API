try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings

class Settings(BaseSettings):
    app_name: str = "transactions"
    database_url: str = "postgresql+asyncpg://postgres:Zainmomo10@localhost:5433/transactions"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "change-this-secret"
    access_token_expire_minutes: int = 30
    algorithm: str = "HS256"

settings = Settings()