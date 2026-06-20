"""
Patrol Planning Engine.
Converts risk scores into actionable patrol schedules.
"""
import pandas as pd
import numpy as np

SHIFT_MAP = {
    'Night':     '22:00 – 06:00',
    'Morning':   '06:00 – 12:00',
    'Afternoon': '12:00 – 16:00',
    'Evening':   '16:00 – 20:00',
}

def generate_patrol_plan(hotspots: pd.DataFrame, station_stats: pd.DataFrame) -> pd.DataFrame:
    plan = hotspots[hotspots['risk_level'].isin(['CRITICAL', 'HIGH'])].copy()
    plan['patrol_priority'] = np.where(plan['cri_score'] >= 75, 'IMMEDIATE', 'SCHEDULED')
    plan['est_officers']    = np.select(
        [plan['cri_score'] >= 85, plan['cri_score'] >= 65],
        [3, 2], default=1
    )
    plan['suggested_shift'] = plan['cri_score'].apply(
        lambda s: '22:00 – 06:00 & 06:00 – 12:00' if s >= 85 else '06:00 – 12:00'
    )
    return plan.reset_index(drop=True)
