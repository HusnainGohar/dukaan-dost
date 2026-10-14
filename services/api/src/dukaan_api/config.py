from typing import Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./dukaan.db"
    dev_admin_enabled: bool = False
    dev_admin_token: SecretStr = SecretStr("")
    dev_store_id: str = "demo-clothing"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @model_validator(mode="after")
    def restrict_demo_access(self) -> Self:
        if self.app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test or production")
        if self.dev_admin_enabled:
            if self.app_env not in {"development", "test"}:
                raise ValueError("Demo administration is not permitted in production")
            if len(self.dev_admin_token.get_secret_value()) < 32:
                raise ValueError("DEV_ADMIN_TOKEN must contain at least 32 characters")
        if not self.dev_store_id.strip():
            raise ValueError("DEV_STORE_ID must not be empty")
        return self
