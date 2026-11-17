from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", extra="ignore")
    database_url: str = "sqlite+aiosqlite:///tasks.db"
    secret_key: SecretStr = SecretStr("secret_key")
    access_token_expire_minutes: int = 15

@lru_cache
def get_settings() -> Settings:
    return Settings()