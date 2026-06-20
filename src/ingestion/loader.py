"""
ParkPulseAI – Data Loader
Loads raw CSV/parquet files with validation and type coercion.
"""
import pandas as pd
import logging

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    'id', 'latitude', 'longitude', 'violation_type',
    'vehicle_type', 'created_datetime', 'police_station'
]

def load_raw(path: str) -> pd.DataFrame:
    """Load raw parking violations CSV."""
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")
    logger.info(f"Loaded {len(df):,} rows from {path}")
    return df

def load_processed(name: str, base: str = "data/processed") -> pd.DataFrame:
    """Load a processed parquet artifact."""
    path = f"{base}/{name}.parquet"
    df = pd.read_parquet(path)
    logger.info(f"Loaded processed dataset '{name}' ({len(df):,} rows)")
    return df
