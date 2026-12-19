from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    database_url: str
    sql_echo: bool = False
    test_database_url: str | None = None
    jwt_secret: SecretStr = Field(min_length=1)
    jwt_expire_minutes: int = Field(default=60, ge=1, le=1440)

settings = Settings()
