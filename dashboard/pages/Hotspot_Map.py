
"""Hotspot Map – Interactive geo visualization of violation clusters."""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
BASE  = os.path.normpath(os.path.join(_HERE, "..", "..", "data", "processed"))

@st.cache_data
def load_data():
    df       = pd.read_parquet(f"{BASE}/cleaned.parquet")
    clusters = pd.read_parquet(f"{BASE}/hotspot_features.parquet")
    return df, clusters

RISK_COLORS = {
    'CRITICAL': '#ff1744',
    'HIGH':     '#ff6d00',
    'MEDIUM':   '#ffea00',
    'LOW':      '#69f0ae',
}
RISK_SIZES = {'CRITICAL': 22, 'HIGH': 16, 'MEDIUM': 11, 'LOW': 7}

def render():
    df, clusters = load_data()

    st.markdown("## 🗺️ Parking Hotspot Intelligence Map")
    st.markdown("Geospatial clustering of parking violations using **DBSCAN (300m radius)** — "
                "identifies high-density enforcement zones across Bengaluru.")
    st.divider()

    # ── Filters ──────────────────────────────────────────────────────────────
    col1, col2, col3 = st.columns([2, 2, 2])
    with col1:
        risk_filter = st.multiselect(
            "Risk Level", ['CRITICAL','HIGH','MEDIUM','LOW'],
            default=['CRITICAL','HIGH','MEDIUM'],
        )
    with col2:
        station_opts = ['All'] + sorted(clusters['station'].unique().tolist())
        station_sel  = st.selectbox("Police Station", station_opts)
    with col3:
        min_count = st.slider("Min. Violations in Cluster", 5, 200, 10, step=5)

    # ── Filter clusters ───────────────────────────────────────────────────────
    mask = clusters['risk_level'].isin(risk_filter) & (clusters['count'] >= min_count)
    if station_sel != 'All':
        mask &= clusters['station'] == station_sel
    vis = clusters[mask].copy()
    vis['risk_level_str'] = vis['risk_level'].astype(str)
    vis['color'] = vis['risk_level_str'].map(RISK_COLORS)
    vis['size']  = vis['risk_level_str'].map(RISK_SIZES)
    vis['label'] = vis.apply(
        lambda r: f"Cluster #{r['rank']}<br>"
                  f"Risk: {r['risk_level_str']} (CRI: {r['cri_score']})<br>"
                  f"Violations: {r['count']:,}<br>"
                  f"Station: {r['station']}<br>"
                  f"Top: {r['top_violation']}", axis=1
    )

    # ── Individual violations scatter (background) ────────────────────────────
    sample_df = df.sample(min(3000, len(df)), random_state=42)

    # ── Main Map ──────────────────────────────────────────────────────────────
    fig = go.Figure()

    # Layer 1: individual violation points (faint background)
    fig.add_trace(go.Scattermapbox(
        lat=sample_df['latitude'],
        lon=sample_df['longitude'],
        mode='markers',
        marker=dict(size=3, color='#4fc3f7', opacity=0.25),
        name='Individual Violations',
        hoverinfo='skip',
    ))

    # Layer 2: cluster centroids colored by risk
    for risk in ['LOW','MEDIUM','HIGH','CRITICAL']:
        sub = vis[vis['risk_level_str'] == risk]
        if sub.empty:
            continue
        fig.add_trace(go.Scattermapbox(
            lat=sub['lat'],
            lon=sub['lon'],
            mode='markers',
            marker=dict(
                size=sub['size'].tolist(),
                color=RISK_COLORS[risk],
                opacity=0.9,
            ),
            text=sub['label'],
            hovertemplate='%{text}<extra></extra>',
            name=f'{risk} ({len(sub)})',
        ))

    fig.update_layout(
        mapbox=dict(
            style='open-street-map',
            center=dict(lat=12.97, lon=77.59),
            zoom=11,
        ),
        paper_bgcolor='rgba(0,0,0,0)',
        margin=dict(l=0, r=0, t=0, b=0),
        height=540,
        legend=dict(
            bgcolor='rgba(255,255,255,0.85)',
            font=dict(color='#111111', size=11),
            bordercolor='#cccccc',
            borderwidth=1,
        ),
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Cluster Table ─────────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>Hotspot Cluster Details</div>",
                unsafe_allow_html=True)

    show_cols = ['rank','cri_score','risk_level_str','count','station',
                 'top_violation','violation_diversity','junction','weekend_ratio']
    rename = {
        'rank':'#', 'cri_score':'CRI Score', 'risk_level_str':'Risk',
        'count':'Violations', 'station':'Police Station',
        'top_violation':'Top Violation', 'violation_diversity':'Violation Types',
        'junction':'Junction Proximity', 'weekend_ratio':'Weekend Ratio'
    }

    table = vis[show_cols].rename(columns=rename).head(30)
    table['CRI Score'] = table['CRI Score'].apply(lambda x: f"{x:.1f}")
    table['Junction Proximity'] = table['Junction Proximity'].apply(lambda x: f"{x*100:.0f}%")
    table['Weekend Ratio'] = table['Weekend Ratio'].apply(lambda x: f"{x*100:.0f}%")

    def risk_color_row(row):
        colors = {
            'CRITICAL': 'background-color: rgba(255,23,68,0.15);',
            'HIGH':     'background-color: rgba(255,109,0,0.12);',
            'MEDIUM':   'background-color: rgba(255,234,0,0.08);',
            'LOW':      'background-color: rgba(105,240,174,0.06);',
        }
        return [colors.get(row['Risk'], '')] * len(row)

    st.dataframe(
        table.style.apply(risk_color_row, axis=1),
        use_container_width=True,
        height=350,
    )

    # ── Quick Stats ───────────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>Cluster Distribution</div>",
                unsafe_allow_html=True)
    colA, colB = st.columns(2)

    with colA:
        risk_counts = vis['risk_level_str'].value_counts().reindex(
            ['CRITICAL','HIGH','MEDIUM','LOW'], fill_value=0
        )
        fig2 = go.Figure(go.Bar(
            x=risk_counts.index.tolist(),
            y=risk_counts.values.tolist(),
            marker_color=[RISK_COLORS[r] for r in risk_counts.index],
            text=risk_counts.values.tolist(),
            textposition='outside',
        ))
        fig2.update_layout(
            title=dict(text='Clusters by Risk Level', font=dict(color='#cfd8dc', size=12)),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc'), margin=dict(l=5,r=5,t=35,b=5),
            yaxis=dict(gridcolor='#1e3a5f', color='#cfd8dc'),
            xaxis=dict(color='#cfd8dc'), height=230,
        )
        st.plotly_chart(fig2, use_container_width=True)

    with colB:
        cri_fig = go.Figure(go.Histogram(
            x=clusters['cri_score'], nbinsx=20,
            marker=dict(
                color=clusters['cri_score'],
                colorscale=[[0,'#69f0ae'],[0.5,'#ffea00'],[0.75,'#ff6d00'],[1,'#ff1744']],
                line=dict(width=0),
            ),
        ))
        cri_fig.update_layout(
            title=dict(text='CRI Score Distribution', font=dict(color='#cfd8dc', size=12)),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc'), margin=dict(l=5,r=5,t=35,b=5),
            xaxis=dict(title='CRI Score', gridcolor='#1e3a5f', color='#cfd8dc'),
            yaxis=dict(title='# Clusters', gridcolor='#1e3a5f', color='#cfd8dc'),
            height=230,
        )
        st.plotly_chart(cri_fig, use_container_width=True)