from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    test_database_url: str = "postgresql+psycopg://gearshare:gearshare_secret@db:5432/gearshare_test"
    sql_echo: bool = False
    jwt_secret: str
    jwt_expire_minutes: int = 60

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()