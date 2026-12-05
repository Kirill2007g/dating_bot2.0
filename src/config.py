from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):

    bot_token: SecretStr
    admin_id: int
    database_url: str
    redis_url: SecretStr
    dadata_api_key: SecretStr
    dadata_secret_key: SecretStr
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()  # type: ignore[call-arg]