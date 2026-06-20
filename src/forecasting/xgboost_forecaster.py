"""
Violation count forecasting using GradientBoosting.
Features: hour, day_of_week, month, is_weekend.
"""
import pandas as pd
import numpy as np
import pickle
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import cross_val_score

FEATURE_COLS = ['hour', 'day_of_week', 'month', 'is_weekend']

def train(df: pd.DataFrame, model_path: str = 'models/gbm_forecaster.pkl'):
    agg = df.groupby(FEATURE_COLS).size().reset_index(name='violation_count')
    X = agg[FEATURE_COLS].values
    y = agg['violation_count'].values
    model = GradientBoostingRegressor(n_estimators=150, max_depth=4, learning_rate=0.05, random_state=42)
    model.fit(X, y)
    cv_scores = cross_val_score(model, X, y, cv=5, scoring='r2')
    print(f"[Forecaster] CV R² = {cv_scores.mean():.3f} ± {cv_scores.std():.3f}")
    with open(model_path, 'wb') as f:
        pickle.dump(model, f)
    return model

def predict_next_24h(model, day_of_week: int = 0, month: int = 1) -> pd.DataFrame:
    rows = [{'hour': h, 'day_of_week': day_of_week, 'month': month,
             'is_weekend': 1 if day_of_week >= 5 else 0} for h in range(24)]
    df = pd.DataFrame(rows)
    df['predicted_violations'] = np.maximum(0, model.predict(df[FEATURE_COLS].values))
    return df
