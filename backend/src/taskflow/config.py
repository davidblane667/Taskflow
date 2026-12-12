from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", extra="ignore", env_file=".env")
    database_url: str
    secret_key: SecretStr
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    cors_origins: list[str] = ["http://localhost:3000"]
    redis_url: str
    redis_socket_timeout: float = 0.5
    redis_socket_connect_timeout: float = 0.5
    login_ip_limit: int = 20
    login_pair_limit: int = 5
    login_window_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
