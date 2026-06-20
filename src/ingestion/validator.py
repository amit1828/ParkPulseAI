"""
ParkPulseAI – Data Validator
Schema validation and anomaly detection on raw inputs.
"""
import pandas as pd
import numpy as np

# Bengaluru bounding box
LAT_MIN, LAT_MAX = 12.7, 13.2
LON_MIN, LON_MAX = 77.3, 77.9

def validate(df: pd.DataFrame) -> dict:
    issues = {}
    out_of_bounds = ~(
        df['latitude'].between(LAT_MIN, LAT_MAX) &
        df['longitude'].between(LON_MIN, LON_MAX)
    )
    if out_of_bounds.any():
        issues['out_of_bounds'] = int(out_of_bounds.sum())

    null_counts = df[['latitude','longitude','created_datetime']].isnull().sum()
    if null_counts.any():
        issues['null_critical_fields'] = null_counts[null_counts > 0].to_dict()

    dupes = df.duplicated(subset=['vehicle_number','created_datetime'], keep=False)
    if dupes.any():
        issues['potential_duplicates'] = int(dupes.sum())

    return issues
