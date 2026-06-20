-- ============================================================
--  ParkPulseAI – PostgreSQL Schema
--  Bengaluru Traffic Enforcement Intelligence System
-- ============================================================

-- ── Core violations table ────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS parking_violations (
    id                          VARCHAR(20) PRIMARY KEY,
    latitude                    DOUBLE PRECISION NOT NULL,
    longitude                   DOUBLE PRECISION NOT NULL,
    location                    TEXT,
    vehicle_number              VARCHAR(20),
    vehicle_type                VARCHAR(30),
    violation_type              TEXT,
    offence_code                TEXT,
    primary_violation           VARCHAR(100),
    num_violations              SMALLINT DEFAULT 1,
    created_datetime            TIMESTAMPTZ NOT NULL,
    closed_datetime             TIMESTAMPTZ,
    modified_datetime           TIMESTAMPTZ,
    device_id                   VARCHAR(20),
    created_by_id               VARCHAR(20),
    center_code                 INTEGER,
    police_station              VARCHAR(60),
    data_sent_to_scita          BOOLEAN DEFAULT FALSE,
    junction_name               VARCHAR(120),
    has_junction                BOOLEAN DEFAULT FALSE,
    action_taken_timestamp      TIMESTAMPTZ,
    data_sent_to_scita_timestamp TIMESTAMPTZ,
    updated_vehicle_number      VARCHAR(20),
    updated_vehicle_type        VARCHAR(30),
    validation_status           VARCHAR(20) DEFAULT 'processing',
    validation_timestamp        TIMESTAMPTZ,
    hour                        SMALLINT,
    day_of_week                 SMALLINT,
    is_weekend                  BOOLEAN DEFAULT FALSE,
    time_period                 VARCHAR(12),
    cluster_id                  INTEGER DEFAULT -1,
    ingested_at                 TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pv_location  ON parking_violations (latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_pv_station   ON parking_violations (police_station);
CREATE INDEX IF NOT EXISTS idx_pv_created   ON parking_violations (created_datetime DESC);
CREATE INDEX IF NOT EXISTS idx_pv_vehicle   ON parking_violations (vehicle_number);
CREATE INDEX IF NOT EXISTS idx_pv_cluster   ON parking_violations (cluster_id);
CREATE INDEX IF NOT EXISTS idx_pv_violation ON parking_violations (primary_violation);

-- ── Hotspot clusters ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS hotspot_clusters (
    cluster_id              INTEGER PRIMARY KEY,
    centroid_lat            DOUBLE PRECISION NOT NULL,
    centroid_lon            DOUBLE PRECISION NOT NULL,
    violation_count         INTEGER NOT NULL,
    violation_diversity     SMALLINT,
    dominant_station        VARCHAR(60),
    top_violation           VARCHAR(100),
    junction_proximity      DOUBLE PRECISION,
    weekend_ratio           DOUBLE PRECISION,
    num_violations_avg      DOUBLE PRECISION,
    cri_score               DOUBLE PRECISION,
    risk_level              VARCHAR(10) CHECK (risk_level IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    rank                    INTEGER,
    computed_at             TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_hc_risk  ON hotspot_clusters (risk_level);
CREATE INDEX IF NOT EXISTS idx_hc_score ON hotspot_clusters (cri_score DESC);

-- ── Police station workload ──────────────────────────────────────────────────
-- Note: no station_id SERIAL — table is replaced wholesale by db_sync.
-- police_station is the natural unique key.
CREATE TABLE IF NOT EXISTS station_workload (
    police_station          VARCHAR(60) PRIMARY KEY,
    center_code             INTEGER,
    lat_center              DOUBLE PRECISION,
    lon_center              DOUBLE PRECISION,
    total_violations        INTEGER DEFAULT 0,
    unique_vehicles         INTEGER DEFAULT 0,
    hotspot_count           INTEGER DEFAULT 0,
    weekend_violations      INTEGER DEFAULT 0,
    approved_count          INTEGER DEFAULT 0,
    rejected_count          INTEGER DEFAULT 0,
    approval_rate           DOUBLE PRECISION,
    top_violation           VARCHAR(100),
    top_vehicle             VARCHAR(30),
    workload_score          DOUBLE PRECISION,
    workload_rank           INTEGER,
    last_updated            TIMESTAMPTZ DEFAULT NOW()
);

-- ── Temporal heatmap aggregate ───────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS temporal_heatmap (
    id              SERIAL PRIMARY KEY,
    day_of_week     SMALLINT NOT NULL,
    hour            SMALLINT NOT NULL,
    violation_count INTEGER DEFAULT 0,
    period_label    VARCHAR(30),
    computed_date   DATE DEFAULT CURRENT_DATE,
    UNIQUE (day_of_week, hour, computed_date)
);

-- ── Forecasting results ──────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS violation_forecasts (
    id                  SERIAL PRIMARY KEY,
    forecast_date       DATE NOT NULL,
    day_of_week         SMALLINT NOT NULL,
    hour                SMALLINT NOT NULL,
    month               SMALLINT,
    is_weekend          BOOLEAN,
    predicted_count     DOUBLE PRECISION NOT NULL,
    model_version       VARCHAR(30) DEFAULT 'gbm_v2',
    generated_at        TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (forecast_date, hour)
);

-- ── Patrol plans ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patrol_plans (
    plan_id             SERIAL PRIMARY KEY,
    cluster_id          INTEGER REFERENCES hotspot_clusters(cluster_id),
    station             VARCHAR(60),
    risk_level          VARCHAR(10),
    cri_score           DOUBLE PRECISION,
    patrol_priority     VARCHAR(20),
    est_officers        SMALLINT,
    suggested_shift     VARCHAR(50),
    plan_date           DATE DEFAULT CURRENT_DATE,
    created_by          VARCHAR(50) DEFAULT 'system',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ── Repeat offenders ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS repeat_offenders (
    vehicle_number      VARCHAR(20) PRIMARY KEY,
    vehicle_type        VARCHAR(30),
    offence_count       INTEGER NOT NULL,
    first_seen          TIMESTAMPTZ,
    last_seen           TIMESTAMPTZ,
    stations_list       TEXT,
    violations_list     TEXT,
    risk_flag           VARCHAR(10) DEFAULT 'MEDIUM',
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ro_count ON repeat_offenders (offence_count DESC);

-- ── Audit log ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
    log_id      BIGSERIAL PRIMARY KEY,
    event_type  VARCHAR(50),
    details     JSONB,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ── Views ─────────────────────────────────────────────────────────────────────

CREATE OR REPLACE VIEW v_critical_hotspots AS
SELECT
    hc.cluster_id,
    hc.centroid_lat,
    hc.centroid_lon,
    hc.cri_score,
    hc.risk_level,
    hc.violation_count,
    hc.dominant_station,
    hc.top_violation,
    sw.total_violations AS station_total,
    sw.workload_rank    AS station_workload_rank
FROM hotspot_clusters hc
LEFT JOIN station_workload sw ON hc.dominant_station = sw.police_station
WHERE hc.risk_level IN ('CRITICAL', 'HIGH')
ORDER BY hc.cri_score DESC;

CREATE OR REPLACE VIEW v_hourly_summary AS
SELECT
    hour,
    day_of_week,
    SUM(violation_count) AS total_violations,
    AVG(violation_count) AS avg_violations
FROM temporal_heatmap
GROUP BY hour, day_of_week
ORDER BY day_of_week, hour;

-- v_station_dashboard: GROUP BY police_station only (natural PK, no station_id)
CREATE OR REPLACE VIEW v_station_dashboard AS
SELECT
    sw.*,
    COUNT(hc.cluster_id) AS active_critical_clusters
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
ORDER BY sw.workload_rank;