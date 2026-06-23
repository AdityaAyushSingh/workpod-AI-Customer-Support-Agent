"""Central, env-driven configuration (pydantic-settings).

All tunables — LLM, auth, CORS, rate limits, and the *policy / fraud thresholds* — live
here so behaviour can be changed without touching business logic. Importing this module
is side-effect free; call `get_settings()` for a cached singleton.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # ---- App ----------------------------------------------------------------
    app_name: str = "AI Refund Agent"
    environment: str = "development"

    # ---- Persistence --------------------------------------------------------
    # "sqlite" → persistent file-based DB (default); "memory" → ephemeral (tests).
    store_backend: str = "sqlite"
    sqlite_path: str = "data/refund_agent.db"

    # ---- LLM (Groq, OpenAI-compatible) -------------------------------------
    groq_api_key: str = ""
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "llama-3.3-70b-versatile"
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 1
    llm_temperature: float = 0.2

    # ---- Admin auth ---------------------------------------------------------
    admin_email: str = "admin@refundagent.io"
    admin_password: str = "admin12345"
    jwt_secret: str = "change-me-in-production-please-32chars-min"
    jwt_expire_minutes: int = 120

    # ---- Server / security gate --------------------------------------------
    # NoDecode: keep pydantic-settings from JSON-parsing the env value so a plain
    # comma-separated string (e.g. "http://a,http://b") is accepted by the validator below.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    rate_limit_per_minute: int = 60
    login_max_attempts: int = 5
    max_message_chars: int = 2000

    # ---- Voice (optional) ---------------------------------------------------
    voice_provider: str = "web_speech"
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    openai_api_key: str = ""
    openai_realtime_model: str = "gpt-4o-realtime-preview"
    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""

    # ---- Policy thresholds --------------------------------------------------
    refund_window_days: int = 30
    max_refunds: int = 2
    refund_window_months: int = 6
    high_value_threshold: float = 500.0

    # ---- Fraud / karma thresholds ------------------------------------------
    # Karma bands (0-100)
    karma_trusted_floor: float = 75.0
    karma_neutral_floor: float = 40.0
    karma_risky_floor: float = 15.0  # below this => BLOCKED
    # Fraud-risk bands (0-1)
    fraud_low_ceiling: float = 0.34
    fraud_high_floor: float = 0.66
    # Velocity-spike: more than N refund requests within the window (seconds)
    velocity_window_seconds: int = 300
    velocity_spike_count: int = 3

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v: object) -> object:
        """Accept a comma-separated string from the env."""
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def llm_configured(self) -> bool:
        return bool(self.groq_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
