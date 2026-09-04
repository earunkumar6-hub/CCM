from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    database_url: str = "sqlite:///./ccm.db"
    storage_path: str = "./storage"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173"
    app_auth_username: str = "admin"
    app_auth_password: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
