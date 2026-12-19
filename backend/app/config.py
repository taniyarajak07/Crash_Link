from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env", extra="ignore"
    )

    app_env: str = "development"
    demo_mode: bool = True
    database_url: str = "postgresql://postgres:postgres@localhost:5432/crashlink"
    gemini_api_key: str = ""
    ors_api_key: str = Field(default="", repr=False)
    twilio_account_sid: str = ""
    twilio_auth_token: str = Field(default="", repr=False)
    twilio_from_number: str = ""
    twilio_trial: bool = True
    alert_cooldown_seconds: int = Field(default=300, ge=0)
    demo_sms_to: str = Field(default="", pattern=r"^(?:\+[1-9][0-9]{7,14})?$", repr=False)


settings = Settings()
