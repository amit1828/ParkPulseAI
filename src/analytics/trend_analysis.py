"""Trend analysis utilities."""
import pandas as pd
import numpy as np

def weekly_trend(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby('week').agg(
        violations=('id','count'),
        unique_vehicles=('vehicle_number','nunique'),
        approved=('validation_status', lambda x: (x=='approved').sum()),
    ).reset_index()

def violation_type_trend(df: pd.DataFrame) -> pd.DataFrame:
    return df.explode('violation_list').groupby(
        ['month','violation_list']
    ).size().reset_index(name='count')
