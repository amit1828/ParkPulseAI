"""Spatial feature engineering."""
import pandas as pd
import numpy as np
import re

def add_spatial_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df['has_junction'] = (df['junction_name'] != 'No Junction').astype(int)
    df['junction_id']  = df['junction_name'].apply(
        lambda x: re.search(r'BTP(\d+)', str(x)).group(1)
                  if re.search(r'BTP(\d+)', str(x)) else '000'
    )
    df['lat_grid'] = (df['latitude']  * 200).round() / 200
    df['lon_grid'] = (df['longitude'] * 200).round() / 200
    df['grid_id']  = df['lat_grid'].astype(str) + '_' + df['lon_grid'].astype(str)
    return df
