from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_env: str = "development"
    demo_mode: bool = True
    database_url: str = "postgresql://postgres:postgres@localhost:5432/crashlink"
    gemini_api_key: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""

    class Config:
        env_file = ".env"

settings = Settings()