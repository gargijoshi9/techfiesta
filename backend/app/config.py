from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    VIGIL_ENV: str = "development"
    VIGIL_DB_URL: str = f"sqlite:///{(BASE_DIR / 'vigil.db').as_posix()}"
    VIGIL_WEIGHTS_DIR: Path = BASE_DIR.parent / "weights"
    VIGIL_DATA_DIR: Path = BASE_DIR.parent / "data"
    VIGIL_STORAGE_DIR: Path = BASE_DIR.parent / "storage"
    VIGIL_MODEL_WEIGHTS: str = "densenet121-res224-chex"
    VIGIL_BYPASS_CAP: int = 2
    VIGIL_FLAG_THRESHOLD: float = 0.50
    VIGIL_MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024
    VIGIL_MAX_IMAGE_PIXELS: int = 25_000_000
    VIGIL_MIN_IMAGE_DIM: int = 64
    VIGIL_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.VIGIL_CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
settings.VIGIL_WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
(settings.VIGIL_STORAGE_DIR / "uploads").mkdir(parents=True, exist_ok=True)
(settings.VIGIL_STORAGE_DIR / "heatmaps").mkdir(parents=True, exist_ok=True)
(settings.VIGIL_DATA_DIR / "samples").mkdir(parents=True, exist_ok=True)
(settings.VIGIL_DATA_DIR / "reference").mkdir(parents=True, exist_ok=True)
(settings.VIGIL_DATA_DIR / "evaluation").mkdir(parents=True, exist_ok=True)
