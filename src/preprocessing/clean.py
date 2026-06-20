"""
ParkPulseAI – Cleaning Pipeline
Handles type coercion, field normalization, and derived columns.
"""
import pandas as pd
import numpy as np
import ast, re

def parse_list_field(series: pd.Series) -> pd.Series:
    def _parse(x):
        try:
            return ast.literal_eval(str(x)) if pd.notna(x) else []
        except Exception:
            return [str(x)] if pd.notna(x) else []
    return series.apply(_parse)

def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Datetime
    for col in ['created_datetime', 'modified_datetime', 'validation_timestamp']:
        df[col] = pd.to_datetime(df[col], utc=True, errors='coerce')
    # Nulls
    df['police_station']    = df['police_station'].fillna('Unknown')
    df['vehicle_type']      = df['vehicle_type'].fillna('UNKNOWN')
    df['junction_name']     = df['junction_name'].fillna('No Junction')
    df['validation_status'] = df['validation_status'].fillna('processing')
    # Drop rows with no coordinates
    df = df.dropna(subset=['latitude','longitude','created_datetime'])
    # Parse list fields
    df['violation_list'] = parse_list_field(df['violation_type'])
    df['offence_list']   = parse_list_field(df['offence_code'])
    df['num_violations'] = df['violation_list'].apply(len)
    df['primary_violation'] = df['violation_list'].apply(
        lambda x: x[0] if x else 'UNKNOWN'
    )
    return df
