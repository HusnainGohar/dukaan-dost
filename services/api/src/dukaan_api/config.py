from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Reserved keys in .env are blank until configured; blank means "use the default".
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    app_env: str = "development"
    database_url: str = "sqlite:///./dukaan.db"
    dev_admin_enabled: bool = False
    dev_admin_token: SecretStr = SecretStr("")
    dev_store_id: str = "demo-clothing"
    storefront_enabled: bool = False
    storefront_store_id: str = "demo-clothing"
    chat_enabled: bool = False
    ollama_model: str = "qwen3:1.7b"
    chat_model_timeout: int = Field(default=180, ge=5, le=240)
    chat_retrieval: Literal["menu", "vector"] = "menu"
    chat_engine: Literal["backend", "n8n"] = "backend"
    embedding_provider: Literal["ollama"] = "ollama"
    embedding_model: str = "qwen3-embedding:0.6b"
    embedding_dimensions: int = Field(default=1024, ge=8, le=4096)
    n8n_assistant_url: str = ""
    n8n_assistant_secret: SecretStr = SecretStr("")
    n8n_tool_key: SecretStr = SecretStr("")
    delivery_fee_minor: int = Field(default=25000, ge=0, le=10_000_000)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    whatsapp_enabled: bool = False
    whatsapp_app_secret: SecretStr = SecretStr("")
    whatsapp_verify_token: SecretStr = SecretStr("")
    whatsapp_access_token: SecretStr = SecretStr("")
    whatsapp_phone_number_id: str = ""
    whatsapp_business_account_id: str = ""
    whatsapp_store_id: str = "demo-clothing"
    whatsapp_graph_api_version: str = ""
    whatsapp_reply_mode: str = "basic"
    whatsapp_basic_reply: str = (
        "Assalam o alaikum! Aap ka paigham mil gaya hai. "
        "Yeh sirf connection test hai; AI abhi active nahi hai."
    )
    worker_max_attempts: int = Field(default=3, ge=1, le=5)
    webhook_max_bytes: int = Field(default=262144, ge=1024, le=1048576)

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
        if not self.storefront_store_id.strip():
            raise ValueError("STOREFRONT_STORE_ID must not be empty")
        if self.storefront_enabled and self.app_env == "production":
            raise ValueError("The local storefront is not permitted in production")
        if self.chat_enabled and (not self.storefront_enabled or self.app_env == "production"):
            raise ValueError("Chat requires the local storefront outside production")
        if not self.ollama_model.strip() or len(self.ollama_model) > 100:
            raise ValueError("OLLAMA_MODEL must contain 1-100 characters")
        if not self.embedding_model.strip() or len(self.embedding_model) > 100:
            raise ValueError("EMBEDDING_MODEL must contain 1-100 characters")
        if self.chat_engine == "n8n":
            if not self.n8n_assistant_url.startswith(("http://", "https://")):
                raise ValueError("N8N_ASSISTANT_URL must be an http(s) URL")
            for name, secret in (
                ("N8N_ASSISTANT_SECRET", self.n8n_assistant_secret),
                ("N8N_TOOL_KEY", self.n8n_tool_key),
            ):
                if len(secret.get_secret_value()) < 32:
                    raise ValueError(f"{name} must contain at least 32 characters")
            if self.n8n_assistant_secret == self.n8n_tool_key:
                raise ValueError("N8N_ASSISTANT_SECRET and N8N_TOOL_KEY must differ")
        if self.whatsapp_reply_mode not in {"basic", "n8n"}:
            raise ValueError("WHATSAPP_REPLY_MODE must be basic or n8n")
        if not 1 <= len(self.whatsapp_basic_reply.strip()) <= 4096:
            raise ValueError("WHATSAPP_BASIC_REPLY must contain 1-4096 characters")
        if self.whatsapp_enabled:
            import re

            if not all(
                re.fullmatch(r"\d{1,32}", value)
                for value in (self.whatsapp_phone_number_id, self.whatsapp_business_account_id)
            ):
                raise ValueError("Configure valid WhatsApp phone and business account IDs")
            if not self.whatsapp_app_secret.get_secret_value():
                raise ValueError("WHATSAPP_APP_SECRET is required")
            if len(self.whatsapp_verify_token.get_secret_value()) < 32:
                raise ValueError("WHATSAPP_VERIFY_TOKEN must contain at least 32 characters")
            if not self.whatsapp_store_id.strip():
                raise ValueError("WHATSAPP_STORE_ID is required")
        return self
