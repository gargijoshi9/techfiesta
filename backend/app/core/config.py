import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# backend/app/core/config.py -> parents[3] is the repository root
REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "backend"
DEFAULT_SQLITE_URL = f"sqlite:///{(REPO_ROOT / 'data' / 'database' / 'vigil.db').as_posix()}"


def normalize_db_url(url: str) -> str:
    """Convert postgres:// or postgresql:// URLs to SQLAlchemy's psycopg 3 dialect."""
    trimmed = url.strip()
    if trimmed.startswith("postgres://"):
        return "postgresql+psycopg://" + trimmed[len("postgres://"):]
    if trimmed.startswith("postgresql://"):
        return "postgresql+psycopg://" + trimmed[len("postgresql://"):]
    return trimmed


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    VIGIL_ENV: str = "development"
    VIGIL_DATA_DIR: Path = REPO_ROOT / "data"

    # Database configuration:
    # - DATABASE_URL: pooled Neon PostgreSQL connection string for app runtime
    # - DIRECT_DATABASE_URL: direct Neon connection string for Alembic migrations
    # - VIGIL_DB_URL: explicit local SQLite or test database override
    DATABASE_URL: str | None = None
    DIRECT_DATABASE_URL: str | None = None
    VIGIL_DB_URL: str | None = None

    # auto: PostgreSQL -> database, SQLite -> local; no silent fallback
    STORAGE_BACKEND: str = "auto"
    VIGIL_MAX_HEATMAP_BYTES: int = Field(default=25 * 1024 * 1024, gt=0)
    S3_BUCKET: str | None = None
    S3_REGION: str | None = None
    S3_PREFIX: str = "vigil/"

    # Reference dataset version ("v1" | "v2")
    REFERENCE_VERSION: str = "v2"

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
    def effective_database_url(self) -> str:
        # Explicit environment override (e.g. isolated pytest SQLite DB) takes precedence
        env_override = os.environ.get("VIGIL_DB_URL") or self.VIGIL_DB_URL
        if env_override:
            return normalize_db_url(env_override)
        if self.DATABASE_URL:
            return normalize_db_url(self.DATABASE_URL)
        return DEFAULT_SQLITE_URL

    @property
    def effective_direct_database_url(self) -> str:
        env_override = os.environ.get("VIGIL_DB_URL") or self.VIGIL_DB_URL
        if env_override:
            return normalize_db_url(env_override)
        if self.DIRECT_DATABASE_URL:
            return normalize_db_url(self.DIRECT_DATABASE_URL)
        return self.effective_database_url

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

