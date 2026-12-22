from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    nexis_database_url: str = "sqlite:///./nexis.db"
    nexis_secret_key: str = "unsafe-development-only-change-me"
    nexis_token_minutes: int = 60
    nexis_openai_api_key: str = ""
    nexis_openai_model: str = "gpt-4.1-mini"
    nexis_allow_docker: bool = False
    nexis_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Create tables at startup instead of Alembic. Keep False in real runs;
    # devs who want the old auto-create convenience set NEXIS_AUTO_CREATE=true.
    nexis_auto_create: bool = False
    # Login brute-force throttling (per client IP).
    nexis_login_max_attempts: int = 5
    nexis_login_window_seconds: int = 300

settings = Settings()