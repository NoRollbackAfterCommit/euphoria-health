from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EH_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres@localhost:5432/euphoria"
    jwt_secret: str = "dev-only-change-me"
    jwt_ttl_minutes: int = 60 * 12
    # In development every one-time code is accepted if it equals this value.
    dev_otp_code: str = "123456"
    cors_origins: str = "*"
    # Local model gateway: "stub" (deterministic, no model) or "ollama".
    ai_backend: str = "stub"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "gemma3:4b"


settings = Settings()
