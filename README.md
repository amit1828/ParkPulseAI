# 🚦 ParkPulseAI
### Bengaluru Parking Enforcement Intelligence System
*Gridlock 2.0 · Flipkart × Bengaluru Traffic Police (ASTraM)*

---

## Overview

**ParkPulseAI** is an AI-driven enforcement intelligence system that detects illegal parking hotspots across Bengaluru, quantifies their congestion impact, forecasts enforcement demand, and generates actionable patrol recommendations for Bengaluru Traffic Police officers.

Built for **Gridlock 2.0** — solving the problem:

> *How can AI-driven parking intelligence detect illegal parking hotspots and quantify their impact on traffic flow to enable targeted enforcement?*

---

## Architecture

```
Historical Parking Violations (CSV / PostgreSQL)
                    │
                    ▼
       Data Processing Pipeline  (pipeline.py)
                    │
     ┌──────────────┼──────────────┐
     ▼              ▼              ▼
 Spatial         Temporal      Violation
 Features        Features      Features
     └──────────────┴──────────────┘
                    │
                    ▼
        Feature Engineering Layer
                    │
                    ▼
    Congestion Risk Intelligence Engine
                    │
       ┌────────────┼────────────┐
       ▼            ▼            ▼
  DBSCAN        GBM           CRI
  Hotspot      Forecaster    Scoring
  Detection    (24h ahead)   (0–100)
       └────────────┴────────────┘
                    │
         Enforcement Recommendation Engine
                    │
          Interactive Dashboard (Streamlit)
```

---

## ML Models

| Model | Purpose | Algorithm | Key Features |
|-------|---------|-----------|-------------|
| Hotspot Detector | Identify violation clusters | DBSCAN (300m radius, min_samples=5, haversine metric) | latitude, longitude |
| CRI Scorer | Congestion Risk Index (0–100) | Weighted multi-factor formula | density, diversity, junction proximity, multi-violation rate |
| Demand Forecaster | Predict violations per hour | Gradient Boosting Regressor (150 estimators) | hour, day_of_week, month, is_weekend |

---

## Dataset

Sourced from **Bengaluru Traffic Police – ASTraM Unit**.

| Field | Description |
|-------|-------------|
| `id` | Unique violation record ID |
| `latitude / longitude` | GPS coordinates of violation |
| `violation_type` | Array of violation labels (e.g. `["WRONG PARKING","NO PARKING"]`) |
| `vehicle_type` | Type of vehicle (CAR, SCOOTER, LGV, etc.) |
| `police_station` | Responsible police station |
| `junction_name` | Nearest BTP junction (if applicable) |
| `created_datetime` | Timestamp of violation capture |
| `validation_status` | approved / rejected / duplicate / processing |

---

### Important Note(just to launch the dashboard)

To see just dashbord run command
```bash
streamlit run dashboard/app.py
```

## Quick Start(if want to create database and check for backend logs and different Ml Algorithms results)

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

Make sure these Python packages are installed:
```bash
pip install psycopg2-binary sqlalchemy python-dotenv cohere
```

## 2. Create the Database

```bash
# Switch to the postgres superuser
sudo -u postgres psql

# Inside psql:
CREATE USER parkpulse_user WITH PASSWORD 'your_strong_password';
CREATE DATABASE parkpulse OWNER parkpulse_user;
GRANT ALL PRIVILEGES ON DATABASE parkpulse TO parkpulse_user;
\q
```
## 3. Bootstrap the Schema

Creates all 7 tables, indexes, and 3 views:

```bash
python db_sync.py --schema-only
```

Or directly with psql:
```bash
psql -U parkpulse_user -d parkpulse -f reports/schema.sql
```


### 4. Run the pipeline
```bash
cd ParkPulseAI
python pipeline.py; python db_sync.py 
```

### 5. Launch the dashboard
```bash
streamlit run dashboard/app.py
```

---

## Dashboard Pages

| Page | Description |
|------|-------------|
| 🏙️ City Overview | KPI summary, violation distributions, station heatmap |
| 🗺️ Hotspot Map | Interactive geo map with DBSCAN cluster visualization |
| ⚠️ Risk Intelligence | CRI gauge, radar chart, repeat offender analysis, congestion impact |
| 📈 Forecasting | Hour×Day heatmap, 24h demand forecast, peak/off-peak analysis |
| 🚔 Resource Planner | Patrol plan generator, shift allocation optimizer, intervention matrix |
| 🤖 AI Copilot | Claude-powered natural language Q&A over live dataset context |

---

## Project Structure

```
ParkPulseAI/
├── pipeline.py                  # End-to-end pipeline runner
├── requirements.txt
│
├── data/
│   ├── raw/parking_violations.csv
│   └── processed/               # Parquet + JSON artifacts
│
├── src/
│   ├── ingestion/               # loader.py, validator.py
│   ├── preprocessing/           # clean.py, timestamp_parser.py
│   ├── features/                # spatial, temporal, violation features
│   ├── hotspot_detection/       # DBSCAN detector, ranker
│   ├── risk_engine/             # CRI calculator, zone priority
│   ├── forecasting/             # GBM forecaster, train/inference
│   ├── recommendations/         # patrol_planner, officer_allocator
│   ├── analytics/               # trend_analysis, repeat_offenders
│   └── utils/                   # logger, helpers, db_connector
│
├── dashboard/
│   ├── app.py                   # Streamlit entrypoint
│   └── pages/
│       ├── City_Overview.py
│       ├── Hotspot_Map.py
│       ├── Risk_Intelligence.py
│       ├── Forecasting.py
│       ├── Resource_Planner.py
│       └── AI_Copilot.py
│
├── models/
│   └── gbm_forecaster.pkl
│
└── reports/
    └── schema.sql               # PostgreSQL DDL
```

---

## CRI Score Interpretation

| Score | Risk Level | Action |
|-------|-----------|--------|
| 0–25 | 🟢 LOW | Routine monitoring |
| 26–50 | 🟡 MEDIUM | Scheduled patrol |
| 51–75 | 🟠 HIGH | Priority deployment |
| 76–100 | 🔴 CRITICAL | Immediate enforcement |

---

## Partners

- **Bengaluru Traffic Police – ASTraM** · Real-world violation dataset
- **MapmyIndia** · Mapping technology & localized traffic intelligence
- **Flipkart** · Hackathon host & infrastructure support

---

## Team

Built for **Gridlock 2.0** · Flipkart HQ, Bengaluru
