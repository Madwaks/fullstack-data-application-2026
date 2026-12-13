from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    sql_echo: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    
    JWT_SECRET : str
    JWT_EXPIRE_MINUTES : int


settings = Settings()