from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: SecretStr = SecretStr("")
    kroger_client_id: SecretStr = SecretStr("")
    kroger_client_secret: SecretStr = SecretStr("")
    fdc_api_key: SecretStr = SecretStr("")
