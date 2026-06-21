"""Resource Planner – Patrol scheduling, officer allocation, station optimizer."""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import os

try:
    import pydeck as pdk
    _PYDECK_OK = True
except ImportError:
    _PYDECK_OK = False

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE  = os.path.normpath(os.path.join(_HERE, "..", "..", "data", "processed"))

@st.cache_data
def load_data():
    df       = pd.read_parquet(os.path.join(BASE, "cleaned.parquet"))
    clusters = pd.read_parquet(os.path.join(BASE, "hotspot_features.parquet"))
    stations = pd.read_parquet(os.path.join(BASE, "station_features.parquet"))
    patrol   = pd.read_parquet(f"{BASE}/patrol_recommendations.parquet")
    return df, clusters, stations, patrol

RISK_COLORS = {'CRITICAL':'#ff1744','HIGH':'#ff6d00','MEDIUM':'#ffea00','LOW':'#69f0ae'}
SHIFT_LABELS = {
    'S1': '00:00–06:00 (Night)',
    'S2': '06:00–12:00 (Morning)',
    'S3': '12:00–18:00 (Afternoon)',
    'S4': '18:00–24:00 (Evening)',
}

def render():
    df, clusters, stations, patrol = load_data()

    st.markdown("## 🚔 Enforcement Resource Planner")
    st.markdown("AI-driven patrol scheduling, officer allocation, and station workload optimization "
                "based on real-time CRI scores and temporal forecasts.")
    st.divider()

    # ── Summary KPIs ──────────────────────────────────────────────────────────
    total_critical = int((clusters['risk_level'] == 'CRITICAL').sum())
    total_high     = int((clusters['risk_level'] == 'HIGH').sum())
    est_officers   = int(patrol['est_officers'].sum()) if not patrol.empty else 0
    coverage_pct   = round(len(patrol) / max(len(clusters),1) * 100, 1)

    k1, k2, k3, k4 = st.columns(4)
    for col, val, label, color in [
        (k1, str(total_critical + total_high), "Zones Needing Patrol", "#ff6d00"),
        (k2, str(est_officers),                "Officers Recommended", "#4fc3f7"),
        (k3, f"{coverage_pct}%",               "Hotspot Coverage",     "#69f0ae"),
        (k4, str(len(stations)),               "Active Stations",      "#ce93d8"),
    ]:
        col.markdown(f"""
        <div class='metric-card'>
          <div class='value' style='color:{color}'>{val}</div>
          <div class='label'>{label}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("")

    # ── Patrol Plan Generator ─────────────────────────────────────────────────
    st.markdown("<div class='section-header'>🗓️ Intelligent Patrol Plan Generator</div>",
                unsafe_allow_html=True)

    col_cfg1, col_cfg2, col_cfg3 = st.columns(3)
    with col_cfg1:
        total_officers = st.slider("Total Officers Available", 10, 100, 30, step=5)
    with col_cfg2:
        shift_focus = st.selectbox("Primary Shift", list(SHIFT_LABELS.keys()),
                                    format_func=lambda k: SHIFT_LABELS[k])
    with col_cfg3:
        strategy = st.selectbox("Deployment Strategy",
                                 ["Risk-Weighted", "Equal Distribution", "Junction-Priority"])

    # Generate patrol assignments
    crit_high = clusters[clusters['risk_level'].isin(['CRITICAL','HIGH'])].copy()
    medium    = clusters[clusters['risk_level'] == 'MEDIUM'].copy()

    if strategy == "Risk-Weighted":
        crit_high['alloc_weight'] = crit_high['cri_score'] / crit_high['cri_score'].sum()
        crit_high['officers_assigned'] = (crit_high['alloc_weight'] * total_officers * 0.7).clip(lower=1).round().astype(int)
        medium['officers_assigned'] = 1
    elif strategy == "Junction-Priority":
        junc_first = clusters[clusters['junction'] > 0.5].sort_values('cri_score', ascending=False)
        junc_first['officers_assigned'] = 2
        crit_high = junc_first.head(20).copy()
        medium = pd.DataFrame()
    else:
        if len(crit_high) > 0:
            crit_high['officers_assigned'] = max(1, total_officers // len(crit_high))
        medium['officers_assigned'] = 1

    plan_df = pd.concat([crit_high, medium], ignore_index=True).head(25)

    if not plan_df.empty:
        plan_df['risk_str'] = plan_df['risk_level'].astype(str)
        plan_display = plan_df[[
            'rank','cri_score','risk_str','count','station',
            'top_violation','officers_assigned','junction'
        ]].copy()
        plan_display.columns = [
            'Cluster#','CRI','Risk','Violations','Station',
            'Top Violation','Officers','Near Junction'
        ]
        plan_display['CRI'] = plan_display['CRI'].apply(lambda x: f"{x:.1f}")
        plan_display['Near Junction'] = plan_display['Near Junction'].apply(
            lambda x: '✅' if x > 0.5 else '—'
        )

        def highlight_risk(row):
            c = {
                'CRITICAL': 'background-color: rgba(255,23,68,0.18);',
                'HIGH':     'background-color: rgba(255,109,0,0.15);',
                'MEDIUM':   'background-color: rgba(255,234,0,0.08);',
                'LOW':      'background-color: rgba(105,240,174,0.06);',
            }
            return [c.get(row['Risk'], '')] * len(row)

        st.dataframe(
            plan_display.style.apply(highlight_risk, axis=1),
            use_container_width=True, height=340,
        )

        # Download patrol plan
        csv_bytes = plan_display.to_csv(index=False).encode()
        st.download_button(
            "⬇️ Download Patrol Plan CSV",
            data=csv_bytes,
            file_name="parkpulse_patrol_plan.csv",
            mime="text/csv",
        )

    st.divider()

    # ── Shift Allocation Optimizer ─────────────────────────────────────────────
    st.markdown("<div class='section-header'>⏰ Shift-Based Officer Allocation</div>",
                unsafe_allow_html=True)

    hourly_violations = df.groupby('hour').size().reset_index(name='count')
    shift_bins   = [0, 6, 12, 18, 24]
    shift_labels = ['S1: 00–06 (Night)', 'S2: 06–12 (Morning)',
                    'S3: 12–18 (Afternoon)', 'S4: 18–24 (Evening)']
    hourly_violations['shift'] = pd.cut(hourly_violations['hour'],
                                         bins=shift_bins, labels=shift_labels, right=False)
    shift_totals = hourly_violations.groupby('shift', observed=True)['count'].sum()
    shift_alloc  = (shift_totals / shift_totals.sum() * total_officers).round().astype(int)

    col_s1, col_s2 = st.columns([2, 3])
    with col_s1:
        st.markdown("**Recommended Shift Allocation**")
        for shift, officers in shift_alloc.items():
            bar_pct = int(officers / total_officers * 100)
            color = '#ff1744' if 'Night' in str(shift) else \
                    '#ff6d00' if 'Morning' in str(shift) else \
                    '#4fc3f7' if 'Afternoon' in str(shift) else '#ce93d8'
            st.markdown(f"""
            <div style='margin:6px 0; background:#0f1f3d; border-radius:8px; padding:8px 12px;
                        border-left:3px solid {color}'>
              <div style='display:flex; justify-content:space-between; color:#cfd8dc; font-size:0.85rem'>
                <span>{shift}</span>
                <span style='color:{color}; font-weight:700'>{officers} officers</span>
              </div>
              <div style='background:#1e3a5f; border-radius:4px; height:6px; margin-top:5px'>
                <div style='background:{color}; width:{bar_pct}%; height:6px; border-radius:4px'></div>
              </div>
            </div>""", unsafe_allow_html=True)

    with col_s2:
        fig_shift = go.Figure(go.Bar(
            x=shift_totals.index.tolist(),
            y=shift_totals.values.tolist(),
            marker_color=['#ff1744','#ff6d00','#4fc3f7','#ce93d8'],
            text=[f"{v:,}" for v in shift_totals.values],
            textposition='outside',
            name='Historical Violations',
        ))
        fig_shift.add_trace(go.Scatter(
            x=shift_alloc.index.tolist(),
            y=shift_alloc.values.tolist(),
            mode='lines+markers+text',
            name='Recommended Officers',
            line=dict(color='#69f0ae', width=2),
            marker=dict(size=10, color='#69f0ae'),
            text=[f"{v}" for v in shift_alloc.values],
            textposition='top center',
            textfont=dict(color='#69f0ae', size=11),
            yaxis='y2',
        ))
        fig_shift.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=10),
            margin=dict(l=5,r=5,t=15,b=5),
            xaxis=dict(color='#cfd8dc', gridcolor='#1e3a5f'),
            yaxis=dict(title='Violations', color='#cfd8dc', gridcolor='#1e3a5f'),
            yaxis2=dict(title='Officers', overlaying='y', side='right',
                        color='#69f0ae'),
            legend=dict(bgcolor='rgba(10,14,26,0.7)', font=dict(color='#cfd8dc',size=10)),
            height=280,
        )
        st.plotly_chart(fig_shift, use_container_width=True)

    st.divider()

    # ── Station Coverage Map (pydeck) ─────────────────────────────────────────
    st.markdown("<div class='section-header'>📍 Station Coverage Map</div>",
                unsafe_allow_html=True)

    top_stations = stations.nlargest(20, 'total_violations').copy()

    # Resolve lat/lon column names
    lat_col = 'lat_center' if 'lat_center' in top_stations.columns else \
              ('latitude'  if 'latitude'  in top_stations.columns else None)
    lon_col = 'lon_center' if 'lon_center' in top_stations.columns else \
              ('longitude' if 'longitude' in top_stations.columns else None)

    if lat_col is None or lon_col is None:
        st.warning("Station coordinates not found in processed data — "
                   "re-run `python pipeline.py` to regenerate station_features.parquet.")
    elif not _PYDECK_OK:
        st.warning("pydeck is not installed. Run `pip install pydeck>=0.8.0` then restart the app.")
    else:
        map_data = top_stations.dropna(subset=[lat_col, lon_col]).copy()
        map_data = map_data.rename(columns={lat_col: 'latitude', lon_col: 'longitude'})

        # Normalise workload to radius (20 – 120 m)
        max_v = map_data['total_violations'].max()
        map_data['radius'] = (
            map_data['total_violations'] / max_v * 100 + 20
        ).round().astype(int)

        # Colour: cool → warm based on workload fraction
        def _workload_color(frac):
            r = int(26  + frac * (255 - 26))
            g = int(74  + frac * (23  - 74))
            b = int(127 + frac * (68  - 127))
            return [r, g, b, 210]

        fracs = (map_data['total_violations'] / max_v).values
        map_data['color'] = [_workload_color(f) for f in fracs]

        map_data['tooltip_text'] = map_data.apply(
            lambda r: (
                f"{r['police_station']} | "
                f"Violations: {r['total_violations']:,} | "
                f"Approval: {r.get('approval_rate', 'N/A')}% | "
                f"Top: {r.get('top_violation', 'N/A')} | "
                f"Vehicle: {r.get('top_vehicle', 'N/A')}"
            ), axis=1
        )

        station_layer = pdk.Layer(
            "ScatterplotLayer",
            data=map_data,
            get_position='[longitude, latitude]',
            get_color='color',
            get_radius='radius',
            radius_min_pixels=8,
            radius_max_pixels=35,
            pickable=True,
            auto_highlight=True,
        )

        text_layer = pdk.Layer(
            "TextLayer",
            data=map_data,
            get_position='[longitude, latitude]',
            get_text='police_station',
            get_size=12,
            get_color=[207, 216, 220, 220],
            get_anchor_x="'middle'",
            get_alignment_baseline="'bottom'",
            get_pixel_offset=[0, -10],
        )

        view_state = pdk.ViewState(
            latitude=12.97,
            longitude=77.57,
            zoom=11,
            pitch=0,
        )

        deck = pdk.Deck(
            layers=[station_layer, text_layer],
            initial_view_state=view_state,
            map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
            tooltip={"text": "{tooltip_text}"},
        )
        st.pydeck_chart(deck, use_container_width=True)

    st.divider()

    # ── Intervention Priority Matrix ──────────────────────────────────────────
    st.markdown("<div class='section-header'>🎯 Enforcement Intervention Priority Matrix</div>",
                unsafe_allow_html=True)
    st.caption("Bubble size = violation count · X-axis = CRI Score · Y-axis = Violation Diversity")

    plot_clusters = clusters.head(40).copy()
    plot_clusters['risk_str'] = plot_clusters['risk_level'].astype(str)
    plot_clusters['color']    = plot_clusters['risk_str'].map(RISK_COLORS)

    fig_matrix = go.Figure()
    for risk in ['LOW','MEDIUM','HIGH','CRITICAL']:
        sub = plot_clusters[plot_clusters['risk_str'] == risk]
        if sub.empty:
            continue
        fig_matrix.add_trace(go.Scatter(
            x=sub['cri_score'],
            y=sub['violation_diversity'],
            mode='markers',
            name=risk,
            marker=dict(
                size=(sub['count'] / sub['count'].max() * 40 + 8).tolist(),
                color=RISK_COLORS[risk],
                opacity=0.8,
                line=dict(width=1, color='rgba(255,255,255,0.2)'),
            ),
            text=sub.apply(
                lambda r: f"Cluster #{r['rank']}<br>{r['station']}<br>CRI: {r['cri_score']:.1f}", axis=1
            ),
            hovertemplate='%{text}<extra></extra>',
        ))

    fig_matrix.add_vline(x=50, line_dash='dash', line_color='#546e7a', opacity=0.5)
    fig_matrix.add_hline(y=3,  line_dash='dash', line_color='#546e7a', opacity=0.5)
    fig_matrix.add_annotation(x=87, y=7.5, text="⚠️ HIGH PRIORITY<br>Deploy Immediately",
                               font=dict(color='#ff1744', size=10),
                               showarrow=False, bgcolor='rgba(255,23,68,0.1)')
    fig_matrix.add_annotation(x=10, y=1, text="✅ LOW PRIORITY",
                               font=dict(color='#69f0ae', size=10),
                               showarrow=False, bgcolor='rgba(105,240,174,0.1)')

    fig_matrix.update_layout(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#cfd8dc', size=11),
        margin=dict(l=10,r=10,t=10,b=10),
        xaxis=dict(title='CRI Score →', gridcolor='#1e3a5f', color='#cfd8dc', range=[0,105]),
        yaxis=dict(title='Violation Type Diversity →', gridcolor='#1e3a5f', color='#cfd8dc'),
        legend=dict(bgcolor='rgba(10,14,26,0.7)', font=dict(color='#cfd8dc',size=11)),
        height=350,
    )
    st.plotly_chart(fig_matrix, use_container_width=True)