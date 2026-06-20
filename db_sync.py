"""
ParkPulseAI – Database Sync Tool
Run this script directly to sync all processed artifacts to PostgreSQL.

Usage:
    cd ParkPulseAI
    python db_sync.py             # full sync (all tables)
    python db_sync.py --test      # just test the connection
    python db_sync.py --table violations   # sync only one table
    python db_sync.py --schema-only        # only create/update schema
"""
import argparse
import logging
import sys
import os
import datetime

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s – %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("ParkPulseAI.DBSync")

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from src.utils.config import cfg

PROC = cfg.processed_dir
SCHEMA = os.path.join(ROOT, "reports", "schema.sql")

# ── Helpers ───────────────────────────────────────────────────────────────────

def banner(msg: str):
    log.info("─" * 55)
    log.info(f"  {msg}")
    log.info("─" * 55)


def check_artifacts():
    """Ensure pipeline has been run and parquet files exist."""
    required = [
        "cleaned.parquet", "hotspot_features.parquet",
        "station_features.parquet", "forecast_features.parquet",
        "hour_day_heatmap.parquet", "patrol_recommendations.parquet",
    ]
    missing = [f for f in required if not os.path.exists(os.path.join(PROC, f))]
    if missing:
        log.error("Missing processed artifacts:")
        for m in missing:
            log.error(f"  ✗ {PROC}/{m}")
        log.error("Run `python pipeline.py` first to generate them.")
        sys.exit(1)
    log.info(f"✓ All {len(required)} artifact files present.")


# ── Steps ─────────────────────────────────────────────────────────────────────

def step_test_connection():
    banner("Testing PostgreSQL Connection")
    log.info(f"  Host:     {cfg.pg_host}:{cfg.pg_port}")
    log.info(f"  Database: {cfg.pg_db}")
    log.info(f"  User:     {cfg.pg_user}")
    from src.utils.db_connector import test_connection
    ok, msg = test_connection()
    if ok:
        log.info(f"  ✅ {msg}")
    else:
        log.error(f"  ✗ Connection failed: {msg}")
        log.error("")
        log.error("  Troubleshooting:")
        log.error("  1. Is PostgreSQL running?  →  sudo systemctl start postgresql")
        log.error("  2. Does the database exist? →  createdb parkpulse")
        log.error("  3. Check credentials in .env")
        sys.exit(1)
    return ok


def step_bootstrap_schema():
    banner("Bootstrapping Schema")
    from src.utils.db_connector import bootstrap_schema
    bootstrap_schema(SCHEMA)
    log.info("  ✅ Tables and views created / verified.")


def step_sync_violations():
    banner("Syncing: parking_violations")
    import pandas as pd
    from src.utils.db_connector import upsert_violations
    df = pd.read_parquet(os.path.join(PROC, "cleaned.parquet"))
    log.info(f"  Rows to sync: {len(df):,}")
    upsert_violations(df)
    log.info("  ✅ violations synced.")


def step_sync_clusters():
    banner("Syncing: hotspot_clusters")
    import pandas as pd
    from src.utils.db_connector import upsert_clusters
    df = pd.read_parquet(os.path.join(PROC, "hotspot_features.parquet"))
    log.info(f"  Clusters to sync: {len(df)}")
    upsert_clusters(df)
    log.info("  ✅ clusters synced.")


def step_sync_stations():
    banner("Syncing: station_workload")
    import pandas as pd
    from src.utils.db_connector import upsert_station_workload
    df = pd.read_parquet(os.path.join(PROC, "station_features.parquet"))
    log.info(f"  Stations to sync: {len(df)}")
    upsert_station_workload(df)
    log.info("  ✅ station_workload synced.")


def step_sync_forecasts():
    banner("Syncing: violation_forecasts")
    import pandas as pd
    from src.utils.db_connector import upsert_forecasts
    df = pd.read_parquet(os.path.join(PROC, "forecast_features.parquet"))
    today = datetime.date.today().isoformat()
    log.info(f"  Forecast rows: {len(df)} · date label: {today}")
    upsert_forecasts(df, today)
    log.info("  ✅ forecasts synced.")


def step_sync_heatmap():
    banner("Syncing: temporal_heatmap")
    import pandas as pd
    from src.utils.db_connector import upsert_heatmap
    df = pd.read_parquet(os.path.join(PROC, "hour_day_heatmap.parquet"))
    log.info(f"  Heatmap rows: {len(df)}")
    upsert_heatmap(df)
    log.info("  ✅ heatmap synced.")


def step_sync_patrol():
    banner("Syncing: patrol_plans")
    import pandas as pd
    from src.utils.db_connector import upsert_patrol_plans
    df = pd.read_parquet(os.path.join(PROC, "patrol_recommendations.parquet"))
    log.info(f"  Patrol plan rows: {len(df)}")
    upsert_patrol_plans(df)
    log.info("  ✅ patrol_plans synced.")


def step_audit(tables_synced: list):
    from src.utils.db_connector import log_audit_event
    log_audit_event("DB_SYNC", {
        "tables": tables_synced,
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "processed_dir": PROC,
    })
    log.info("  ✅ Audit log entry written.")


# ── Table registry ────────────────────────────────────────────────────────────

TABLE_STEPS = {
    "violations": step_sync_violations,
    "clusters":   step_sync_clusters,
    "stations":   step_sync_stations,
    "forecasts":  step_sync_forecasts,
    "heatmap":    step_sync_heatmap,
    "patrol":     step_sync_patrol,
}

# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="ParkPulseAI – PostgreSQL Sync Tool")
    parser.add_argument("--test",        action="store_true", help="Only test DB connection")
    parser.add_argument("--schema-only", action="store_true", help="Only run schema bootstrap")
    parser.add_argument("--table",       choices=list(TABLE_STEPS.keys()),
                        help="Sync only one specific table")
    args = parser.parse_args()

    log.info("=" * 55)
    log.info("  ParkPulseAI – Database Sync Tool")
    log.info(f"  Target: {cfg.pg_user}@{cfg.pg_host}:{cfg.pg_port}/{cfg.pg_db}")
    log.info("=" * 55)

    # Validate config
    warnings = cfg.validate()
    db_warn = [w for w in warnings if "PG_" in w or "password" in w.lower()]
    if db_warn:
        for w in db_warn:
            log.warning(f"Config: {w}")

    # Always test connection first
    step_test_connection()

    if args.test:
        log.info("Connection test passed. Exiting (--test mode).")
        return

    step_bootstrap_schema()

    if args.schema_only:
        log.info("Schema bootstrap complete. Exiting (--schema-only mode).")
        return

    check_artifacts()

    if args.table:
        TABLE_STEPS[args.table]()
        step_audit([args.table])
    else:
        synced = []
        for name, fn in TABLE_STEPS.items():
            try:
                fn()
                synced.append(name)
            except Exception as e:
                log.error(f"Failed to sync '{name}': {e}")
        step_audit(synced)

    log.info("")
    log.info("✅ Database sync complete.")
    log.info("")
    log.info("   Useful queries:")
    log.info("   SELECT * FROM v_critical_hotspots;")
    log.info("   SELECT * FROM v_station_dashboard;")
    log.info("   SELECT * FROM v_hourly_summary;")
    log.info("")


if __name__ == "__main__":
    main()
