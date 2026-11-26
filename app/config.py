from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Hospital AI Receptionist"
    app_env: str = "development"

    openai_api_key: str
    openai_model: str = "gpt-4.1-mini"

    database_url: str = "sqlite:///./hospital.db"

    max_conversation_messages: int = 20

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()