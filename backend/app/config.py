from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr = SecretStr("")
    supabase_url: str = ""
    kroger_client_id: SecretStr = SecretStr("")
    kroger_client_secret: SecretStr = SecretStr("")
    fdc_api_key: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = DEFAULT_GEMINI_MODEL
    gemini_daily_calls: int = 200
    allowed_origin: str = "http://localhost:3000"

    @field_validator("gemini_model")
    @classmethod
    def blank_means_default(cls, value: str) -> str:
        return value or DEFAULT_GEMINI_MODEL
