
# """
# ParkPulseAI – Full Pipeline Runner
# Executes the complete data processing, ML, and export pipeline.

# Usage:
#     cd ParkPulseAI
#     python pipeline.py [--input data/raw/parking_violations.csv] [--db] [--skip-model]
# """
# import argparse
# import sys
# import os
# import json
# import pickle
# import logging
# import numpy as np
# import pandas as pd
# import warnings

# warnings.filterwarnings('ignore')
# logging.basicConfig(
#     level=logging.INFO,
#     format='[%(asctime)s] %(levelname)s – %(message)s',
#     datefmt='%H:%M:%S',
# )
# log = logging.getLogger("ParkPulseAI.Pipeline")

# # ── Paths ─────────────────────────────────────────────────────────────────────
# ROOT     = os.path.dirname(os.path.abspath(__file__))
# RAW_CSV  = os.path.join(ROOT, "data/raw/parking_violations.csv")
# PROC_DIR = os.path.join(ROOT, "data/processed")
# MDL_DIR  = os.path.join(ROOT, "models")
# os.makedirs(PROC_DIR, exist_ok=True)
# os.makedirs(MDL_DIR,  exist_ok=True)

# sys.path.insert(0, ROOT)

# # ─────────────────────────────────────────────────────────────────────────────
# def step_ingest(input_path: str) -> pd.DataFrame:
#     log.info(f"[1/7] Ingesting: {input_path}")
#     from src.ingestion.loader    import load_raw
#     from src.ingestion.validator import validate
#     df = load_raw(input_path)
#     issues = validate(df)
#     if issues:
#         log.warning(f"  Validation issues: {issues}")
#     log.info(f"  Loaded {len(df):,} records · {len(df.columns)} columns")
#     return df


# def step_preprocess(df: pd.DataFrame) -> pd.DataFrame:
#     log.info("[2/7] Preprocessing & feature engineering")
#     from src.preprocessing.clean          import clean
#     from src.features.temporal_features   import add_temporal_features
#     from src.features.spatial_features    import add_spatial_features
#     df = clean(df)
#     df = add_temporal_features(df)
#     df = add_spatial_features(df)
#     log.info(f"  Clean shape: {df.shape}")
#     return df


# def step_hotspot_detection(df: pd.DataFrame) -> pd.DataFrame:
#     log.info("[3/7] Hotspot detection (HDBSCAN — variable-density clustering)")
#     from src.hotspot_detection.hdbscan_detector import detect_hotspots
#     # min_cluster_size=15 works well for 298k points across Bengaluru
#     # cluster_probability column added for confidence-weighted CRI scoring
#     df = detect_hotspots(df, min_cluster_size=120, min_samples=10)
#     n = (df['cluster_id'] >= 0).sum()
#     log.info(f"  {n:,} points assigned to clusters")
#     return df


# def step_cluster_stats(df: pd.DataFrame) -> pd.DataFrame:
#     log.info("[4/7] Building cluster feature table & CRI scoring")

#     assigned = df[df['cluster_id'] >= 0]

#     cluster_stats = assigned.groupby('cluster_id').agg(
#         lat=('latitude', 'mean'),
#         lon=('longitude', 'mean'),
#         count=('id', 'count'),
#         violation_diversity=('primary_violation', 'nunique'),
#         station=('police_station', lambda x: x.mode()[0]),
#         junction=('has_junction', 'mean'),
#         weekend_ratio=('is_weekend', 'mean'),
#         top_violation=('primary_violation', lambda x: x.mode()[0]),
#         num_violations_avg=('num_violations', 'mean'),
#         avg_cluster_prob=('cluster_probability', 'mean'),  # HDBSCAN confidence
#         peak_hour_ratio=('hour', lambda x: (x.between(6, 9) | x.between(17, 21)).mean()),
#     ).reset_index()

#     # ── CRI Scoring — 5 weighted dimensions ──────────────────────────────────
#     # Normalize each dimension to [0, 1]
#     def norm(s):
#         rng = s.max() - s.min()
#         return (s - s.min()) / (rng if rng > 0 else 1)

#     cluster_stats['density_norm']     = norm(cluster_stats['count'])
#     cluster_stats['diversity_norm']   = norm(cluster_stats['violation_diversity'])
#     cluster_stats['multiviol_norm']   = norm(cluster_stats['num_violations_avg'])
#     cluster_stats['peakhour_norm']    = norm(cluster_stats['peak_hour_ratio'])
#     # junction and avg_cluster_prob already in [0,1]

#     cluster_stats['raw_cri'] = (
#         0.35 * cluster_stats['density_norm']   +   # volume of violations
#         0.20 * cluster_stats['junction']        +   # intersection presence → congestion multiplier
#         0.15 * cluster_stats['diversity_norm']  +   # multi-type = systemic problem
#         0.15 * cluster_stats['multiviol_norm']  +   # co-violations per record
#         0.10 * cluster_stats['peakhour_norm']   +   # peak-hour activity
#         0.05 * cluster_stats['avg_cluster_prob']    # HDBSCAN confidence weight
#     )

#     cluster_stats['cri_score'] = (
#         cluster_stats['raw_cri'] / cluster_stats['raw_cri'].max() * 100
#     ).round(1)

#     # Use percentile-based thresholds so we always get meaningful risk distribution
#     p75 = float(np.percentile(cluster_stats['cri_score'], 75))
#     p50 = float(np.percentile(cluster_stats['cri_score'], 50))
#     p25 = float(np.percentile(cluster_stats['cri_score'], 25))

#     def risk_label(score):
#         if score >= p75:  return 'CRITICAL'
#         if score >= p50:  return 'HIGH'
#         if score >= p25:  return 'MEDIUM'
#         return 'LOW'

#     cluster_stats['risk_level'] = cluster_stats['cri_score'].apply(risk_label)
#     cluster_stats = cluster_stats.sort_values('cri_score', ascending=False).reset_index(drop=True)
#     cluster_stats['rank'] = cluster_stats.index + 1

#     log.info(
#         f"  {len(cluster_stats)} clusters · "
#         f"CRITICAL={int((cluster_stats['risk_level']=='CRITICAL').sum())} · "
#         f"HIGH={int((cluster_stats['risk_level']=='HIGH').sum())} · "
#         f"MEDIUM={int((cluster_stats['risk_level']=='MEDIUM').sum())} · "
#         f"LOW={int((cluster_stats['risk_level']=='LOW').sum())}"
#     )
#     return cluster_stats


# def step_station_stats(df: pd.DataFrame) -> pd.DataFrame:
#     log.info("[5/7] Station workload analysis")
#     station_stats = df.groupby('police_station').agg(
#         total_violations=('id','count'),
#         unique_vehicles=('vehicle_number','nunique'),
#         avg_violations_per_record=('num_violations','mean'),
#         hotspot_count=('cluster_id', lambda x: (x>=0).sum()),
#         weekend_violations=('is_weekend','sum'),
#         approved=('validation_status', lambda x: (x=='approved').sum()),
#         rejected=('validation_status', lambda x: (x=='rejected').sum()),
#         top_violation=('primary_violation', lambda x: x.mode()[0]),
#         top_vehicle=('vehicle_type', lambda x: x.mode()[0]),
#         lat_center=('latitude','mean'),
#         lon_center=('longitude','mean'),
#     ).reset_index()
#     station_stats['approval_rate'] = (
#         station_stats['approved'] /
#         (station_stats['approved'] + station_stats['rejected']).clip(lower=1) * 100
#     ).round(1)
#     station_stats['workload_score'] = (
#         station_stats['total_violations'] * 0.6 +
#         station_stats['hotspot_count'] * 0.4
#     )
#     station_stats = station_stats.sort_values('workload_score', ascending=False).reset_index(drop=True)
#     station_stats['workload_rank'] = station_stats.index + 1
#     log.info(f"  {len(station_stats)} stations processed")
#     return station_stats


# def step_forecast(df: pd.DataFrame, skip_model: bool = False) -> pd.DataFrame:
#     log.info("[6/7] Training GBM violation demand forecaster (station × temporal × lag features)")
#     from sklearn.ensemble import GradientBoostingRegressor
#     from sklearn.model_selection import TimeSeriesSplit
#     from sklearn.metrics import r2_score, mean_absolute_error
#     import pickle

#     # ── Aggregate: station × hour × day × month ──────────────────────────────
#     agg = df.groupby(['police_station', 'hour', 'day_of_week', 'month', 'is_weekend']).agg(
#         violation_count=('id', 'count'),
#         multi_viol_rate=('num_violations', 'mean'),
#         junction_pct=('has_junction', 'mean'),
#     ).reset_index().sort_values(['police_station', 'month', 'day_of_week', 'hour'])

#     # ── Encode station ────────────────────────────────────────────────────────
#     station_codes = {s: i for i, s in enumerate(sorted(agg['police_station'].unique()))}
#     agg['station_code'] = agg['police_station'].map(station_codes)

#     # ── Cyclic time encoding (prevents hour-23 vs hour-0 distance bug) ────────
#     agg['hour_sin'] = np.sin(2 * np.pi * agg['hour'] / 24)
#     agg['hour_cos'] = np.cos(2 * np.pi * agg['hour'] / 24)
#     agg['dow_sin']  = np.sin(2 * np.pi * agg['day_of_week'] / 7)
#     agg['dow_cos']  = np.cos(2 * np.pi * agg['day_of_week'] / 7)

#     # ── Lag features per station: prev-month violation count ──────────────────
#     agg = agg.sort_values(['station_code', 'day_of_week', 'hour', 'month'])
#     agg['lag_month_1'] = agg.groupby(['station_code','day_of_week','hour'])['violation_count'].shift(1)
#     agg['lag_month_2'] = agg.groupby(['station_code','day_of_week','hour'])['violation_count'].shift(2)
#     agg['rolling_avg'] = (
#         agg.groupby(['station_code','day_of_week','hour'])['violation_count']
#            .transform(lambda x: x.shift(1).rolling(window=3, min_periods=1).mean())
#     )
#     # ── Robust NaN fill for lag columns ──────────────────────────────────────
#     # Groups with only 1 month get no valid lag → fill with global median,
#     # then 0 as final fallback so sklearn never sees NaN.
#     global_median = float(agg['violation_count'].median())
#     for col in ['lag_month_1', 'lag_month_2', 'rolling_avg']:
#         # Step 1: fill within group using mean of available values
#         agg[col] = agg.groupby(['station_code', 'hour'])[col].transform(
#             lambda x: x.fillna(x.mean())
#         )
#         # Step 2: any remaining NaN (whole group was NaN) → global median
#         agg[col] = agg[col].fillna(global_median)
#     # Step 3: final safety net — no NaN allowed into sklearn
#     agg = agg.fillna(0)

#     FEATURES = [
#         'station_code', 'hour', 'day_of_week', 'month', 'is_weekend',
#         'hour_sin', 'hour_cos', 'dow_sin', 'dow_cos',
#         'multi_viol_rate', 'junction_pct',
#         'lag_month_1', 'lag_month_2', 'rolling_avg',
#     ]
#     X = agg[FEATURES].values
#     y = agg['violation_count'].values

#     if not skip_model:
#         model = GradientBoostingRegressor(
#             n_estimators=400, max_depth=5, learning_rate=0.04,
#             subsample=0.8, min_samples_leaf=3, random_state=42,
#         )
#         model.fit(X, y)

#         train_r2  = r2_score(y, model.predict(X))
#         train_mae = mean_absolute_error(y, model.predict(X))

#         # TimeSeriesSplit — respects temporal ordering
#         tscv = TimeSeriesSplit(n_splits=5)
#         cv_r2, cv_mae = [], []
#         for tr, te in tscv.split(X):
#             m = GradientBoostingRegressor(
#                 n_estimators=300, max_depth=5, learning_rate=0.05,
#                 subsample=0.8, random_state=42
#             )
#             m.fit(X[tr], y[tr])
#             preds = m.predict(X[te])
#             cv_r2.append(r2_score(y[te], preds))
#             cv_mae.append(mean_absolute_error(y[te], preds))

#         log.info(f"  Train  R²={train_r2:.3f}  MAE={train_mae:.1f} violations")
#         log.info(f"  CV     R²={np.mean(cv_r2):.3f} ± {np.std(cv_r2):.3f}  "
#                  f"MAE={np.mean(cv_mae):.1f} ± {np.std(cv_mae):.1f}")

#         n_stations = len(station_codes)
#         with open(os.path.join(MDL_DIR, "gbm_forecaster.pkl"), 'wb') as f:
#             pickle.dump({
#                 'model': model,
#                 'features': FEATURES,
#                 'station_codes': station_codes,
#                 'n_stations': n_stations,
#                 'train_r2': round(train_r2, 3),
#                 'cv_r2_mean': round(float(np.mean(cv_r2)), 3),
#                 'cv_mae_mean': round(float(np.mean(cv_mae)), 1),
#             }, f)
#     else:
#         try:
#             with open(os.path.join(MDL_DIR, "gbm_forecaster.pkl"), 'rb') as f:
#                 saved = pickle.load(f)
#             model        = saved['model']
#             FEATURES     = saved['features']
#             station_codes = saved['station_codes']
#             n_stations   = saved['n_stations']
#             log.info("  Loaded existing model (--skip-model)")
#         except FileNotFoundError:
#             log.warning("  No saved model found; retraining.")
#             return step_forecast(df, skip_model=False)

#     # ── Generate 24h × 7 day city-level forecast ──────────────────────────────
#     # For lag features use the overall median lag (reasonable city-level estimate)
#     median_lag1 = float(np.median(agg['lag_month_1']))
#     median_lag2 = float(np.median(agg['lag_month_2']))
#     median_roll = float(np.median(agg['rolling_avg']))

#     rows = []
#     n_st = len(station_codes)
#     for h in range(24):
#         for d in range(7):
#             is_we = 1 if d >= 5 else 0
#             hs, hc = np.sin(2*np.pi*h/24), np.cos(2*np.pi*h/24)
#             ds, dc = np.sin(2*np.pi*d/7),  np.cos(2*np.pi*d/7)
#             X_batch = np.array([
#                 [sc, h, d, 1, is_we, hs, hc, ds, dc, 1.2, 0.4, median_lag1, median_lag2, median_roll]
#                 for sc in range(n_st)
#             ])
#             city_total = float(np.maximum(0, model.predict(X_batch)).sum())
#             rows.append({'hour': h, 'day_of_week': d, 'month': 1,
#                          'is_weekend': is_we, 'predicted_violations': city_total})

#     fdf = pd.DataFrame(rows)
#     log.info(f"  Forecast generated: {len(fdf)} rows (24h × 7 days)")
#     return fdf


# def step_save(df: pd.DataFrame, cluster_stats: pd.DataFrame,
#               station_stats: pd.DataFrame, forecast_df: pd.DataFrame):
#     log.info("[7/7] Saving processed artifacts")

#     def _conv(o):
#         if isinstance(o, np.integer): return int(o)
#         if isinstance(o, np.floating): return float(o)
#         if isinstance(o, np.ndarray): return o.tolist()
#         return str(o)

#     df.to_parquet(f"{PROC_DIR}/cleaned.parquet", index=False)
#     log.info("  ✓ cleaned.parquet")

#     cluster_stats.to_parquet(f"{PROC_DIR}/hotspot_features.parquet", index=False)
#     log.info("  ✓ hotspot_features.parquet")

#     station_stats.to_parquet(f"{PROC_DIR}/station_features.parquet", index=False)
#     log.info("  ✓ station_features.parquet")

#     forecast_df.to_parquet(f"{PROC_DIR}/forecast_features.parquet", index=False)
#     log.info("  ✓ forecast_features.parquet")

#     # Hour-day heatmap
#     hd = df.groupby(['day_of_week','hour']).size().reset_index(name='count')
#     hd.to_parquet(f"{PROC_DIR}/hour_day_heatmap.parquet", index=False)
#     log.info("  ✓ hour_day_heatmap.parquet")

#     # Patrol recommendations
#     patrol = cluster_stats[cluster_stats['risk_level'].isin(['CRITICAL','HIGH'])].copy()
#     patrol['patrol_priority'] = np.where(patrol['cri_score'] >= 75, 'IMMEDIATE', 'SCHEDULED')
#     patrol['est_officers']    = np.select(
#         [patrol['cri_score'] >= 85, patrol['cri_score'] >= 65], [3, 2], default=1
#     )
#     patrol.to_parquet(f"{PROC_DIR}/patrol_recommendations.parquet", index=False)
#     log.info("  ✓ patrol_recommendations.parquet")

#     # JSON summaries
#     with open(f"{PROC_DIR}/cluster_summary.json", 'w') as f:
#         json.dump(cluster_stats.head(50).to_dict(orient='records'), f, default=_conv)
#     with open(f"{PROC_DIR}/station_summary.json", 'w') as f:
#         json.dump(station_stats.head(50).to_dict(orient='records'), f, default=_conv)
#     log.info("  ✓ JSON summaries")

#     # ── Cluster Evaluation Metrics ────────────────────────────────────────────
#     log.info("  Computing cluster quality metrics ...")
#     try:
#         from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score
#         assigned = df[df["cluster_id"] >= 0].copy()
#         coords   = assigned[["latitude","longitude"]].values
#         labels   = assigned["cluster_id"].values

#         sil  = silhouette_score(coords, labels, metric="euclidean", sample_size=10000, random_state=42)
#         dbi  = davies_bouldin_score(coords, labels)
#         chi  = calinski_harabasz_score(coords, labels)

#         noise_pct      = round((df["cluster_id"] == -1).mean() * 100, 1)
#         clustered_pct  = round(100 - noise_pct, 1)
#         top10_coverage = round(
#             df[df["cluster_id"].isin(cluster_stats.head(10)["cluster_id"])].shape[0] / len(df) * 100, 1
#         ) if len(df) > 0 else 0.0

#         # Avg HDBSCAN cluster stability (probabilities of assigned points)
#         avg_stability = round(float(assigned["cluster_probability"].mean()), 3)                         if "cluster_probability" in assigned.columns else None

#         # Violation density (violations per cluster)
#         avg_density = round(float(cluster_stats["count"].mean()), 1) if len(cluster_stats) else 0.0

#         eval_metrics = {
#             "silhouette_score":    round(float(sil), 3),
#             "davies_bouldin_index": round(float(dbi), 3),
#             "calinski_harabasz":   round(float(chi), 1),
#             "noise_pct":           noise_pct,
#             "clustered_pct":       clustered_pct,
#             "n_clusters":          len(cluster_stats),
#             "avg_cluster_stability": avg_stability,
#             "avg_violations_per_cluster": avg_density,
#             "top10_cluster_coverage_pct": top10_coverage,
#         }

#         with open(f"{PROC_DIR}/cluster_eval_metrics.json", "w") as f:
#             json.dump(eval_metrics, f, indent=2)

#         log.info(f"  ✓ cluster_eval_metrics.json")
#         log.info(f"    Silhouette     = {sil:.3f}  (target > 0.3)")
#         log.info(f"    Davies-Bouldin = {dbi:.3f}  (target < 1.5)")
#         log.info(f"    Noise ratio    = {noise_pct}%")
#         log.info(f"    Top-10 coverage= {top10_coverage}% of all violations")
#         if avg_stability:
#             log.info(f"    Avg stability  = {avg_stability:.3f}")
#     except Exception as e:
#         log.warning(f"  Cluster metrics skipped: {e}")


# # ─────────────────────────────────────────────────────────────────────────────
# def main():
#     parser = argparse.ArgumentParser(description="ParkPulseAI Pipeline")
#     parser.add_argument("--input",      default=RAW_CSV,    help="Path to raw CSV")
#     parser.add_argument("--db",         action="store_true", help="Write outputs to PostgreSQL")
#     parser.add_argument("--skip-model", action="store_true", help="Use existing saved model")
#     args = parser.parse_args()

#     log.info("=" * 55)
#     log.info("  ParkPulseAI – Data & ML Pipeline")
#     log.info("  Bengaluru Traffic Enforcement Intelligence")
#     log.info("=" * 55)

#     df             = step_ingest(args.input)
#     df             = step_preprocess(df)
#     df             = step_hotspot_detection(df)
#     cluster_stats  = step_cluster_stats(df)
#     station_stats  = step_station_stats(df)
#     forecast_df    = step_forecast(df, skip_model=args.skip_model)
#     step_save(df, cluster_stats, station_stats, forecast_df)

#     if args.db:
#         log.info("[DB] Writing to PostgreSQL …")
#         try:
#             from src.utils.db_connector import (
#                 bootstrap_schema, upsert_violations,
#                 upsert_clusters, upsert_station_workload,
#                 upsert_forecasts, log_audit_event
#             )
#             bootstrap_schema()
#             upsert_violations(df)
#             upsert_clusters(cluster_stats)
#             upsert_station_workload(station_stats)
#             import datetime
#             upsert_forecasts(forecast_df, datetime.date.today().isoformat())
#             log_audit_event("PIPELINE_RUN", {"records": len(df), "clusters": len(cluster_stats)})
#             log.info("[DB] All tables updated.")
#         except Exception as e:
#             log.error(f"[DB] Failed: {e}")

#     log.info("")
#     log.info("✅ Pipeline complete. Launch dashboard:")
#     log.info("   cd dashboard && streamlit run app.py")
#     log.info("")


# if __name__ == "__main__":
#     main()



"""
ParkPulseAI – Full Pipeline Runner
Executes the complete data processing, ML, and export pipeline.

Usage:
    cd ParkPulseAI
    python pipeline.py [--input data/raw/parking_violations.csv] [--db] [--skip-model]
"""
import argparse
import sys
import os
import json
import pickle
import logging
import numpy as np
import pandas as pd
import warnings

warnings.filterwarnings('ignore')
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s – %(message)s',
    datefmt='%H:%M:%S',
)
log = logging.getLogger("ParkPulseAI.Pipeline")

# ── Paths ─────────────────────────────────────────────────────────────────────
ROOT     = os.path.dirname(os.path.abspath(__file__))
#RAW_CSV  = os.path.join(ROOT, "data/raw/parking_violations.csv")
RAW_DATA = os.path.join(ROOT, "data/raw/parking_violations.zip")
PROC_DIR = os.path.join(ROOT, "data/processed")
MDL_DIR  = os.path.join(ROOT, "models")
os.makedirs(PROC_DIR, exist_ok=True)
os.makedirs(MDL_DIR,  exist_ok=True)

sys.path.insert(0, ROOT)

# ─────────────────────────────────────────────────────────────────────────────
def step_ingest(input_path: str) -> pd.DataFrame:
    log.info(f"[1/7] Ingesting: {input_path}")

    from src.ingestion.validator import validate

    # Support both CSV and ZIP
    if input_path.endswith(".zip"):
        log.info("  Detected ZIP dataset, extracting in memory...")
        df = pd.read_csv(input_path, compression="zip")
    else:
        from src.ingestion.loader import load_raw
        df = load_raw(input_path)
    issues = validate(df)
    if issues:
        log.warning(f"  Validation issues: {issues}")
    log.info(f"  Loaded {len(df):,} records · {len(df.columns)} columns")
    return df


def step_preprocess(df: pd.DataFrame) -> pd.DataFrame:
    log.info("[2/7] Preprocessing & feature engineering")
    from src.preprocessing.clean          import clean
    from src.features.temporal_features   import add_temporal_features
    from src.features.spatial_features    import add_spatial_features
    df = clean(df)
    df = add_temporal_features(df)
    df = add_spatial_features(df)
    log.info(f"  Clean shape: {df.shape}")
    return df


def step_hotspot_detection(df: pd.DataFrame) -> pd.DataFrame:
    log.info("[3/7] Hotspot detection (HDBSCAN — variable-density clustering)")
    from src.hotspot_detection.hdbscan_detector import detect_hotspots
    # min_cluster_size=15 works well for 298k points across Bengaluru
    # cluster_probability column added for confidence-weighted CRI scoring
    df = detect_hotspots(df, min_cluster_size=120, min_samples=10)
    n = (df['cluster_id'] >= 0).sum()
    log.info(f"  {n:,} points assigned to clusters")
    return df


def step_cluster_stats(df: pd.DataFrame) -> pd.DataFrame:
    log.info("[4/7] Building cluster feature table & CRI scoring")

    assigned = df[df['cluster_id'] >= 0]

    cluster_stats = assigned.groupby('cluster_id').agg(
        lat=('latitude', 'mean'),
        lon=('longitude', 'mean'),
        count=('id', 'count'),
        violation_diversity=('primary_violation', 'nunique'),
        station=('police_station', lambda x: x.mode()[0]),
        junction=('has_junction', 'mean'),
        weekend_ratio=('is_weekend', 'mean'),
        top_violation=('primary_violation', lambda x: x.mode()[0]),
        num_violations_avg=('num_violations', 'mean'),
        avg_cluster_prob=('cluster_probability', 'mean'),  # HDBSCAN confidence
        peak_hour_ratio=('hour', lambda x: (x.between(6, 9) | x.between(17, 21)).mean()),
    ).reset_index()

    # ── CRI Scoring — 5 weighted dimensions ──────────────────────────────────
    # Normalize each dimension to [0, 1]
    def norm(s):
        rng = s.max() - s.min()
        return (s - s.min()) / (rng if rng > 0 else 1)

    cluster_stats['density_norm']     = norm(cluster_stats['count'])
    cluster_stats['diversity_norm']   = norm(cluster_stats['violation_diversity'])
    cluster_stats['multiviol_norm']   = norm(cluster_stats['num_violations_avg'])
    cluster_stats['peakhour_norm']    = norm(cluster_stats['peak_hour_ratio'])
    # junction and avg_cluster_prob already in [0,1]

    cluster_stats['raw_cri'] = (
        0.35 * cluster_stats['density_norm']   +   # volume of violations
        0.20 * cluster_stats['junction']        +   # intersection presence → congestion multiplier
        0.15 * cluster_stats['diversity_norm']  +   # multi-type = systemic problem
        0.15 * cluster_stats['multiviol_norm']  +   # co-violations per record
        0.10 * cluster_stats['peakhour_norm']   +   # peak-hour activity
        0.05 * cluster_stats['avg_cluster_prob']    # HDBSCAN confidence weight
    )

    cluster_stats['cri_score'] = (
        cluster_stats['raw_cri'] / cluster_stats['raw_cri'].max() * 100
    ).round(1)

    # Use percentile-based thresholds so we always get meaningful risk distribution
    p75 = float(np.percentile(cluster_stats['cri_score'], 75))
    p50 = float(np.percentile(cluster_stats['cri_score'], 50))
    p25 = float(np.percentile(cluster_stats['cri_score'], 25))

    def risk_label(score):
        if score >= p75:  return 'CRITICAL'
        if score >= p50:  return 'HIGH'
        if score >= p25:  return 'MEDIUM'
        return 'LOW'

    cluster_stats['risk_level'] = cluster_stats['cri_score'].apply(risk_label)
    cluster_stats = cluster_stats.sort_values('cri_score', ascending=False).reset_index(drop=True)
    cluster_stats['rank'] = cluster_stats.index + 1

    log.info(
        f"  {len(cluster_stats)} clusters · "
        f"CRITICAL={int((cluster_stats['risk_level']=='CRITICAL').sum())} · "
        f"HIGH={int((cluster_stats['risk_level']=='HIGH').sum())} · "
        f"MEDIUM={int((cluster_stats['risk_level']=='MEDIUM').sum())} · "
        f"LOW={int((cluster_stats['risk_level']=='LOW').sum())}"
    )
    return cluster_stats


def step_station_stats(df: pd.DataFrame) -> pd.DataFrame:
    log.info("[5/7] Station workload analysis")
    station_stats = df.groupby('police_station').agg(
        total_violations=('id','count'),
        unique_vehicles=('vehicle_number','nunique'),
        avg_violations_per_record=('num_violations','mean'),
        hotspot_count=('cluster_id', lambda x: (x>=0).sum()),
        weekend_violations=('is_weekend','sum'),
        approved=('validation_status', lambda x: (x=='approved').sum()),
        rejected=('validation_status', lambda x: (x=='rejected').sum()),
        top_violation=('primary_violation', lambda x: x.mode()[0]),
        top_vehicle=('vehicle_type', lambda x: x.mode()[0]),
        lat_center=('latitude','mean'),
        lon_center=('longitude','mean'),
    ).reset_index()
    station_stats['approval_rate'] = (
        station_stats['approved'] /
        (station_stats['approved'] + station_stats['rejected']).clip(lower=1) * 100
    ).round(1)
    station_stats['workload_score'] = (
        station_stats['total_violations'] * 0.6 +
        station_stats['hotspot_count'] * 0.4
    )
    station_stats = station_stats.sort_values('workload_score', ascending=False).reset_index(drop=True)
    station_stats['workload_rank'] = station_stats.index + 1
    log.info(f"  {len(station_stats)} stations processed")
    return station_stats


def step_forecast(df: pd.DataFrame, skip_model: bool = False) -> pd.DataFrame:
    log.info("[6/7] Training GBM violation demand forecaster (station × temporal × lag features)")
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.model_selection import TimeSeriesSplit
    from sklearn.metrics import r2_score, mean_absolute_error
    import pickle

    # ── Aggregate: station × hour × day × month ──────────────────────────────
    agg = df.groupby(['police_station', 'hour', 'day_of_week', 'month', 'is_weekend']).agg(
        violation_count=('id', 'count'),
        multi_viol_rate=('num_violations', 'mean'),
        junction_pct=('has_junction', 'mean'),
    ).reset_index().sort_values(['police_station', 'month', 'day_of_week', 'hour'])

    # ── Encode station ────────────────────────────────────────────────────────
    station_codes = {s: i for i, s in enumerate(sorted(agg['police_station'].unique()))}
    agg['station_code'] = agg['police_station'].map(station_codes)

    # ── Cyclic time encoding (prevents hour-23 vs hour-0 distance bug) ────────
    agg['hour_sin'] = np.sin(2 * np.pi * agg['hour'] / 24)
    agg['hour_cos'] = np.cos(2 * np.pi * agg['hour'] / 24)
    agg['dow_sin']  = np.sin(2 * np.pi * agg['day_of_week'] / 7)
    agg['dow_cos']  = np.cos(2 * np.pi * agg['day_of_week'] / 7)

    # ── Lag features per station: prev-month violation count ──────────────────
    agg = agg.sort_values(['station_code', 'day_of_week', 'hour', 'month'])
    agg['lag_month_1'] = agg.groupby(['station_code','day_of_week','hour'])['violation_count'].shift(1)
    agg['lag_month_2'] = agg.groupby(['station_code','day_of_week','hour'])['violation_count'].shift(2)
    agg['rolling_avg'] = (
        agg.groupby(['station_code','day_of_week','hour'])['violation_count']
           .transform(lambda x: x.shift(1).rolling(window=3, min_periods=1).mean())
    )
    # ── Robust NaN fill for lag columns ──────────────────────────────────────
    # Groups with only 1 month get no valid lag → fill with global median,
    # then 0 as final fallback so sklearn never sees NaN.
    global_median = float(agg['violation_count'].median())
    for col in ['lag_month_1', 'lag_month_2', 'rolling_avg']:
        # Step 1: fill within group using mean of available values
        agg[col] = agg.groupby(['station_code', 'hour'])[col].transform(
            lambda x: x.fillna(x.mean())
        )
        # Step 2: any remaining NaN (whole group was NaN) → global median
        agg[col] = agg[col].fillna(global_median)
    # Step 3: final safety net — no NaN allowed into sklearn
    agg = agg.fillna(0)

    FEATURES = [
        'station_code', 'hour', 'day_of_week', 'month', 'is_weekend',
        'hour_sin', 'hour_cos', 'dow_sin', 'dow_cos',
        'multi_viol_rate', 'junction_pct',
        'lag_month_1', 'lag_month_2', 'rolling_avg',
    ]
    X = agg[FEATURES].values
    y = agg['violation_count'].values

    if not skip_model:
        model = GradientBoostingRegressor(
            n_estimators=400, max_depth=5, learning_rate=0.04,
            subsample=0.8, min_samples_leaf=3, random_state=42,
        )
        model.fit(X, y)

        train_r2  = r2_score(y, model.predict(X))
        train_mae = mean_absolute_error(y, model.predict(X))

        # TimeSeriesSplit — respects temporal ordering
        tscv = TimeSeriesSplit(n_splits=5)
        cv_r2, cv_mae = [], []
        for tr, te in tscv.split(X):
            m = GradientBoostingRegressor(
                n_estimators=300, max_depth=5, learning_rate=0.05,
                subsample=0.8, random_state=42
            )
            m.fit(X[tr], y[tr])
            preds = m.predict(X[te])
            cv_r2.append(r2_score(y[te], preds))
            cv_mae.append(mean_absolute_error(y[te], preds))

        log.info(f"  Train  R²={train_r2:.3f}  MAE={train_mae:.1f} violations")
        log.info(f"  CV     R²={np.mean(cv_r2):.3f} ± {np.std(cv_r2):.3f}  "
                 f"MAE={np.mean(cv_mae):.1f} ± {np.std(cv_mae):.1f}")

        n_stations = len(station_codes)
        with open(os.path.join(MDL_DIR, "gbm_forecaster.pkl"), 'wb') as f:
            pickle.dump({
                'model': model,
                'features': FEATURES,
                'station_codes': station_codes,
                'n_stations': n_stations,
                'train_r2': round(train_r2, 3),
                'cv_r2_mean': round(float(np.mean(cv_r2)), 3),
                'cv_mae_mean': round(float(np.mean(cv_mae)), 1),
            }, f)
    else:
        try:
            with open(os.path.join(MDL_DIR, "gbm_forecaster.pkl"), 'rb') as f:
                saved = pickle.load(f)
            model        = saved['model']
            FEATURES     = saved['features']
            station_codes = saved['station_codes']
            n_stations   = saved['n_stations']
            log.info("  Loaded existing model (--skip-model)")
        except FileNotFoundError:
            log.warning("  No saved model found; retraining.")
            return step_forecast(df, skip_model=False)

    # ── Generate 24h × 7 day city-level forecast ──────────────────────────────
    # For lag features use the overall median lag (reasonable city-level estimate)
    median_lag1 = float(np.median(agg['lag_month_1']))
    median_lag2 = float(np.median(agg['lag_month_2']))
    median_roll = float(np.median(agg['rolling_avg']))

    rows = []
    n_st = len(station_codes)
    for h in range(24):
        for d in range(7):
            is_we = 1 if d >= 5 else 0
            hs, hc = np.sin(2*np.pi*h/24), np.cos(2*np.pi*h/24)
            ds, dc = np.sin(2*np.pi*d/7),  np.cos(2*np.pi*d/7)
            X_batch = np.array([
                [sc, h, d, 1, is_we, hs, hc, ds, dc, 1.2, 0.4, median_lag1, median_lag2, median_roll]
                for sc in range(n_st)
            ])
            city_total = float(np.maximum(0, model.predict(X_batch)).sum())
            rows.append({'hour': h, 'day_of_week': d, 'month': 1,
                         'is_weekend': is_we, 'predicted_violations': city_total})

    fdf = pd.DataFrame(rows)
    log.info(f"  Forecast generated: {len(fdf)} rows (24h × 7 days)")
    return fdf


def step_save(df: pd.DataFrame, cluster_stats: pd.DataFrame,
              station_stats: pd.DataFrame, forecast_df: pd.DataFrame):
    log.info("[7/7] Saving processed artifacts")

    def _conv(o):
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.ndarray): return o.tolist()
        return str(o)

    df.to_parquet(f"{PROC_DIR}/cleaned.parquet", index=False)
    log.info("  ✓ cleaned.parquet")

    cluster_stats.to_parquet(f"{PROC_DIR}/hotspot_features.parquet", index=False)
    log.info("  ✓ hotspot_features.parquet")

    station_stats.to_parquet(f"{PROC_DIR}/station_features.parquet", index=False)
    log.info("  ✓ station_features.parquet")

    forecast_df.to_parquet(f"{PROC_DIR}/forecast_features.parquet", index=False)
    log.info("  ✓ forecast_features.parquet")

    # Hour-day heatmap
    hd = df.groupby(['day_of_week','hour']).size().reset_index(name='count')
    hd.to_parquet(f"{PROC_DIR}/hour_day_heatmap.parquet", index=False)
    log.info("  ✓ hour_day_heatmap.parquet")

    # Patrol recommendations
    patrol = cluster_stats[cluster_stats['risk_level'].isin(['CRITICAL','HIGH'])].copy()
    patrol['patrol_priority'] = np.where(patrol['cri_score'] >= 75, 'IMMEDIATE', 'SCHEDULED')
    patrol['est_officers']    = np.select(
        [patrol['cri_score'] >= 85, patrol['cri_score'] >= 65], [3, 2], default=1
    )
    patrol.to_parquet(f"{PROC_DIR}/patrol_recommendations.parquet", index=False)
    log.info("  ✓ patrol_recommendations.parquet")

    # JSON summaries
    with open(f"{PROC_DIR}/cluster_summary.json", 'w') as f:
        json.dump(cluster_stats.head(50).to_dict(orient='records'), f, default=_conv)
    with open(f"{PROC_DIR}/station_summary.json", 'w') as f:
        json.dump(station_stats.head(50).to_dict(orient='records'), f, default=_conv)
    log.info("  ✓ JSON summaries")

    # ── Cluster Evaluation Metrics ────────────────────────────────────────────
    log.info("  Computing cluster quality metrics ...")
    try:
        from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score
        assigned = df[df["cluster_id"] >= 0].copy()
        coords   = assigned[["latitude","longitude"]].values
        labels   = assigned["cluster_id"].values

        sil  = silhouette_score(coords, labels, metric="euclidean", sample_size=10000, random_state=42)
        dbi  = davies_bouldin_score(coords, labels)
        chi  = calinski_harabasz_score(coords, labels)

        noise_pct      = round((df["cluster_id"] == -1).mean() * 100, 1)
        clustered_pct  = round(100 - noise_pct, 1)
        top10_coverage = round(
            df[df["cluster_id"].isin(cluster_stats.head(10)["cluster_id"])].shape[0] / len(df) * 100, 1
        ) if len(df) > 0 else 0.0

        # Avg HDBSCAN cluster stability (probabilities of assigned points)
        avg_stability = round(float(assigned["cluster_probability"].mean()), 3)                         if "cluster_probability" in assigned.columns else None

        # Violation density (violations per cluster)
        avg_density = round(float(cluster_stats["count"].mean()), 1) if len(cluster_stats) else 0.0

        eval_metrics = {
            "silhouette_score":    round(float(sil), 3),
            "davies_bouldin_index": round(float(dbi), 3),
            "calinski_harabasz":   round(float(chi), 1),
            "noise_pct":           noise_pct,
            "clustered_pct":       clustered_pct,
            "n_clusters":          len(cluster_stats),
            "avg_cluster_stability": avg_stability,
            "avg_violations_per_cluster": avg_density,
            "top10_cluster_coverage_pct": top10_coverage,
        }

        with open(f"{PROC_DIR}/cluster_eval_metrics.json", "w") as f:
            json.dump(eval_metrics, f, indent=2)

        log.info(f"  ✓ cluster_eval_metrics.json")
        log.info(f"    Silhouette     = {sil:.3f}  (target > 0.3)")
        log.info(f"    Davies-Bouldin = {dbi:.3f}  (target < 1.5)")
        log.info(f"    Noise ratio    = {noise_pct}%")
        log.info(f"    Top-10 coverage= {top10_coverage}% of all violations")
        if avg_stability:
            log.info(f"    Avg stability  = {avg_stability:.3f}")
    except Exception as e:
        log.warning(f"  Cluster metrics skipped: {e}")


# ─────────────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="ParkPulseAI Pipeline")
    parser.add_argument(
    "--input",
    default=RAW_DATA,
    help="Path to raw CSV or ZIP"
)
    parser.add_argument("--db",         action="store_true", help="Write outputs to PostgreSQL")
    parser.add_argument("--skip-model", action="store_true", help="Use existing saved model")
    args = parser.parse_args()

    log.info("=" * 55)
    log.info("  ParkPulseAI – Data & ML Pipeline")
    log.info("  Bengaluru Traffic Enforcement Intelligence")
    log.info("=" * 55)

    df             = step_ingest(args.input)
    df             = step_preprocess(df)
    df             = step_hotspot_detection(df)
    cluster_stats  = step_cluster_stats(df)
    station_stats  = step_station_stats(df)
    forecast_df    = step_forecast(df, skip_model=args.skip_model)
    step_save(df, cluster_stats, station_stats, forecast_df)

    if args.db:
        log.info("[DB] Writing to PostgreSQL …")
        try:
            from src.utils.db_connector import (
                bootstrap_schema, upsert_violations,
                upsert_clusters, upsert_station_workload,
                upsert_forecasts, log_audit_event
            )
            bootstrap_schema()
            upsert_violations(df)
            upsert_clusters(cluster_stats)
            upsert_station_workload(station_stats)
            import datetime
            upsert_forecasts(forecast_df, datetime.date.today().isoformat())
            log_audit_event("PIPELINE_RUN", {"records": len(df), "clusters": len(cluster_stats)})
            log.info("[DB] All tables updated.")
        except Exception as e:
            log.error(f"[DB] Failed: {e}")

    log.info("")
    log.info("✅ Pipeline complete. Launch dashboard:")
    log.info("   cd dashboard && streamlit run app.py")
    log.info("")


if __name__ == "__main__":
    main()