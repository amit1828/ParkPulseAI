"""Station workload analysis."""
import pandas as pd
import numpy as np

def compute_workload(df: pd.DataFrame) -> pd.DataFrame:
    ws = df.groupby('police_station').agg(
        total=('id','count'),
        unique_vehicles=('vehicle_number','nunique'),
        hotspot_pct=('cluster_id', lambda x: (x>=0).mean()),
        weekend_pct=('is_weekend','mean'),
        approval_rate=('validation_status', lambda x: (x=='approved').mean()),
        lat=('latitude','mean'),
        lon=('longitude','mean'),
    ).reset_index()
    ws['workload_index'] = (
        ws['total'] * 0.5 +
        ws['unique_vehicles'] * 0.3 +
        ws['hotspot_pct'] * 100 * 0.2
    )
    return ws.sort_values('workload_index', ascending=False)
