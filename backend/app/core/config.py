from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


# backend/app/core/config.py -> parents[3] is the repository root
REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "backend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    VIGIL_ENV: str = "development"
    VIGIL_DATA_DIR: Path = REPO_ROOT / "data"
    VIGIL_DB_URL: str = f"sqlite:///{(REPO_ROOT / 'data' / 'database' / 'vigil.db').as_posix()}"
    VIGIL_WEIGHTS_DIR: Path = REPO_ROOT / "data" / "weights"
    VIGIL_UPLOADS_DIR: Path = REPO_ROOT / "data" / "uploads"
    VIGIL_HEATMAPS_DIR: Path = REPO_ROOT / "data" / "heatmaps"
    VIGIL_MODEL_WEIGHTS: str = "densenet121-res224-chex"
    VIGIL_SECONDARY_RESNET: bool = True
    VIGIL_EFFICIENTNET_CHECKPOINT: Path | None = None
    VIGIL_MODEL_DISAGREEMENT: float = Field(default=0.25, gt=0, le=1)
    VIGIL_BYPASS_CAP: int = Field(default=2, ge=0, le=12)
    VIGIL_WAIT_PROTECTION_SECONDS: int = Field(default=600, ge=1, le=86400)
    VIGIL_FLAG_THRESHOLD: float = Field(default=0.50, gt=0, lt=1)
    VIGIL_MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024
    VIGIL_MAX_IMAGE_PIXELS: int = 25_000_000
    VIGIL_MIN_IMAGE_DIM: int = 64
    VIGIL_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.VIGIL_CORS_ORIGINS.split(",") if o.strip()]

    def ensure_runtime_dirs(self) -> None:
        for d in (
            self.VIGIL_DATA_DIR / "samples",
            self.VIGIL_DATA_DIR / "reference",
            self.VIGIL_DATA_DIR / "evaluation",
            self.VIGIL_DATA_DIR / "database",
            self.VIGIL_WEIGHTS_DIR,
            self.VIGIL_UPLOADS_DIR,
            self.VIGIL_HEATMAPS_DIR,
        ):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_runtime_dirs()
