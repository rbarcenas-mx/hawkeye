from pathlib import Path
from pydantic_settings import BaseSettings

from hawkeye.domain.services import SearchProfile


class Settings(BaseSettings):
    """Application settings loaded from environment or .env file.

    Secrets are resolved by `hawkeye.adapters.secrets` first (Windows Credential
    Manager / keyring, then ~/.hawkeye/.env). This module declares the fallback
    values and paths expected by that adapter.
    """

    # Database
    hawkeye_home: Path = Path.home() / ".hawkeye"
    db_path: Path = Path.home() / ".hawkeye" / "hawkeye.db"
    backup_dir: Path = Path.home() / ".hawkeye" / "backups"

    # Mercado Libre
    ml_site_id: str = "MLM"
    ml_client_id: str | None = None
    ml_client_secret: str | None = None
    ml_redirect_uri: str = "http://localhost:8000/auth/callback"

    # Application
    default_threshold: float = 30.0
    default_frequency_days: int = 1
    log_level: str = "INFO"

    # Targeted search (Liverpool): every brand x garment pair is one search query
    search_brands: list[str] = ["original penguin", "abercrombie", "calvin klein"]
    search_garments: list[str] = ["pantalon chino", "pantalon tech", "playera punto", "sueter punto"]
    candidate_threshold: float = 40.0

    # Dashboard
    host: str = "127.0.0.1"
    port: int = 8000

    model_config = {"env_file": str(Path.home() / ".hawkeye" / ".env"), "extra": "ignore"}

    def search_profile(self) -> SearchProfile:
        return SearchProfile(self.search_brands, self.search_garments, self.candidate_threshold)

    def model_post_init(self, __context: object) -> None:
        # Ensure directories exist at runtime
        self.hawkeye_home.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    return Settings()


def db_url(settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    return f"sqlite:///{settings.db_path}"
