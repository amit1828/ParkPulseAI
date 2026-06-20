"""Forecasting – Temporal patterns and violation prediction."""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import pickle, os

_HERE  = os.path.dirname(os.path.abspath(__file__))
_ROOT  = os.path.normpath(os.path.join(_HERE, "..", ".."))
BASE   = os.path.join(_ROOT, "data", "processed")
MODELS = os.path.join(_ROOT, "models")

DAYS = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']

@st.cache_data
def load_data():
    df    = pd.read_parquet(os.path.join(BASE, "cleaned.parquet"))
    hd    = pd.read_parquet(os.path.join(BASE, "hour_day_heatmap.parquet"))
    fcast = pd.read_parquet(os.path.join(BASE, "forecast_features.parquet"))
    return df, hd, fcast

@st.cache_resource
def load_model():
    """Load model + metadata. Returns (model, feature_list, n_features) or (None,None,None)."""
    path = os.path.join(MODELS, "gbm_forecaster.pkl")
    try:
        with open(path, "rb") as f:
            saved = pickle.load(f)
        if isinstance(saved, dict):
            return saved.get("model"), saved.get("features", []), saved.get("n_stations", 54)
        # Legacy format — model object directly (4-feature schema)
        return saved, None, None
    except Exception:
        return None, None, None


def _make_features(h: int, d: int, month: int, n_stations: int,
                   n_features: int = 14, median_lag: float = 8.0) -> np.ndarray:
    """
    Build feature matrix matching pipeline.py FEATURES list exactly.
    Supports both 11-feature (old) and 14-feature (new, with lags) schemas.
    """
    is_we    = 1 if d >= 5 else 0
    hour_sin = np.sin(2 * np.pi * h / 24)
    hour_cos = np.cos(2 * np.pi * h / 24)
    dow_sin  = np.sin(2 * np.pi * d / 7)
    dow_cos  = np.cos(2 * np.pi * d / 7)
    base = [hour_sin, hour_cos, dow_sin, dow_cos, 1.2, 0.4]  # 6 common features
    lag  = [median_lag, median_lag, median_lag]                # 3 lag features
    rows = []
    for sc in range(n_stations):
        row = [sc, h, d, month, is_we] + base
        if n_features == 14:
            row += lag
        rows.append(row)
    return np.array(rows)


def render():
    df, hd, fcast = load_data()
    model, features, n_stations = load_model()
    n_stations = n_stations or 54

    st.markdown("## 📈 Violation Forecasting & Temporal Intelligence")
    st.markdown("Predict enforcement demand using **Gradient Boosting** on historical temporal patterns.")

    # ── Model health banner ───────────────────────────────────────────────────
    if model is None:
        st.error("⚠️ No trained model found. Run `python pipeline.py` first.", icon="🔴")
    elif features is None:
        st.warning(
            "⚠️ **Stale model detected** — trained with old 4-feature schema. "
            "Run `python pipeline.py` to retrain with the 14-feature schema. "
            "Showing historical data instead of predictions.", icon="🟡"
        )
        model = None   # force fallback to heatmap data
    else:
        st.success(f"✅ Model loaded · **{len(features)} features** · station-level forecasting", icon="🤖")

    st.divider()

    # ── Hour × Day Heatmap ────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>Hour × Day-of-Week Violation Heatmap</div>",
                unsafe_allow_html=True)

    pivot = hd.pivot(index='day_of_week', columns='hour', values='count').fillna(0)
    pivot.index = [DAYS[i] for i in pivot.index if i < len(DAYS)]

    fig_heat = go.Figure(go.Heatmap(
        z=pivot.values,
        x=[f"{h:02d}:00" for h in pivot.columns],
        y=pivot.index.tolist(),
        colorscale=[[0.0,'#0a0e1a'],[0.2,'#0d2040'],[0.5,'#1a4a7f'],[0.7,'#ff6d00'],[1.0,'#ff1744']],
        hoverongaps=False,
        colorbar=dict(title=dict(text='Violations', font=dict(color='#cfd8dc')),
                      tickfont=dict(color='#cfd8dc')),
    ))
    fig_heat.update_layout(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#cfd8dc', size=11),
        margin=dict(l=10,r=10,t=10,b=10),
        xaxis=dict(title='Hour of Day', color='#cfd8dc'),
        yaxis=dict(color='#cfd8dc'),
        height=310,
    )
    st.plotly_chart(fig_heat, use_container_width=True)
    st.info("🔍 **Peak windows:** 04:00–06:00 and 20:00–23:00 · "
            "**Busiest day:** Friday · High night-time activity reflects ANPR camera coverage.")

    # ── 24-Hour Forecast ──────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>24-Hour Demand Forecast</div>",
                unsafe_allow_html=True)

    col1, col2 = st.columns([1, 3])
    with col1:
        day_sel   = st.selectbox("Day of Week", DAYS, index=0)
        month_sel = st.selectbox("Month", list(range(1,13)),
                                 format_func=lambda m: pd.Timestamp(2024,m,1).strftime('%B'),
                                 index=0)
        dow_int = DAYS.index(day_sel)

    with col2:
        if model is not None:
            # ── Auto-detect feature count from loaded model metadata ──────────
            n_feat     = len(features) if features else 14
            median_lag = 8.0  # city-wide median violations per station-hour-day
            rows_list  = []
            for h in range(24):
                X_batch    = _make_features(h, dow_int, month_sel, n_stations,
                                            n_features=n_feat, median_lag=median_lag)
                city_total = float(np.maximum(0, model.predict(X_batch)).sum())
                rows_list.append({'hour': h, 'predicted': city_total})
            pred_df = pd.DataFrame(rows_list)
        else:
            # Fallback: use pre-computed forecast_features parquet
            day_fcast = fcast[fcast['day_of_week'] == dow_int].copy()
            if day_fcast.empty:
                pred_df = pd.DataFrame({'hour': range(24), 'predicted': [0]*24})
            else:
                pred_df = day_fcast[['hour','predicted_violations']].rename(
                    columns={'predicted_violations':'predicted'}
                ).sort_values('hour').reset_index(drop=True)

        peak_h = int(pred_df.loc[pred_df['predicted'].idxmax(), 'hour'])

        fig_fc = go.Figure()
        fig_fc.add_trace(go.Bar(
            x=pred_df['hour'], y=pred_df['predicted'],
            marker=dict(color=pred_df['predicted'],
                        colorscale=[[0,'#1a4a7f'],[0.5,'#ff6d00'],[1,'#ff1744']]),
            name='Predicted Violations',
        ))
        fig_fc.add_vline(x=peak_h, line_width=2, line_dash='dash', line_color='#ffffff',
                         annotation_text=f'Peak: {peak_h:02d}:00',
                         annotation_font=dict(color='#ffffff', size=11))
        fig_fc.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=11),
            margin=dict(l=10,r=10,t=20,b=10),
            xaxis=dict(title='Hour of Day', tickvals=list(range(0,24,2)),
                       ticktext=[f"{h:02d}:00" for h in range(0,24,2)],
                       gridcolor='#1e3a5f', color='#cfd8dc'),
            yaxis=dict(title='Predicted City-Wide Violations',
                       gridcolor='#1e3a5f', color='#cfd8dc'),
            height=270,
        )
        st.plotly_chart(fig_fc, use_container_width=True)

    # ── Monthly Trend ─────────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>Monthly Violation Trend</div>",
                unsafe_allow_html=True)

    monthly = df.groupby('month_name').size().reset_index(name='count')
    month_order = ['November','December','January','February','March','April']
    monthly['month_num'] = monthly['month_name'].apply(
        lambda m: month_order.index(m) if m in month_order else 99)
    monthly = monthly.sort_values('month_num')

    fig_month = go.Figure()
    fig_month.add_trace(go.Scatter(
        x=monthly['month_name'], y=monthly['count'],
        mode='lines+markers+text',
        line=dict(color='#4fc3f7', width=2.5),
        marker=dict(color='#ff6d00', size=10),
        text=monthly['count'].apply(lambda x: f"{x:,}"),
        textposition='top center',
        textfont=dict(color='#cfd8dc', size=10),
        fill='tozeroy', fillcolor='rgba(79,195,247,0.07)',
    ))
    fig_month.update_layout(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#cfd8dc', size=11),
        margin=dict(l=10,r=10,t=10,b=10),
        xaxis=dict(color='#cfd8dc', gridcolor='#1e3a5f'),
        yaxis=dict(title='Violations', gridcolor='#1e3a5f', color='#cfd8dc'),
        height=240,
    )
    st.plotly_chart(fig_month, use_container_width=True)

    # ── Peak vs Off-Peak ──────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>Peak vs Off-Peak Enforcement Windows</div>",
                unsafe_allow_html=True)

    peak_hours = [4,5,6,20,21,22,23,0,1,2]
    df['is_peak'] = df['hour'].isin(peak_hours)
    peak_viol = df[df['is_peak']]['primary_violation'].value_counts().head(5)
    off_viol  = df[~df['is_peak']]['primary_violation'].value_counts().head(5)

    p1, p2 = st.columns(2)
    for col, viol, title, color in [
        (p1, peak_viol, '🌙 Peak Hours (20:00–06:00)', '#ff1744'),
        (p2, off_viol,  '☀️ Off-Peak Hours (06:00–20:00)', '#4fc3f7'),
    ]:
        fig = go.Figure(go.Bar(
            x=viol.index.tolist(), y=viol.values.tolist(),
            marker_color=color,
            text=viol.values.tolist(), textposition='outside',
        ))
        fig.update_layout(
            title=dict(text=title, font=dict(color='#cfd8dc', size=12)),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=9),
            margin=dict(l=5,r=5,t=35,b=60),
            xaxis=dict(tickangle=-30, color='#cfd8dc'),
            yaxis=dict(gridcolor='#1e3a5f', color='#cfd8dc'),
            height=250,
        )
        col.plotly_chart(fig, use_container_width=True)

    st.caption("Deployment insight: high peak-hour activity (midnight–dawn) reflects ANPR/automated "
               "camera coverage. Daytime requires more human patrol enforcement.")