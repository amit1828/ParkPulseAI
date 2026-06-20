"""Repeat offender intelligence."""
import pandas as pd

def get_repeat_offenders(df: pd.DataFrame, min_offences: int = 3) -> pd.DataFrame:
    freq = df.groupby('vehicle_number').agg(
        offences=('id','count'),
        vehicle_type=('vehicle_type', lambda x: x.mode()[0]),
        stations=('police_station', lambda x: list(x.unique())),
        violations=('primary_violation', lambda x: list(x.unique())),
        first_seen=('created_datetime','min'),
        last_seen=('created_datetime','max'),
    ).reset_index()
    return freq[freq['offences'] >= min_offences].sort_values('offences', ascending=False)
