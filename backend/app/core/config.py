from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Securebox"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str
    DATABASE_URL: str = "sqlite+aiosqlite:///./securebox.db"
    OPENAI_API_KEY: str | None = None
    # Lets scans read private GitHub repositories. Never stored or sent to the browser.
    GITHUB_TOKEN: str | None = None
    # Web origins allowed to call the API from a browser.
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # The .env file sits at the repository root; the server is started from backend/.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")


settings = Settings()
