from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "0.0.0.0"
    port: int = 8000
    webhook_secret: str = ""

    platform: str = "gitlab"  # gitlab | github

    gitlab_url: str = "https://gitlab.com"
    gitlab_token: str = ""

    github_token: str = ""

    ai_api_base: str = "https://api.deepseek.com/v1"
    ai_api_key: str = ""
    ai_model: str = "deepseek-chat"

    feishu_webhook_url: str = ""

    max_diff_chars: int = 80000
    review_language: str = "zh"


settings = Settings()
