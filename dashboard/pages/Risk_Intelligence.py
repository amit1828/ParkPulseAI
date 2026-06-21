"""Risk Intelligence – CRI deep-dive, station workload, repeat patterns."""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import ast
import numpy as np
import os
from collections import Counter

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE  = os.path.normpath(os.path.join(_HERE, "..", "..", "data", "processed"))

@st.cache_data
def load_data():
    df       = pd.read_parquet(f"{BASE}/cleaned.parquet")
    clusters = pd.read_parquet(f"{BASE}/hotspot_features.parquet")
    stations = pd.read_parquet(f"{BASE}/station_features.parquet")
    return df, clusters, stations

RISK_COLORS = {'CRITICAL':'#ff1744','HIGH':'#ff6d00','MEDIUM':'#ffea00','LOW':'#69f0ae'}


def _parse_violation_list(val):
    """Safely coerce a cell to a list regardless of stored type.
    Handles: numpy ndarray, Python list, stringified JSON list, CSV string.
    """
    if isinstance(val, (list, np.ndarray)):
        return list(val)
    if isinstance(val, str):
        val = val.strip()
        if val.startswith('['):
            try:
                parsed = ast.literal_eval(val)
                if isinstance(parsed, list):
                    return parsed
            except (ValueError, SyntaxError):
                pass
        return [v.strip() for v in val.split(',') if v.strip()]
    return []


def render():
    df, clusters, stations = load_data()

    st.markdown("## ⚠️ Congestion Risk Intelligence")
    st.markdown("Deep-dive into the **Congestion Risk Index (CRI)**, station workload distribution, "
                "and repeat-offender intelligence.")
    st.divider()

    # ── CRI Gauge for selected cluster ───────────────────────────────────────
    st.markdown("<div class='section-header'>CRI Drill-Down – Select Hotspot</div>",
                unsafe_allow_html=True)

    cluster_opts = clusters.head(30).apply(
        lambda r: f"#{r['rank']} – {r['station']} ({r['risk_level']}, CRI {r['cri_score']})", axis=1
    ).tolist()
    selected_idx = st.selectbox("Choose cluster", range(len(cluster_opts)),
                                 format_func=lambda i: cluster_opts[i])
    sel = clusters.iloc[selected_idx]

    g1, g2, g3, g4 = st.columns(4)
    for col, val, label, color in [
        (g1, f"{sel['cri_score']:.1f}",      "CRI Score",         RISK_COLORS.get(str(sel['risk_level']),'#78909c')),
        (g2, f"{int(sel['count']):,}",        "Violations",        "#4fc3f7"),
        (g3, f"{int(sel['violation_diversity'])}", "Violation Types", "#ce93d8"),
        (g4, f"{sel['weekend_ratio']*100:.0f}%", "Weekend %",      "#ffea00"),
    ]:
        col.markdown(f"""
        <div class='metric-card'>
          <div class='value' style='color:{color}'>{val}</div>
          <div class='label'>{label}</div>
        </div>""", unsafe_allow_html=True)

    col_a, col_b = st.columns([1, 2])
    with col_a:
        # Gauge chart for CRI
        fig_gauge = go.Figure(go.Indicator(
            mode='gauge+number',
            value=float(sel['cri_score']),
            domain={'x':[0,1],'y':[0,1]},
            title={'text': 'Congestion Risk Index', 'font':{'color':'#cfd8dc','size':13}},
            gauge={
                'axis': {'range':[0,100], 'tickcolor':'#cfd8dc', 'tickfont':{'color':'#cfd8dc'}},
                'bar':  {'color': RISK_COLORS.get(str(sel['risk_level']),'#78909c'), 'thickness':0.25},
                'steps': [
                    {'range':[0,25],  'color':'rgba(105,240,174,0.15)'},
                    {'range':[25,50], 'color':'rgba(255,234,0,0.15)'},
                    {'range':[50,75], 'color':'rgba(255,109,0,0.15)'},
                    {'range':[75,100],'color':'rgba(255,23,68,0.15)'},
                ],
                'threshold': {'line':{'color':'white','width':2},'thickness':0.75,'value':float(sel['cri_score'])},
            },
            number={'font':{'color': RISK_COLORS.get(str(sel['risk_level']),'#78909c'),'size':28}},
        ))
        fig_gauge.update_layout(
            paper_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc'),
            margin=dict(l=20,r=20,t=30,b=10),
            height=230,
        )
        st.plotly_chart(fig_gauge, use_container_width=True)
        st.info(f"📍 **{sel['station']}**\n\n"
                f"Top Violation: `{sel['top_violation']}`\n\n"
                f"Junction Nearby: {'✅ Yes' if sel['junction'] > 0.5 else '❌ No'}")

    with col_b:
        # Risk factor breakdown radar
        categories = ['Violation Density','Type Diversity','Junction Proximity',
                      'Multi-Violation Rate','Weekend Activity']
        vals = [
            min(100, sel['count'] / clusters['count'].max() * 100),
            min(100, sel['violation_diversity'] / clusters['violation_diversity'].max() * 100),
            sel['junction'] * 100,
            min(100, sel['num_violations_avg'] / clusters['num_violations_avg'].max() * 100),
            sel['weekend_ratio'] * 100,
        ]
        fig_radar = go.Figure(go.Scatterpolar(
            r=vals + [vals[0]],
            theta=categories + [categories[0]],
            fill='toself',
            fillcolor=f"rgba({','.join(str(int(c,16)) for c in [RISK_COLORS.get(str(sel['risk_level']),'#78909c')[i:i+2] for i in [1,3,5]])},0.15)",
            line=dict(color=RISK_COLORS.get(str(sel['risk_level']),'#78909c'), width=2),
            marker=dict(size=6),
        ))
        fig_radar.update_layout(
            polar=dict(
                bgcolor='rgba(0,0,0,0)',
                radialaxis=dict(visible=True, range=[0,100], color='#546e7a',
                                gridcolor='#1e3a5f', tickfont=dict(size=9)),
                angularaxis=dict(color='#cfd8dc', gridcolor='#1e3a5f'),
            ),
            paper_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=11),
            margin=dict(l=30,r=30,t=20,b=20),
            height=250,
            showlegend=False,
        )
        st.plotly_chart(fig_radar, use_container_width=True)

    st.divider()

    # ── Station Workload ──────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>Police Station Workload Matrix</div>",
                unsafe_allow_html=True)

    top_n = st.slider("Show top N stations", 5, 25, 15)
    top_stations = stations.head(top_n)

    fig_stations = go.Figure()
    fig_stations.add_trace(go.Bar(
        name='Total Violations',
        x=top_stations['police_station'],
        y=top_stations['total_violations'],
        marker_color='#4fc3f7',
        opacity=0.85,
    ))
    fig_stations.add_trace(go.Bar(
        name='Hotspot Events',
        x=top_stations['police_station'],
        y=top_stations['hotspot_count'],
        marker_color='#ff6d00',
        opacity=0.85,
    ))
    fig_stations.add_trace(go.Scatter(
        name='Approval Rate %',
        x=top_stations['police_station'],
        y=top_stations['approval_rate'],
        mode='lines+markers',
        marker=dict(color='#69f0ae', size=8),
        line=dict(color='#69f0ae', width=2),
        yaxis='y2',
    ))
    fig_stations.update_layout(
        barmode='group',
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#cfd8dc', size=10),
        margin=dict(l=10,r=10,t=10,b=80),
        xaxis=dict(tickangle=-35, color='#cfd8dc', gridcolor='#1e3a5f'),
        yaxis=dict(title='Count', color='#cfd8dc', gridcolor='#1e3a5f'),
        yaxis2=dict(title='Approval %', overlaying='y', side='right',
                    range=[0,110], color='#69f0ae'),
        legend=dict(bgcolor='rgba(10,14,26,0.7)', font=dict(color='#cfd8dc', size=10)),
        height=340,
    )
    st.plotly_chart(fig_stations, use_container_width=True)

    # ── Repeat Offender Analysis ──────────────────────────────────────────────
    st.markdown("<div class='section-header'>Repeat Offender Intelligence</div>",
                unsafe_allow_html=True)

    vehicle_freq = df.groupby('vehicle_number').agg(
        offences=('id','count'),
        violation_types=('primary_violation', lambda x: ', '.join(x.unique()[:3])),
        stations=('police_station', lambda x: ', '.join(x.unique()[:2])),
        vehicle_type=('vehicle_type', lambda x: x.mode()[0]),
    ).reset_index().sort_values('offences', ascending=False)

    repeat_offenders = vehicle_freq[vehicle_freq['offences'] >= 3].head(20)

    col_ro1, col_ro2 = st.columns([2, 3])
    with col_ro1:
        bins = [0,1,2,3,5,999]
        labels = ['1','2','3','4-5','6+']
        vehicle_freq['freq_band'] = pd.cut(vehicle_freq['offences'], bins=bins, labels=labels)
        freq_dist = vehicle_freq['freq_band'].value_counts().reindex(labels)
        fig_freq = go.Figure(go.Bar(
            x=freq_dist.index.tolist(),
            y=freq_dist.values.tolist(),
            marker_color=['#69f0ae','#ffea00','#ff6d00','#ff1744','#9c27b0'],
            text=freq_dist.values.tolist(),
            textposition='outside',
        ))
        fig_freq.update_layout(
            title=dict(text='Offences per Vehicle', font=dict(color='#cfd8dc', size=12)),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=11),
            margin=dict(l=5,r=5,t=35,b=5),
            xaxis=dict(title='# Offences', color='#cfd8dc'),
            yaxis=dict(title='# Vehicles', gridcolor='#1e3a5f', color='#cfd8dc'),
            height=260,
        )
        st.plotly_chart(fig_freq, use_container_width=True)

    with col_ro2:
        st.markdown("**Top Repeat Offenders (≥3 violations)**")
        if not repeat_offenders.empty:
            display = repeat_offenders[['vehicle_number','vehicle_type','offences',
                                        'violation_types','stations']].copy()
            display.columns = ['Vehicle No.','Type','Offences','Violations','Stations']
            st.dataframe(display, use_container_width=True, height=250)
        else:
            st.info("No repeat offenders found in this dataset subset.")

    # ── Congestion Impact Score ───────────────────────────────────────────────
    st.divider()
    st.markdown("<div class='section-header'>Congestion Impact by Violation Type</div>",
                unsafe_allow_html=True)

    IMPACT_WEIGHTS = {
        'WRONG PARKING': 80, 'NO PARKING': 75,
        'PARKING IN A MAIN ROAD': 90, 'DOUBLE PARKING': 95,
        'PARKING NEAR BUSTOP/SCHOOL/HOSPITAL ETC': 85,
        'PARKING ON FOOTPATH': 70, 'PARKING NEAR ROAD CROSSING': 88,
        'PARKING NEAR TRAFFIC LIGHT OR ZEBRA CROSS': 92,
        'PARKING OPPOSITE TO ANOTHER PARKED VEHICLE': 85,
        'DEFECTIVE NUMBER PLATE': 30, 'REFUSING TO GO FOR HIRE': 20,
    }

    # ── Safe violation_list extraction (handles list OR stringified list) ─────
    all_v = []
    if 'violation_list' in df.columns:
        for vlist in df['violation_list']:
            all_v.extend(_parse_violation_list(vlist))
    elif 'primary_violation' in df.columns:
        all_v = df['primary_violation'].dropna().tolist()

    vc = Counter(all_v)

    impact_rows = []
    for v, cnt in vc.most_common(12):
        w = IMPACT_WEIGHTS.get(v, 50)
        impact_rows.append({
            'Violation':     v,
            'Count':         cnt,
            'Impact Weight': w,
            'Impact Score':  round(cnt * w / 1000, 2),
        })

    if not impact_rows:
        st.info("No violation type data available to compute impact scores.")
        return

    idf = pd.DataFrame(impact_rows).sort_values('Impact Score', ascending=False)
    fig_impact = go.Figure(go.Bar(
        x=idf['Impact Score'],
        y=idf['Violation'],
        orientation='h',
        marker=dict(
            color=idf['Impact Score'],
            colorscale=[[0,'#69f0ae'],[0.5,'#ffea00'],[1,'#ff1744']],
        ),
        text=idf['Impact Score'].round(1),
        textposition='outside',
    ))
    fig_impact.update_layout(
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(color='#cfd8dc', size=11),
        margin=dict(l=10,r=60,t=10,b=10),
        xaxis=dict(title='Congestion Impact Score', gridcolor='#1e3a5f', color='#cfd8dc'),
        yaxis=dict(color='#cfd8dc', autorange='reversed'),
        height=340,
    )
    st.plotly_chart(fig_impact, use_container_width=True)
    st.caption("Impact Score = Violation Count × Congestion Weight / 1000. "
               "Higher weight = greater traffic disruption potential.")