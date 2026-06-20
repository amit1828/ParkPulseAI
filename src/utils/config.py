# """
# ParkPulseAI – Centralized Configuration
# Loads .env via python-dotenv and exposes typed settings.
# Import this everywhere instead of reading os.getenv() directly.

# Usage:
#     from src.utils.config import cfg
#     print(cfg.cohere_api_key)
#     print(cfg.pg_host)
# """
# import os
# from pathlib import Path
# from dataclasses import dataclass, field

# # Load .env from project root (two levels up from this file: src/utils/config.py)
# try:
#     from dotenv import load_dotenv
#     _root = Path(__file__).resolve().parents[2]  # ParkPulseAI/
#     _env_path = _root / ".env"
#     if _env_path.exists():
#         load_dotenv(_env_path)
#     else:
#         load_dotenv()  # fallback: look in cwd
# except ImportError:
#     pass  # python-dotenv not installed; rely on shell environment


# @dataclass
# class Config:
#     # ── Cohere ────────────────────────────────────────────────
#     cohere_api_key: str  = field(default_factory=lambda: os.getenv("COHERE_API_KEY", ""))
#     cohere_model:   str  = field(default_factory=lambda: os.getenv("COHERE_MODEL", "command-r-plus"))

#     # ── PostgreSQL ─────────────────────────────────────────────
#     pg_host:     str = field(default_factory=lambda: os.getenv("PG_HOST",     "localhost"))
#     pg_port:     int = field(default_factory=lambda: int(os.getenv("PG_PORT", "5432")))
#     pg_db:       str = field(default_factory=lambda: os.getenv("PG_DB",       "parkpulse"))
#     pg_user:     str = field(default_factory=lambda: os.getenv("PG_USER",     "postgres"))
#     pg_password: str = field(default_factory=lambda: os.getenv("PG_PASSWORD", ""))

#     # ── App ────────────────────────────────────────────────────
#     app_env:   str = field(default_factory=lambda: os.getenv("APP_ENV",   "development"))
#     log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

#     # ── Pipeline ───────────────────────────────────────────────
#     pipeline_radius_m:    int = field(default_factory=lambda: int(os.getenv("PIPELINE_RADIUS_M",    "300")))
#     pipeline_min_samples: int = field(default_factory=lambda: int(os.getenv("PIPELINE_MIN_SAMPLES", "5")))

#     # ── Dashboard ──────────────────────────────────────────────
#     dashboard_title: str   = field(default_factory=lambda: os.getenv("DASHBOARD_TITLE", "ParkPulseAI"))
#     map_center_lat:  float = field(default_factory=lambda: float(os.getenv("MAP_CENTER_LAT", "12.97")))
#     map_center_lon:  float = field(default_factory=lambda: float(os.getenv("MAP_CENTER_LON", "77.59")))
#     map_zoom:        int   = field(default_factory=lambda: int(os.getenv("MAP_DEFAULT_ZOOM", "11")))

#     # ── Paths ──────────────────────────────────────────────────
#     raw_data_path:  str = field(default_factory=lambda: os.getenv("RAW_DATA_PATH",  "data/raw/parking_violations.csv"))
#     processed_dir:  str = field(default_factory=lambda: os.getenv("PROCESSED_DIR",  "data/processed"))
#     models_dir:     str = field(default_factory=lambda: os.getenv("MODELS_DIR",     "models"))

#     @property
#     def database_url(self) -> str:
#         """SQLAlchemy connection URL."""
#         return (
#             f"postgresql+psycopg2://{self.pg_user}:{self.pg_password}"
#             f"@{self.pg_host}:{self.pg_port}/{self.pg_db}"
#         )

#     @property
#     def is_production(self) -> bool:
#         return self.app_env.lower() == "production"

#     def validate(self) -> list[str]:
#         """Return list of missing / placeholder config values."""
#         warnings = []
#         if not self.cohere_api_key or "PASTE" in self.cohere_api_key:
#             warnings.append("COHERE_API_KEY is not set — AI Copilot will not work.")
#         if not self.pg_password or "PASTE" in self.pg_password:
#             warnings.append("PG_PASSWORD is not set — database sync will fail.")
#         return warnings


# # Singleton — import and use directly
# cfg = Config()


"""
ParkPulseAI – Centralized Configuration
Loads .env via python-dotenv and exposes typed settings.
Import this everywhere instead of reading os.getenv() directly.

Usage:
    from src.utils.config import cfg
    print(cfg.cohere_api_key)
    print(cfg.pg_host)
"""
import os
from pathlib import Path
from dataclasses import dataclass, field

# Load .env from project root (two levels up from this file: src/utils/config.py)
try:
    from dotenv import load_dotenv
    _root = Path(__file__).resolve().parents[2]  # ParkPulseAI/
    _env_path = _root / ".env"
    if _env_path.exists():
        load_dotenv(_env_path)
    else:
        load_dotenv()  # fallback: look in cwd
except ImportError:
    pass  # python-dotenv not installed; rely on shell environment


@dataclass
class Config:
    # ── Cohere ────────────────────────────────────────────────
    cohere_api_key: str  = field(default_factory=lambda: os.getenv("COHERE_API_KEY", ""))
    cohere_model:   str  = field(default_factory=lambda: os.getenv("COHERE_MODEL", "command-a-03-2025"))

    # ── PostgreSQL ─────────────────────────────────────────────
    pg_host:     str = field(default_factory=lambda: os.getenv("PG_HOST",     "localhost"))
    pg_port:     int = field(default_factory=lambda: int(os.getenv("PG_PORT", "5432")))
    pg_db:       str = field(default_factory=lambda: os.getenv("PG_DB",       "parkpulse"))
    pg_user:     str = field(default_factory=lambda: os.getenv("PG_USER",     "postgres"))
    pg_password: str = field(default_factory=lambda: os.getenv("PG_PASSWORD", ""))

    # ── App ────────────────────────────────────────────────────
    app_env:   str = field(default_factory=lambda: os.getenv("APP_ENV",   "development"))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    # ── Pipeline ───────────────────────────────────────────────
    pipeline_radius_m:    int = field(default_factory=lambda: int(os.getenv("PIPELINE_RADIUS_M",    "300")))
    pipeline_min_samples: int = field(default_factory=lambda: int(os.getenv("PIPELINE_MIN_SAMPLES", "5")))

    # ── Dashboard ──────────────────────────────────────────────
    dashboard_title: str   = field(default_factory=lambda: os.getenv("DASHBOARD_TITLE", "ParkPulseAI"))
    map_center_lat:  float = field(default_factory=lambda: float(os.getenv("MAP_CENTER_LAT", "12.97")))
    map_center_lon:  float = field(default_factory=lambda: float(os.getenv("MAP_CENTER_LON", "77.59")))
    map_zoom:        int   = field(default_factory=lambda: int(os.getenv("MAP_DEFAULT_ZOOM", "11")))

    # ── Paths ──────────────────────────────────────────────────
    raw_data_path:  str = field(default_factory=lambda: os.getenv("RAW_DATA_PATH",  "data/raw/parking_violations.csv"))
    processed_dir:  str = field(default_factory=lambda: os.getenv("PROCESSED_DIR",  "data/processed"))
    models_dir:     str = field(default_factory=lambda: os.getenv("MODELS_DIR",     "models"))

    @property
    def database_url(self) -> str:
        """SQLAlchemy connection URL."""
        return (
            f"postgresql+psycopg2://{self.pg_user}:{self.pg_password}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_db}"
        )

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    def validate(self) -> list[str]:
        """Return list of missing / placeholder config values."""
        warnings = []
        if not self.cohere_api_key or "PASTE" in self.cohere_api_key:
            warnings.append("COHERE_API_KEY is not set — AI Copilot will not work.")
        if not self.pg_password or "PASTE" in self.pg_password:
            warnings.append("PG_PASSWORD is not set — database sync will fail.")
        return warnings


# Singleton — import and use directly
cfg = Config()