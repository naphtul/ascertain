"""Application configuration settings."""

from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    # Database settings
    database_user: str = ""
    database_password: str = ""
    database_url: str = ""
    database_echo: bool = False

    # HuggingFace settings
    hf_api_token: Optional[str] = None
    hf_model_name: str = "google/flan-t5-base"  # Better for summarization tasks
    disable_ai_model: bool = False
    use_ai_summary: bool = True  # Toggle between AI and rule-based summaries

    # Logging settings
    log_level: str = "INFO"
    log_format: str = "json"

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
