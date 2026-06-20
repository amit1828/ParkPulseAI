# """
# ParkPulseAI – PostgreSQL Database Connector
# All connection settings come from src.utils.config (which reads .env).
# """
# import json
# import logging
# import pandas as pd
# from typing import Optional

# log = logging.getLogger(__name__)

# try:
#     import psycopg2
#     import psycopg2.extras
#     from sqlalchemy import create_engine, text
#     HAS_DB = True
# except ImportError:
#     HAS_DB = False

# def _cfg():
#     """Lazy-import config to avoid circular imports."""
#     from src.utils.config import cfg
#     return cfg


# def get_engine():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary sqlalchemy")
#     return create_engine(
#         _cfg().database_url,
#         pool_size=5, max_overflow=10, pool_pre_ping=True
#     )


# def get_connection():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary")
#     c = _cfg()
#     return psycopg2.connect(
#         host=c.pg_host, port=c.pg_port,
#         dbname=c.pg_db, user=c.pg_user, password=c.pg_password
#     )


# def bootstrap_schema(schema_path: str = "reports/schema.sql"):
#     """Create all tables and views if they don't exist."""
#     conn = get_connection()
#     with open(schema_path, "r") as f:
#         sql = f.read()
#     with conn:
#         with conn.cursor() as cur:
#             cur.execute(sql)
#     conn.close()
#     log.info("Schema bootstrapped.")


# # ── Bulk writers ──────────────────────────────────────────────────────────────

# def upsert_violations(df: pd.DataFrame):
#     engine = get_engine()
#     df_copy = df.copy()
#     for col in ['violation_list', 'offence_list']:
#         if col in df_copy.columns:
#             df_copy[col] = df_copy[col].apply(
#                 lambda x: json.dumps(x) if isinstance(x, list) else x
#             )
#     # Drop columns that don't exist in DB schema
#     keep = [
#         'id','latitude','longitude','location','vehicle_number','vehicle_type',
#         'violation_type','offence_code','primary_violation','num_violations',
#         'created_datetime','closed_datetime','modified_datetime','device_id',
#         'created_by_id','center_code','police_station','data_sent_to_scita',
#         'junction_name','has_junction','updated_vehicle_number','updated_vehicle_type',
#         'validation_status','validation_timestamp','hour','day_of_week',
#         'is_weekend','time_period','cluster_id',
#     ]
#     df_copy = df_copy[[c for c in keep if c in df_copy.columns]]
#     df_copy.to_sql('parking_violations', engine,
#                    if_exists='append', index=False, method='multi', chunksize=500)
#     log.info(f"Upserted {len(df_copy):,} violation records.")


# def upsert_clusters(cluster_df: pd.DataFrame):
#     engine = get_engine()
#     renamed = cluster_df.rename(columns={
#         'lat': 'centroid_lat', 'lon': 'centroid_lon',
#         'count': 'violation_count', 'station': 'dominant_station',
#         'junction': 'junction_proximity',
#     })
#     keep = [
#         'cluster_id','centroid_lat','centroid_lon','violation_count',
#         'violation_diversity','dominant_station','top_violation',
#         'junction_proximity','weekend_ratio','num_violations_avg',
#         'cri_score','risk_level','rank',
#     ]
#     renamed = renamed[[c for c in keep if c in renamed.columns]]
#     renamed['risk_level'] = renamed['risk_level'].astype(str)
#     renamed.to_sql('hotspot_clusters', engine,
#                    if_exists='replace', index=False, chunksize=200)
#     log.info(f"Written {len(renamed)} clusters.")


# def upsert_station_workload(station_df: pd.DataFrame):
#     engine = get_engine()
#     keep = [
#         'police_station','lat_center','lon_center','total_violations',
#         'unique_vehicles','hotspot_count','weekend_violations',
#         'approved','rejected','approval_rate','top_violation',
#         'top_vehicle','workload_score','workload_rank',
#     ]
#     df = station_df[[c for c in keep if c in station_df.columns]].copy()
#     df.rename(columns={'approved': 'approved_count', 'rejected': 'rejected_count'}, inplace=True)
#     df.to_sql('station_workload', engine, if_exists='replace', index=False)
#     log.info(f"Written {len(df)} station rows.")


# def upsert_forecasts(forecast_df: pd.DataFrame, forecast_date: str):
#     engine = get_engine()
#     df = forecast_df.copy()
#     df['forecast_date'] = forecast_date
#     df['model_version'] = 'gbm_v1'
#     df.rename(columns={'predicted_violations': 'predicted_count'}, inplace=True)
#     keep = ['forecast_date','day_of_week','hour','month','is_weekend',
#             'predicted_count','model_version']
#     df = df[[c for c in keep if c in df.columns]]
#     df.to_sql('violation_forecasts', engine,
#               if_exists='append', index=False, chunksize=200)
#     log.info(f"Written {len(df)} forecast rows for {forecast_date}.")


# def upsert_heatmap(heatmap_df: pd.DataFrame):
#     engine = get_engine()
#     import datetime
#     df = heatmap_df.copy()
#     df['computed_date'] = datetime.date.today().isoformat()
#     df.rename(columns={'count': 'violation_count'}, inplace=True)
#     df.to_sql('temporal_heatmap', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} heatmap rows.")


# def upsert_patrol_plans(patrol_df: pd.DataFrame):
#     engine = get_engine()
#     keep = ['cluster_id','station','risk_level','cri_score',
#             'patrol_priority','est_officers']
#     df = patrol_df[[c for c in keep if c in patrol_df.columns]].copy()
#     df['risk_level'] = df['risk_level'].astype(str)
#     df.to_sql('patrol_plans', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} patrol plan rows.")


# # ── Query helpers ─────────────────────────────────────────────────────────────

# def query_critical_hotspots() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_critical_hotspots LIMIT 50"), conn)


# def query_station_dashboard() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_station_dashboard"), conn)


# def query_violations_by_station(station: str) -> pd.DataFrame:
#     sql = text("""
#         SELECT * FROM parking_violations
#         WHERE police_station = :station
#         ORDER BY created_datetime DESC LIMIT 1000
#     """)
#     with get_engine().connect() as conn:
#         return pd.read_sql(sql, conn, params={"station": station})


# def log_audit_event(event_type: str, details: dict):
#     try:
#         conn = get_connection()
#         with conn:
#             with conn.cursor() as cur:
#                 cur.execute(
#                     "INSERT INTO audit_log (event_type, details) VALUES (%s, %s)",
#                     (event_type, json.dumps(details))
#                 )
#         conn.close()
#     except Exception as e:
#         log.warning(f"Audit log failed: {e}")


# def test_connection() -> tuple[bool, str]:
#     """Return (success, message) — used by the DB sync guide."""
#     try:
#         conn = get_connection()
#         with conn.cursor() as cur:
#             cur.execute("SELECT version();")
#             ver = cur.fetchone()[0]
#         conn.close()
#         return True, f"Connected: {ver}"
#     except Exception as e:
#         return False, str(e)


# """
# ParkPulseAI – PostgreSQL Database Connector
# All connection settings come from src.utils.config (which reads .env).
# """
# import json
# import logging
# import pandas as pd
# from typing import Optional

# log = logging.getLogger(__name__)

# try:
#     import psycopg2
#     import psycopg2.extras
#     from sqlalchemy import create_engine, text
#     HAS_DB = True
# except ImportError:
#     HAS_DB = False

# def _cfg():
#     """Lazy-import config to avoid circular imports."""
#     from src.utils.config import cfg
#     return cfg


# def get_engine():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary sqlalchemy")
#     return create_engine(
#         _cfg().database_url,
#         pool_size=5, max_overflow=10, pool_pre_ping=True
#     )


# def get_connection():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary")
#     c = _cfg()
#     return psycopg2.connect(
#         host=c.pg_host, port=c.pg_port,
#         dbname=c.pg_db, user=c.pg_user, password=c.pg_password
#     )


# def bootstrap_schema(schema_path: str = "reports/schema.sql"):
#     """Create all tables and views if they don't exist."""
#     conn = get_connection()
#     with open(schema_path, "r") as f:
#         sql = f.read()
#     with conn:
#         with conn.cursor() as cur:
#             cur.execute(sql)
#     conn.close()
#     log.info("Schema bootstrapped.")


# # ── Bulk writers ──────────────────────────────────────────────────────────────

# def upsert_violations(df: pd.DataFrame):
#     engine = get_engine()
#     df_copy = df.copy()
#     for col in ['violation_list', 'offence_list']:
#         if col in df_copy.columns:
#             df_copy[col] = df_copy[col].apply(
#                 lambda x: json.dumps(x) if isinstance(x, list) else x
#             )
#     # Drop columns that don't exist in DB schema
#     keep = [
#         'id','latitude','longitude','location','vehicle_number','vehicle_type',
#         'violation_type','offence_code','primary_violation','num_violations',
#         'created_datetime','closed_datetime','modified_datetime','device_id',
#         'created_by_id','center_code','police_station','data_sent_to_scita',
#         'junction_name','has_junction','updated_vehicle_number','updated_vehicle_type',
#         'validation_status','validation_timestamp','hour','day_of_week',
#         'is_weekend','time_period','cluster_id',
#     ]
#     df_copy = df_copy[[c for c in keep if c in df_copy.columns]]
#     df_copy.to_sql('parking_violations', engine,
#                    if_exists='append', index=False, method='multi', chunksize=500)
#     log.info(f"Upserted {len(df_copy):,} violation records.")


# def upsert_clusters(cluster_df: pd.DataFrame):
#     """Write hotspot cluster results to DB — drops with CASCADE to handle FK/view deps."""
#     engine = get_engine()
#     renamed = cluster_df.rename(columns={
#         'lat': 'centroid_lat', 'lon': 'centroid_lon',
#         'count': 'violation_count', 'station': 'dominant_station',
#         'junction': 'junction_proximity',
#     })
#     keep = [
#         'cluster_id','centroid_lat','centroid_lon','violation_count',
#         'violation_diversity','dominant_station','top_violation',
#         'junction_proximity','weekend_ratio','num_violations_avg',
#         'cri_score','risk_level','rank',
#     ]
#     renamed = renamed[[c for c in keep if c in renamed.columns]].copy()
#     renamed['risk_level'] = renamed['risk_level'].astype(str)

#     # Must drop views and patrol_plans FK first, then recreate after
#     with engine.connect() as conn:
#         conn.execute(text("DROP VIEW IF EXISTS v_critical_hotspots CASCADE"))
#         conn.execute(text("DROP VIEW IF EXISTS v_station_dashboard CASCADE"))
#         conn.execute(text("DROP VIEW IF EXISTS v_hourly_summary CASCADE"))
#         conn.execute(text("DROP TABLE IF EXISTS patrol_plans CASCADE"))
#         conn.execute(text("DROP TABLE IF EXISTS hotspot_clusters CASCADE"))
#         conn.commit()

#     renamed.to_sql('hotspot_clusters', engine,
#                    if_exists='replace', index=False, chunksize=200)

#     # Recreate views and patrol_plans table
#     with engine.connect() as conn:
#         conn.execute(text("""
#             CREATE TABLE IF NOT EXISTS patrol_plans (
#                 plan_id         SERIAL PRIMARY KEY,
#                 cluster_id      INTEGER REFERENCES hotspot_clusters(cluster_id),
#                 station         VARCHAR(60),
#                 risk_level      VARCHAR(10),
#                 cri_score       DOUBLE PRECISION,
#                 patrol_priority VARCHAR(20),
#                 est_officers    SMALLINT,
#                 suggested_shift VARCHAR(50),
#                 plan_date       DATE DEFAULT CURRENT_DATE,
#                 created_at      TIMESTAMPTZ DEFAULT NOW()
#             )
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_critical_hotspots AS
#             SELECT hc.cluster_id, hc.centroid_lat, hc.centroid_lon,
#                    hc.cri_score, hc.risk_level, hc.violation_count,
#                    hc.dominant_station, hc.top_violation,
#                    sw.total_violations AS station_total,
#                    sw.workload_rank    AS station_workload_rank
#             FROM hotspot_clusters hc
#             LEFT JOIN station_workload sw ON hc.dominant_station = sw.police_station
#             WHERE hc.risk_level IN ('CRITICAL','HIGH')
#             ORDER BY hc.cri_score DESC
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_station_dashboard AS
#             SELECT sw.*, COUNT(hc.cluster_id) AS active_critical_clusters
#             FROM station_workload sw
#             LEFT JOIN hotspot_clusters hc
#                 ON hc.dominant_station = sw.police_station
#                AND hc.risk_level IN ('CRITICAL','HIGH')
#             GROUP BY sw.station_id, sw.police_station, sw.center_code,
#                      sw.lat_center, sw.lon_center, sw.total_violations,
#                      sw.unique_vehicles, sw.hotspot_count, sw.weekend_violations,
#                      sw.approved_count, sw.rejected_count, sw.approval_rate,
#                      sw.top_violation, sw.top_vehicle, sw.workload_score,
#                      sw.workload_rank, sw.last_updated
#             ORDER BY sw.workload_rank
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_hourly_summary AS
#             SELECT hour, day_of_week,
#                    SUM(violation_count) AS total_violations,
#                    AVG(violation_count) AS avg_violations
#             FROM temporal_heatmap
#             GROUP BY hour, day_of_week ORDER BY day_of_week, hour
#         """))
#         conn.commit()

#     log.info(f"Written {len(renamed)} clusters + recreated views.")


# def upsert_station_workload(station_df: pd.DataFrame):
#     engine = get_engine()
#     keep = [
#         'police_station','lat_center','lon_center','total_violations',
#         'unique_vehicles','hotspot_count','weekend_violations',
#         'approved','rejected','approval_rate','top_violation',
#         'top_vehicle','workload_score','workload_rank',
#     ]
#     df = station_df[[c for c in keep if c in station_df.columns]].copy()
#     df.rename(columns={'approved': 'approved_count', 'rejected': 'rejected_count'}, inplace=True)
#     df.to_sql('station_workload', engine, if_exists='replace', index=False)
#     log.info(f"Written {len(df)} station rows.")


# def upsert_forecasts(forecast_df: pd.DataFrame, forecast_date: str):
#     engine = get_engine()
#     df = forecast_df.copy()
#     df['forecast_date'] = forecast_date
#     df['model_version'] = 'gbm_v2'
#     df.rename(columns={'predicted_violations': 'predicted_count'}, inplace=True)
#     if 'is_weekend' in df.columns:
#         df['is_weekend'] = df['is_weekend'].astype(bool)
#     keep = ['forecast_date','day_of_week','hour','month','is_weekend',
#             'predicted_count','model_version']
#     df = df[[c for c in keep if c in df.columns]]
#     df.to_sql('violation_forecasts', engine,
#               if_exists='append', index=False, chunksize=200)
#     log.info(f"Written {len(df)} forecast rows for {forecast_date}.")


# def upsert_heatmap(heatmap_df: pd.DataFrame):
#     engine = get_engine()
#     import datetime
#     df = heatmap_df.copy()
#     df['computed_date'] = datetime.date.today().isoformat()
#     df.rename(columns={'count': 'violation_count'}, inplace=True)
#     df.to_sql('temporal_heatmap', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} heatmap rows.")


# def upsert_patrol_plans(patrol_df: pd.DataFrame):
#     """Patrol plans depend on hotspot_clusters FK — sync AFTER clusters."""
#     engine = get_engine()
#     keep = ['cluster_id','station','risk_level','cri_score',
#             'patrol_priority','est_officers']
#     df = patrol_df[[c for c in keep if c in patrol_df.columns]].copy()
#     df['risk_level'] = df['risk_level'].astype(str)
#     with engine.connect() as conn:
#         existing_ids = set(
#             pd.read_sql(text("SELECT cluster_id FROM hotspot_clusters"), conn)['cluster_id']
#         )
#     df = df[df['cluster_id'].isin(existing_ids)]
#     if df.empty:
#         log.warning("No valid cluster_ids for patrol_plans — skipping.")
#         return
#     df.to_sql('patrol_plans', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} patrol plan rows.")


# # ── Query helpers ─────────────────────────────────────────────────────────────

# def query_critical_hotspots() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_critical_hotspots LIMIT 50"), conn)


# def query_station_dashboard() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_station_dashboard"), conn)


# def query_violations_by_station(station: str) -> pd.DataFrame:
#     sql = text("""
#         SELECT * FROM parking_violations
#         WHERE police_station = :station
#         ORDER BY created_datetime DESC LIMIT 1000
#     """)
#     with get_engine().connect() as conn:
#         return pd.read_sql(sql, conn, params={"station": station})


# def log_audit_event(event_type: str, details: dict):
#     try:
#         conn = get_connection()
#         with conn:
#             with conn.cursor() as cur:
#                 cur.execute(
#                     "INSERT INTO audit_log (event_type, details) VALUES (%s, %s)",
#                     (event_type, json.dumps(details))
#                 )
#         conn.close()
#     except Exception as e:
#         log.warning(f"Audit log failed: {e}")


# def test_connection() -> tuple[bool, str]:
#     """Return (success, message) — used by the DB sync guide."""
#     try:
#         conn = get_connection()
#         with conn.cursor() as cur:
#             cur.execute("SELECT version();")
#             ver = cur.fetchone()[0]
#         conn.close()
#         return True, f"Connected: {ver}"
#     except Exception as e:
#         return False, str(e)


# """
# ParkPulseAI – PostgreSQL Database Connector
# All connection settings come from src.utils.config (which reads .env).
# """
# import json
# import logging
# import pandas as pd
# from typing import Optional

# log = logging.getLogger(__name__)

# try:
#     import psycopg2
#     import psycopg2.extras
#     from sqlalchemy import create_engine, text
#     HAS_DB = True
# except ImportError:
#     HAS_DB = False

# def _cfg():
#     """Lazy-import config to avoid circular imports."""
#     from src.utils.config import cfg
#     return cfg


# def get_engine():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary sqlalchemy")
#     return create_engine(
#         _cfg().database_url,
#         pool_size=5, max_overflow=10, pool_pre_ping=True
#     )


# def get_connection():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary")
#     c = _cfg()
#     return psycopg2.connect(
#         host=c.pg_host, port=c.pg_port,
#         dbname=c.pg_db, user=c.pg_user, password=c.pg_password
#     )


# def bootstrap_schema(schema_path: str = "reports/schema.sql"):
#     """Create all tables and views if they don't exist."""
#     conn = get_connection()
#     with open(schema_path, "r") as f:
#         sql = f.read()
#     with conn:
#         with conn.cursor() as cur:
#             cur.execute(sql)
#     conn.close()
#     log.info("Schema bootstrapped.")


# # ── Bulk writers ──────────────────────────────────────────────────────────────

# def upsert_violations(df: pd.DataFrame):
#     engine = get_engine()
#     df_copy = df.copy()
#     for col in ['violation_list', 'offence_list']:
#         if col in df_copy.columns:
#             df_copy[col] = df_copy[col].apply(
#                 lambda x: json.dumps(x) if isinstance(x, list) else x
#             )
#     # Drop columns that don't exist in DB schema
#     keep = [
#         'id','latitude','longitude','location','vehicle_number','vehicle_type',
#         'violation_type','offence_code','primary_violation','num_violations',
#         'created_datetime','closed_datetime','modified_datetime','device_id',
#         'created_by_id','center_code','police_station','data_sent_to_scita',
#         'junction_name','has_junction','updated_vehicle_number','updated_vehicle_type',
#         'validation_status','validation_timestamp','hour','day_of_week',
#         'is_weekend','time_period','cluster_id',
#     ]
#     df_copy = df_copy[[c for c in keep if c in df_copy.columns]].copy()
#     # PostgreSQL BOOLEAN columns reject integer 0/1 — cast explicitly
#     for bool_col in ['has_junction', 'is_weekend', 'data_sent_to_scita']:
#         if bool_col in df_copy.columns:
#             df_copy[bool_col] = df_copy[bool_col].astype(bool)
#     df_copy.to_sql('parking_violations', engine,
#                    if_exists='append', index=False, method='multi', chunksize=500)
#     log.info(f"Upserted {len(df_copy):,} violation records.")


# def upsert_clusters(cluster_df: pd.DataFrame):
#     """Write hotspot cluster results to DB — drops with CASCADE to handle FK/view deps."""
#     engine = get_engine()
#     renamed = cluster_df.rename(columns={
#         'lat': 'centroid_lat', 'lon': 'centroid_lon',
#         'count': 'violation_count', 'station': 'dominant_station',
#         'junction': 'junction_proximity',
#     })
#     keep = [
#         'cluster_id','centroid_lat','centroid_lon','violation_count',
#         'violation_diversity','dominant_station','top_violation',
#         'junction_proximity','weekend_ratio','num_violations_avg',
#         'cri_score','risk_level','rank',
#     ]
#     renamed = renamed[[c for c in keep if c in renamed.columns]].copy()
#     renamed['risk_level'] = renamed['risk_level'].astype(str)

#     # Must drop views and patrol_plans FK first, then recreate after
#     with engine.connect() as conn:
#         conn.execute(text("DROP VIEW IF EXISTS v_critical_hotspots CASCADE"))
#         conn.execute(text("DROP VIEW IF EXISTS v_station_dashboard CASCADE"))
#         conn.execute(text("DROP VIEW IF EXISTS v_hourly_summary CASCADE"))
#         conn.execute(text("DROP TABLE IF EXISTS patrol_plans CASCADE"))
#         conn.execute(text("DROP TABLE IF EXISTS hotspot_clusters CASCADE"))
#         conn.commit()

#     renamed.to_sql('hotspot_clusters', engine,
#                    if_exists='replace', index=False, chunksize=200)

#     # Recreate views and patrol_plans table
#     with engine.connect() as conn:
#         conn.execute(text("""
#             CREATE TABLE IF NOT EXISTS patrol_plans (
#                 plan_id         SERIAL PRIMARY KEY,
#                 cluster_id      INTEGER REFERENCES hotspot_clusters(cluster_id),
#                 station         VARCHAR(60),
#                 risk_level      VARCHAR(10),
#                 cri_score       DOUBLE PRECISION,
#                 patrol_priority VARCHAR(20),
#                 est_officers    SMALLINT,
#                 suggested_shift VARCHAR(50),
#                 plan_date       DATE DEFAULT CURRENT_DATE,
#                 created_at      TIMESTAMPTZ DEFAULT NOW()
#             )
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_critical_hotspots AS
#             SELECT hc.cluster_id, hc.centroid_lat, hc.centroid_lon,
#                    hc.cri_score, hc.risk_level, hc.violation_count,
#                    hc.dominant_station, hc.top_violation,
#                    sw.total_violations AS station_total,
#                    sw.workload_rank    AS station_workload_rank
#             FROM hotspot_clusters hc
#             LEFT JOIN station_workload sw ON hc.dominant_station = sw.police_station
#             WHERE hc.risk_level IN ('CRITICAL','HIGH')
#             ORDER BY hc.cri_score DESC
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_station_dashboard AS
#             SELECT sw.*, COUNT(hc.cluster_id) AS active_critical_clusters
#             FROM station_workload sw
#             LEFT JOIN hotspot_clusters hc
#                 ON hc.dominant_station = sw.police_station
#                AND hc.risk_level IN ('CRITICAL','HIGH')
#             GROUP BY sw.station_id, sw.police_station, sw.center_code,
#                      sw.lat_center, sw.lon_center, sw.total_violations,
#                      sw.unique_vehicles, sw.hotspot_count, sw.weekend_violations,
#                      sw.approved_count, sw.rejected_count, sw.approval_rate,
#                      sw.top_violation, sw.top_vehicle, sw.workload_score,
#                      sw.workload_rank, sw.last_updated
#             ORDER BY sw.workload_rank
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_hourly_summary AS
#             SELECT hour, day_of_week,
#                    SUM(violation_count) AS total_violations,
#                    AVG(violation_count) AS avg_violations
#             FROM temporal_heatmap
#             GROUP BY hour, day_of_week ORDER BY day_of_week, hour
#         """))
#         conn.commit()

#     log.info(f"Written {len(renamed)} clusters + recreated views.")


# def upsert_station_workload(station_df: pd.DataFrame):
#     engine = get_engine()
#     keep = [
#         'police_station','lat_center','lon_center','total_violations',
#         'unique_vehicles','hotspot_count','weekend_violations',
#         'approved','rejected','approval_rate','top_violation',
#         'top_vehicle','workload_score','workload_rank',
#     ]
#     df = station_df[[c for c in keep if c in station_df.columns]].copy()
#     df.rename(columns={'approved': 'approved_count', 'rejected': 'rejected_count'}, inplace=True)
#     df.to_sql('station_workload', engine, if_exists='replace', index=False)
#     log.info(f"Written {len(df)} station rows.")


# def upsert_forecasts(forecast_df: pd.DataFrame, forecast_date: str):
#     engine = get_engine()
#     df = forecast_df.copy()
#     df['forecast_date'] = forecast_date
#     df['model_version'] = 'gbm_v2'
#     df.rename(columns={'predicted_violations': 'predicted_count'}, inplace=True)
#     if 'is_weekend' in df.columns:
#         df['is_weekend'] = df['is_weekend'].astype(bool)
#     keep = ['forecast_date','day_of_week','hour','month','is_weekend',
#             'predicted_count','model_version']
#     df = df[[c for c in keep if c in df.columns]]
#     df.to_sql('violation_forecasts', engine,
#               if_exists='append', index=False, chunksize=200)
#     log.info(f"Written {len(df)} forecast rows for {forecast_date}.")


# def upsert_heatmap(heatmap_df: pd.DataFrame):
#     engine = get_engine()
#     import datetime
#     df = heatmap_df.copy()
#     df['computed_date'] = datetime.date.today().isoformat()
#     df.rename(columns={'count': 'violation_count'}, inplace=True)
#     df.to_sql('temporal_heatmap', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} heatmap rows.")


# def upsert_patrol_plans(patrol_df: pd.DataFrame):
#     """Patrol plans depend on hotspot_clusters FK — sync AFTER clusters."""
#     engine = get_engine()
#     keep = ['cluster_id','station','risk_level','cri_score',
#             'patrol_priority','est_officers']
#     df = patrol_df[[c for c in keep if c in patrol_df.columns]].copy()
#     df['risk_level'] = df['risk_level'].astype(str)
#     with engine.connect() as conn:
#         existing_ids = set(
#             pd.read_sql(text("SELECT cluster_id FROM hotspot_clusters"), conn)['cluster_id']
#         )
#     df = df[df['cluster_id'].isin(existing_ids)]
#     if df.empty:
#         log.warning("No valid cluster_ids for patrol_plans — skipping.")
#         return
#     df.to_sql('patrol_plans', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} patrol plan rows.")


# # ── Query helpers ─────────────────────────────────────────────────────────────

# def query_critical_hotspots() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_critical_hotspots LIMIT 50"), conn)


# def query_station_dashboard() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_station_dashboard"), conn)


# def query_violations_by_station(station: str) -> pd.DataFrame:
#     sql = text("""
#         SELECT * FROM parking_violations
#         WHERE police_station = :station
#         ORDER BY created_datetime DESC LIMIT 1000
#     """)
#     with get_engine().connect() as conn:
#         return pd.read_sql(sql, conn, params={"station": station})


# def log_audit_event(event_type: str, details: dict):
#     try:
#         conn = get_connection()
#         with conn:
#             with conn.cursor() as cur:
#                 cur.execute(
#                     "INSERT INTO audit_log (event_type, details) VALUES (%s, %s)",
#                     (event_type, json.dumps(details))
#                 )
#         conn.close()
#     except Exception as e:
#         log.warning(f"Audit log failed: {e}")


# def test_connection() -> tuple[bool, str]:
#     """Return (success, message) — used by the DB sync guide."""
#     try:
#         conn = get_connection()
#         with conn.cursor() as cur:
#             cur.execute("SELECT version();")
#             ver = cur.fetchone()[0]
#         conn.close()
#         return True, f"Connected: {ver}"
#     except Exception as e:
#         return False, str(e)


# """
# ParkPulseAI – PostgreSQL Database Connector
# All connection settings come from src.utils.config (which reads .env).
# """
# import json
# import logging
# import pandas as pd
# from typing import Optional

# log = logging.getLogger(__name__)

# try:
#     import psycopg2
#     import psycopg2.extras
#     from sqlalchemy import create_engine, text
#     HAS_DB = True
# except ImportError:
#     HAS_DB = False

# def _cfg():
#     """Lazy-import config to avoid circular imports."""
#     from src.utils.config import cfg
#     return cfg


# def get_engine():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary sqlalchemy")
#     return create_engine(
#         _cfg().database_url,
#         pool_size=5, max_overflow=10, pool_pre_ping=True
#     )


# def get_connection():
#     if not HAS_DB:
#         raise RuntimeError("Run: pip install psycopg2-binary")
#     c = _cfg()
#     return psycopg2.connect(
#         host=c.pg_host, port=c.pg_port,
#         dbname=c.pg_db, user=c.pg_user, password=c.pg_password
#     )


# def bootstrap_schema(schema_path: str = "reports/schema.sql"):
#     """Create all tables and views if they don't exist."""
#     conn = get_connection()
#     with open(schema_path, "r") as f:
#         sql = f.read()
#     with conn:
#         with conn.cursor() as cur:
#             cur.execute(sql)
#     conn.close()
#     log.info("Schema bootstrapped.")


# # ── Bulk writers ──────────────────────────────────────────────────────────────

# def upsert_violations(df: pd.DataFrame):
#     engine = get_engine()
#     df_copy = df.copy()
#     for col in ['violation_list', 'offence_list']:
#         if col in df_copy.columns:
#             df_copy[col] = df_copy[col].apply(
#                 lambda x: json.dumps(x) if isinstance(x, list) else x
#             )
#     # Drop columns that don't exist in DB schema
#     keep = [
#         'id','latitude','longitude','location','vehicle_number','vehicle_type',
#         'violation_type','offence_code','primary_violation','num_violations',
#         'created_datetime','closed_datetime','modified_datetime','device_id',
#         'created_by_id','center_code','police_station','data_sent_to_scita',
#         'junction_name','has_junction','updated_vehicle_number','updated_vehicle_type',
#         'validation_status','validation_timestamp','hour','day_of_week',
#         'is_weekend','time_period','cluster_id',
#     ]
#     df_copy = df_copy[[c for c in keep if c in df_copy.columns]].copy()
#     # PostgreSQL BOOLEAN columns reject integer 0/1 — cast explicitly
#     for bool_col in ['has_junction', 'is_weekend', 'data_sent_to_scita']:
#         if bool_col in df_copy.columns:
#             df_copy[bool_col] = df_copy[bool_col].astype(bool)
#     df_copy.to_sql('parking_violations', engine,
#                    if_exists='append', index=False, method='multi', chunksize=500)
#     log.info(f"Upserted {len(df_copy):,} violation records.")


# def upsert_clusters(cluster_df: pd.DataFrame):
#     """Write hotspot cluster results to DB — drops with CASCADE to handle FK/view deps."""
#     engine = get_engine()
#     renamed = cluster_df.rename(columns={
#         'lat': 'centroid_lat', 'lon': 'centroid_lon',
#         'count': 'violation_count', 'station': 'dominant_station',
#         'junction': 'junction_proximity',
#     })
#     keep = [
#         'cluster_id','centroid_lat','centroid_lon','violation_count',
#         'violation_diversity','dominant_station','top_violation',
#         'junction_proximity','weekend_ratio','num_violations_avg',
#         'cri_score','risk_level','rank',
#     ]
#     renamed = renamed[[c for c in keep if c in renamed.columns]].copy()
#     renamed['risk_level'] = renamed['risk_level'].astype(str)

#     # Must drop views and patrol_plans FK first, then recreate after
#     with engine.connect() as conn:
#         conn.execute(text("DROP VIEW IF EXISTS v_critical_hotspots CASCADE"))
#         conn.execute(text("DROP VIEW IF EXISTS v_station_dashboard CASCADE"))
#         conn.execute(text("DROP VIEW IF EXISTS v_hourly_summary CASCADE"))
#         conn.execute(text("DROP TABLE IF EXISTS patrol_plans CASCADE"))
#         conn.execute(text("DROP TABLE IF EXISTS hotspot_clusters CASCADE"))
#         conn.commit()

#     renamed.to_sql('hotspot_clusters', engine,
#                    if_exists='replace', index=False, chunksize=200)

#     # Recreate views and patrol_plans table
#     with engine.connect() as conn:
#         conn.execute(text("""
#             CREATE TABLE IF NOT EXISTS patrol_plans (
#                 plan_id         SERIAL PRIMARY KEY,
#                 cluster_id      INTEGER REFERENCES hotspot_clusters(cluster_id),
#                 station         VARCHAR(60),
#                 risk_level      VARCHAR(10),
#                 cri_score       DOUBLE PRECISION,
#                 patrol_priority VARCHAR(20),
#                 est_officers    SMALLINT,
#                 suggested_shift VARCHAR(50),
#                 plan_date       DATE DEFAULT CURRENT_DATE,
#                 created_at      TIMESTAMPTZ DEFAULT NOW()
#             )
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_critical_hotspots AS
#             SELECT hc.cluster_id, hc.centroid_lat, hc.centroid_lon,
#                    hc.cri_score, hc.risk_level, hc.violation_count,
#                    hc.dominant_station, hc.top_violation,
#                    sw.total_violations AS station_total,
#                    sw.workload_rank    AS station_workload_rank
#             FROM hotspot_clusters hc
#             LEFT JOIN station_workload sw ON hc.dominant_station = sw.police_station
#             WHERE hc.risk_level IN ('CRITICAL','HIGH')
#             ORDER BY hc.cri_score DESC
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_station_dashboard AS
#             SELECT sw.*, COUNT(hc.cluster_id) AS active_critical_clusters
#             FROM station_workload sw
#             LEFT JOIN hotspot_clusters hc
#                 ON hc.dominant_station = sw.police_station
#                AND hc.risk_level IN ('CRITICAL','HIGH')
#             GROUP BY sw.police_station, sw.center_code,
#                      sw.lat_center, sw.lon_center, sw.total_violations,
#                      sw.unique_vehicles, sw.hotspot_count, sw.weekend_violations,
#                      sw.approved_count, sw.rejected_count, sw.approval_rate,
#                      sw.top_violation, sw.top_vehicle, sw.workload_score,
#                      sw.workload_rank, sw.last_updated
#             ORDER BY sw.workload_rank
#         """))
#         conn.execute(text("""
#             CREATE OR REPLACE VIEW v_hourly_summary AS
#             SELECT hour, day_of_week,
#                    SUM(violation_count) AS total_violations,
#                    AVG(violation_count) AS avg_violations
#             FROM temporal_heatmap
#             GROUP BY hour, day_of_week ORDER BY day_of_week, hour
#         """))
#         conn.commit()

#     log.info(f"Written {len(renamed)} clusters + recreated views.")


# def upsert_station_workload(station_df: pd.DataFrame):
#     """Replace station workload data — truncates first to avoid schema drift."""
#     engine = get_engine()
#     keep = [
#         'police_station','lat_center','lon_center','total_violations',
#         'unique_vehicles','hotspot_count','weekend_violations',
#         'approved','rejected','approval_rate','top_violation',
#         'top_vehicle','workload_score','workload_rank',
#     ]
#     df = station_df[[c for c in keep if c in station_df.columns]].copy()
#     df.rename(columns={'approved': 'approved_count', 'rejected': 'rejected_count'}, inplace=True)
#     # Truncate + re-insert instead of replace (which would drop schema constraints)
#     with engine.connect() as conn:
#         conn.execute(text("TRUNCATE TABLE station_workload CASCADE"))
#         conn.commit()
#     df.to_sql('station_workload', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} station rows.")


# def upsert_forecasts(forecast_df: pd.DataFrame, forecast_date: str):
#     engine = get_engine()
#     df = forecast_df.copy()
#     df['forecast_date'] = forecast_date
#     df['model_version'] = 'gbm_v2'
#     df.rename(columns={'predicted_violations': 'predicted_count'}, inplace=True)
#     if 'is_weekend' in df.columns:
#         df['is_weekend'] = df['is_weekend'].astype(bool)
#     keep = ['forecast_date','day_of_week','hour','month','is_weekend',
#             'predicted_count','model_version']
#     df = df[[c for c in keep if c in df.columns]]
#     df.to_sql('violation_forecasts', engine,
#               if_exists='append', index=False, chunksize=200)
#     log.info(f"Written {len(df)} forecast rows for {forecast_date}.")


# def upsert_heatmap(heatmap_df: pd.DataFrame):
#     engine = get_engine()
#     import datetime
#     df = heatmap_df.copy()
#     df['computed_date'] = datetime.date.today().isoformat()
#     df.rename(columns={'count': 'violation_count'}, inplace=True)
#     df.to_sql('temporal_heatmap', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} heatmap rows.")


# def upsert_patrol_plans(patrol_df: pd.DataFrame):
#     """Patrol plans depend on hotspot_clusters FK — sync AFTER clusters."""
#     engine = get_engine()
#     keep = ['cluster_id','station','risk_level','cri_score',
#             'patrol_priority','est_officers']
#     df = patrol_df[[c for c in keep if c in patrol_df.columns]].copy()
#     df['risk_level'] = df['risk_level'].astype(str)
#     with engine.connect() as conn:
#         existing_ids = set(
#             pd.read_sql(text("SELECT cluster_id FROM hotspot_clusters"), conn)['cluster_id']
#         )
#     df = df[df['cluster_id'].isin(existing_ids)]
#     if df.empty:
#         log.warning("No valid cluster_ids for patrol_plans — skipping.")
#         return
#     df.to_sql('patrol_plans', engine, if_exists='append', index=False)
#     log.info(f"Written {len(df)} patrol plan rows.")


# # ── Query helpers ─────────────────────────────────────────────────────────────

# def query_critical_hotspots() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_critical_hotspots LIMIT 50"), conn)


# def query_station_dashboard() -> pd.DataFrame:
#     with get_engine().connect() as conn:
#         return pd.read_sql(text("SELECT * FROM v_station_dashboard"), conn)


# def query_violations_by_station(station: str) -> pd.DataFrame:
#     sql = text("""
#         SELECT * FROM parking_violations
#         WHERE police_station = :station
#         ORDER BY created_datetime DESC LIMIT 1000
#     """)
#     with get_engine().connect() as conn:
#         return pd.read_sql(sql, conn, params={"station": station})


# def log_audit_event(event_type: str, details: dict):
#     try:
#         conn = get_connection()
#         with conn:
#             with conn.cursor() as cur:
#                 cur.execute(
#                     "INSERT INTO audit_log (event_type, details) VALUES (%s, %s)",
#                     (event_type, json.dumps(details))
#                 )
#         conn.close()
#     except Exception as e:
#         log.warning(f"Audit log failed: {e}")


# def test_connection() -> tuple[bool, str]:
#     """Return (success, message) — used by the DB sync guide."""
#     try:
#         conn = get_connection()
#         with conn.cursor() as cur:
#             cur.execute("SELECT version();")
#             ver = cur.fetchone()[0]
#         conn.close()
#         return True, f"Connected: {ver}"
#     except Exception as e:
#         return False, str(e)

"""
ParkPulseAI – PostgreSQL Database Connector
All connection settings come from src.utils.config (which reads .env).
"""
import json
import logging
import pandas as pd
from typing import Optional

log = logging.getLogger(__name__)

try:
    import psycopg2
    import psycopg2.extras
    from sqlalchemy import create_engine, text
    HAS_DB = True
except ImportError:
    HAS_DB = False

def _cfg():
    """Lazy-import config to avoid circular imports."""
    from src.utils.config import cfg
    return cfg


def get_engine():
    if not HAS_DB:
        raise RuntimeError("Run: pip install psycopg2-binary sqlalchemy")
    return create_engine(
        _cfg().database_url,
        pool_size=5, max_overflow=10, pool_pre_ping=True
    )


def get_connection():
    if not HAS_DB:
        raise RuntimeError("Run: pip install psycopg2-binary")
    c = _cfg()
    return psycopg2.connect(
        host=c.pg_host, port=c.pg_port,
        dbname=c.pg_db, user=c.pg_user, password=c.pg_password
    )


def bootstrap_schema(schema_path: str = "reports/schema.sql"):
    """
    Drop all ParkPulseAI objects then recreate from schema.sql.
    DROP first guarantees stale tables from previous broken runs never
    block recreation (CREATE TABLE IF NOT EXISTS silently skips them).
    """
    DROP_SQL = """
        DROP VIEW  IF EXISTS v_station_dashboard   CASCADE;
        DROP VIEW  IF EXISTS v_critical_hotspots   CASCADE;
        DROP VIEW  IF EXISTS v_hourly_summary       CASCADE;
        DROP TABLE IF EXISTS patrol_plans           CASCADE;
        DROP TABLE IF EXISTS repeat_offenders       CASCADE;
        DROP TABLE IF EXISTS violation_forecasts    CASCADE;
        DROP TABLE IF EXISTS temporal_heatmap       CASCADE;
        DROP TABLE IF EXISTS station_workload       CASCADE;
        DROP TABLE IF EXISTS hotspot_clusters       CASCADE;
        DROP TABLE IF EXISTS parking_violations     CASCADE;
        DROP TABLE IF EXISTS audit_log              CASCADE;
    """
    conn = get_connection()
    with open(schema_path, "r") as f:
        sql = f.read()
    with conn:
        with conn.cursor() as cur:
            cur.execute(DROP_SQL)
            cur.execute(sql)
    conn.close()
    log.info("Schema bootstrapped (clean drop + recreate).")


# ── Bulk writers ──────────────────────────────────────────────────────────────

def upsert_violations(df: pd.DataFrame):
    engine = get_engine()
    df_copy = df.copy()
    for col in ['violation_list', 'offence_list']:
        if col in df_copy.columns:
            df_copy[col] = df_copy[col].apply(
                lambda x: json.dumps(x) if isinstance(x, list) else x
            )
    # Drop columns that don't exist in DB schema
    keep = [
        'id','latitude','longitude','location','vehicle_number','vehicle_type',
        'violation_type','offence_code','primary_violation','num_violations',
        'created_datetime','closed_datetime','modified_datetime','device_id',
        'created_by_id','center_code','police_station','data_sent_to_scita',
        'junction_name','has_junction','updated_vehicle_number','updated_vehicle_type',
        'validation_status','validation_timestamp','hour','day_of_week',
        'is_weekend','time_period','cluster_id',
    ]
    df_copy = df_copy[[c for c in keep if c in df_copy.columns]].copy()
    # PostgreSQL BOOLEAN columns reject integer 0/1 — cast explicitly
    for bool_col in ['has_junction', 'is_weekend', 'data_sent_to_scita']:
        if bool_col in df_copy.columns:
            df_copy[bool_col] = df_copy[bool_col].astype(bool)
    df_copy.to_sql('parking_violations', engine,
                   if_exists='append', index=False, method='multi', chunksize=500)
    log.info(f"Upserted {len(df_copy):,} violation records.")


def upsert_clusters(cluster_df: pd.DataFrame):
    """Write hotspot cluster results to DB — drops with CASCADE to handle FK/view deps."""
    engine = get_engine()
    renamed = cluster_df.rename(columns={
        'lat': 'centroid_lat', 'lon': 'centroid_lon',
        'count': 'violation_count', 'station': 'dominant_station',
        'junction': 'junction_proximity',
    })
    keep = [
        'cluster_id','centroid_lat','centroid_lon','violation_count',
        'violation_diversity','dominant_station','top_violation',
        'junction_proximity','weekend_ratio','num_violations_avg',
        'cri_score','risk_level','rank',
    ]
    renamed = renamed[[c for c in keep if c in renamed.columns]].copy()
    renamed['risk_level'] = renamed['risk_level'].astype(str)

    # Must drop views and patrol_plans FK first, then recreate after
    with engine.connect() as conn:
        conn.execute(text("DROP VIEW IF EXISTS v_critical_hotspots CASCADE"))
        conn.execute(text("DROP VIEW IF EXISTS v_station_dashboard CASCADE"))
        conn.execute(text("DROP VIEW IF EXISTS v_hourly_summary CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS patrol_plans CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS hotspot_clusters CASCADE"))
        conn.commit()

    renamed.to_sql('hotspot_clusters', engine,
                   if_exists='replace', index=False, chunksize=200)

    # Recreate views and patrol_plans table
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS patrol_plans (
                plan_id         SERIAL PRIMARY KEY,
                cluster_id      INTEGER REFERENCES hotspot_clusters(cluster_id),
                station         VARCHAR(60),
                risk_level      VARCHAR(10),
                cri_score       DOUBLE PRECISION,
                patrol_priority VARCHAR(20),
                est_officers    SMALLINT,
                suggested_shift VARCHAR(50),
                plan_date       DATE DEFAULT CURRENT_DATE,
                created_at      TIMESTAMPTZ DEFAULT NOW()
            )
        """))
        conn.execute(text("""
            CREATE OR REPLACE VIEW v_critical_hotspots AS
            SELECT hc.cluster_id, hc.centroid_lat, hc.centroid_lon,
                   hc.cri_score, hc.risk_level, hc.violation_count,
                   hc.dominant_station, hc.top_violation,
                   sw.total_violations AS station_total,
                   sw.workload_rank    AS station_workload_rank
            FROM hotspot_clusters hc
            LEFT JOIN station_workload sw ON hc.dominant_station = sw.police_station
            WHERE hc.risk_level IN ('CRITICAL','HIGH')
            ORDER BY hc.cri_score DESC
        """))
        conn.execute(text("""
            CREATE OR REPLACE VIEW v_station_dashboard AS
            SELECT sw.*, COUNT(hc.cluster_id) AS active_critical_clusters
            FROM station_workload sw
            LEFT JOIN hotspot_clusters hc
                ON hc.dominant_station = sw.police_station
               AND hc.risk_level IN ('CRITICAL','HIGH')
            GROUP BY sw.police_station, sw.center_code,
                     sw.lat_center, sw.lon_center, sw.total_violations,
                     sw.unique_vehicles, sw.hotspot_count, sw.weekend_violations,
                     sw.approved_count, sw.rejected_count, sw.approval_rate,
                     sw.top_violation, sw.top_vehicle, sw.workload_score,
                     sw.workload_rank, sw.last_updated
            ORDER BY sw.workload_rank
        """))
        conn.execute(text("""
            CREATE OR REPLACE VIEW v_hourly_summary AS
            SELECT hour, day_of_week,
                   SUM(violation_count) AS total_violations,
                   AVG(violation_count) AS avg_violations
            FROM temporal_heatmap
            GROUP BY hour, day_of_week ORDER BY day_of_week, hour
        """))
        conn.commit()

    log.info(f"Written {len(renamed)} clusters + recreated views.")


def upsert_station_workload(station_df: pd.DataFrame):
    """Replace station workload data — truncates first to avoid schema drift."""
    engine = get_engine()
    keep = [
        'police_station','lat_center','lon_center','total_violations',
        'unique_vehicles','hotspot_count','weekend_violations',
        'approved','rejected','approval_rate','top_violation',
        'top_vehicle','workload_score','workload_rank',
    ]
    df = station_df[[c for c in keep if c in station_df.columns]].copy()
    df.rename(columns={'approved': 'approved_count', 'rejected': 'rejected_count'}, inplace=True)
    # Truncate + re-insert instead of replace (which would drop schema constraints)
    with engine.connect() as conn:
        conn.execute(text("TRUNCATE TABLE station_workload CASCADE"))
        conn.commit()
    df.to_sql('station_workload', engine, if_exists='append', index=False)
    log.info(f"Written {len(df)} station rows.")


def upsert_forecasts(forecast_df: pd.DataFrame, forecast_date: str):
    engine = get_engine()
    df = forecast_df.copy()
    df['forecast_date'] = forecast_date
    df['model_version'] = 'gbm_v2'
    df.rename(columns={'predicted_violations': 'predicted_count'}, inplace=True)
    if 'is_weekend' in df.columns:
        df['is_weekend'] = df['is_weekend'].astype(bool)
    keep = ['forecast_date','day_of_week','hour','month','is_weekend',
            'predicted_count','model_version']
    df = df[[c for c in keep if c in df.columns]]
    df.to_sql('violation_forecasts', engine,
              if_exists='append', index=False, chunksize=200)
    log.info(f"Written {len(df)} forecast rows for {forecast_date}.")


def upsert_heatmap(heatmap_df: pd.DataFrame):
    engine = get_engine()
    import datetime
    df = heatmap_df.copy()
    df['computed_date'] = datetime.date.today().isoformat()
    df.rename(columns={'count': 'violation_count'}, inplace=True)
    df.to_sql('temporal_heatmap', engine, if_exists='append', index=False)
    log.info(f"Written {len(df)} heatmap rows.")


def upsert_patrol_plans(patrol_df: pd.DataFrame):
    """Patrol plans depend on hotspot_clusters FK — sync AFTER clusters."""
    engine = get_engine()
    keep = ['cluster_id','station','risk_level','cri_score',
            'patrol_priority','est_officers']
    df = patrol_df[[c for c in keep if c in patrol_df.columns]].copy()
    df['risk_level'] = df['risk_level'].astype(str)
    with engine.connect() as conn:
        existing_ids = set(
            pd.read_sql(text("SELECT cluster_id FROM hotspot_clusters"), conn)['cluster_id']
        )
    df = df[df['cluster_id'].isin(existing_ids)]
    if df.empty:
        log.warning("No valid cluster_ids for patrol_plans — skipping.")
        return
    df.to_sql('patrol_plans', engine, if_exists='append', index=False)
    log.info(f"Written {len(df)} patrol plan rows.")


# ── Query helpers ─────────────────────────────────────────────────────────────

def query_critical_hotspots() -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text("SELECT * FROM v_critical_hotspots LIMIT 50"), conn)


def query_station_dashboard() -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text("SELECT * FROM v_station_dashboard"), conn)


def query_violations_by_station(station: str) -> pd.DataFrame:
    sql = text("""
        SELECT * FROM parking_violations
        WHERE police_station = :station
        ORDER BY created_datetime DESC LIMIT 1000
    """)
    with get_engine().connect() as conn:
        return pd.read_sql(sql, conn, params={"station": station})


def log_audit_event(event_type: str, details: dict):
    try:
        conn = get_connection()
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO audit_log (event_type, details) VALUES (%s, %s)",
                    (event_type, json.dumps(details))
                )
        conn.close()
    except Exception as e:
        log.warning(f"Audit log failed: {e}")


def test_connection() -> tuple[bool, str]:
    """Return (success, message) — used by the DB sync guide."""
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            ver = cur.fetchone()[0]
        conn.close()
        return True, f"Connected: {ver}"
    except Exception as e:
        return False, str(e)