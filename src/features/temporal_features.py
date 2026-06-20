"""Temporal feature engineering."""
import pandas as pd

PERIODS = {(22,24): 'Night', (0,6): 'Night', (6,12): 'Morning',
           (12,16): 'Afternoon', (16,20): 'Evening', (20,22): 'Night'}

def add_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df['hour']       = df['created_datetime'].dt.hour
    df['day_of_week']= df['created_datetime'].dt.dayofweek
    df['day_name']   = df['created_datetime'].dt.day_name()
    df['month']      = df['created_datetime'].dt.month
    df['month_name'] = df['created_datetime'].dt.month_name()
    df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
    def period(h):
        if h < 6:   return 'Night'
        if h < 12:  return 'Morning'
        if h < 16:  return 'Afternoon'
        if h < 20:  return 'Evening'
        return 'Night'
    df['time_period'] = df['hour'].apply(period)
    return df
