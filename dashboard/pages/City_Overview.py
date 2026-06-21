"""City Overview – KPI summary and high-level analytics."""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import ast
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

    st.markdown("## 🏙️ Bengaluru Parking Violation Intelligence")
    st.markdown("Real-time analytics from **Bengaluru Traffic Police (ASTraM)** field data · Nov 2023 – Apr 2024")
    st.divider()

    # ── KPI Row ──────────────────────────────────────────────────────────────
    c1, c2, c3, c4, c5 = st.columns(5)
    total      = int(df['num_violations'].sum()) if 'num_violations' in df.columns else len(df)
    n_clusters = len(clusters)
    n_critical = int((clusters['risk_level'] == 'CRITICAL').sum())
    n_stations = stations['police_station'].nunique()
    approval   = round((df['validation_status'] == 'approved').mean() * 100, 1)

    for col, val, label, color in [
        (c1, f"{total:,}",     "Total Violations",    "#4fc3f7"),
        (c2, f"{n_clusters}",  "Hotspot Clusters",    "#ff6d00"),
        (c3, f"{n_critical}",  "Critical Zones",      "#ff1744"),
        (c4, f"{n_stations}",  "Police Stations",     "#69f0ae"),
        (c5, f"{approval}%",   "Approval Rate",       "#ce93d8"),
    ]:
        col.markdown(f"""
        <div class='metric-card'>
          <div class='value' style='color:{color}'>{val}</div>
          <div class='label'>{label}</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("")

    # ── Row 2: Violation type distribution + Vehicle breakdown ───────────────
    left, right = st.columns([3, 2])

    with left:
        st.markdown("<div class='section-header'>Top Violation Types</div>",
                    unsafe_allow_html=True)

        # ── Robust violation list extraction ─────────────────────────────────
        violations = []
        if 'violation_list' in df.columns:
            for v in df['violation_list']:
                violations.extend(_parse_violation_list(v))
        elif 'primary_violation' in df.columns:
            violations = df['primary_violation'].dropna().tolist()

        if violations:
            vc  = Counter(violations).most_common(10)
            vdf = pd.DataFrame(vc, columns=['Violation', 'Count'])

            color_map = {
                'WRONG PARKING':           '#ff6d00',
                'NO PARKING':              '#ff1744',
                'PARKING IN A MAIN ROAD':  '#ffea00',
                'DEFECTIVE NUMBER PLATE':  '#ce93d8',
                'PARKING ON FOOTPATH':     '#4fc3f7',
            }
            colors = [color_map.get(v, '#78909c') for v in vdf['Violation']]

            fig = go.Figure(go.Bar(
                x=vdf['Count'],
                y=vdf['Violation'],
                orientation='h',
                marker=dict(color=colors, line=dict(width=0)),
                text=vdf['Count'].apply(lambda x: f"{x:,}"),
                textposition='outside',
            ))
            fig.update_layout(
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                font=dict(color='#cfd8dc', size=12),
                margin=dict(l=10, r=60, t=10, b=10),
                xaxis=dict(showgrid=True, gridcolor='#1e3a5f', color='#cfd8dc'),
                yaxis=dict(showgrid=False, color='#cfd8dc', autorange='reversed'),
                height=320,
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No violation type data available — check `violation_list` column in cleaned.parquet.")

    with right:
        st.markdown("<div class='section-header'>Vehicle Type Split</div>",
                    unsafe_allow_html=True)
        vtypes = df['vehicle_type'].value_counts().head(8)
        fig2 = go.Figure(go.Pie(
            labels=vtypes.index.tolist(),
            values=vtypes.values.tolist(),
            hole=0.5,
            marker=dict(colors=[
                '#4fc3f7','#ff6d00','#69f0ae','#ff1744',
                '#ce93d8','#ffea00','#80cbc4','#bcaaa4'
            ]),
            textinfo='label+percent',
            textfont=dict(color='#cfd8dc', size=11),
        ))
        fig2.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc'),
            showlegend=False,
            margin=dict(l=5, r=5, t=10, b=10),
            height=320,
        )
        st.plotly_chart(fig2, use_container_width=True)

    # ── Row 3: Hourly pattern + Station heatmap ────────────────────────────────
    left2, right2 = st.columns([2, 3])

    with left2:
        st.markdown("<div class='section-header'>Violations by Hour</div>",
                    unsafe_allow_html=True)
        hourly = df.groupby('hour').size().reset_index(name='count')
        fig3 = go.Figure(go.Scatter(
            x=hourly['hour'], y=hourly['count'],
            mode='lines+markers',
            line=dict(color='#4fc3f7', width=2.5),
            marker=dict(color='#ff6d00', size=7),
            fill='tozeroy',
            fillcolor='rgba(79,195,247,0.08)',
        ))
        fig3.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=11),
            margin=dict(l=10, r=10, t=10, b=10),
            xaxis=dict(tickvals=list(range(0,24,3)), title='Hour of Day',
                       gridcolor='#1e3a5f', color='#cfd8dc'),
            yaxis=dict(gridcolor='#1e3a5f', color='#cfd8dc', title='Violations'),
            height=270,
        )
        st.plotly_chart(fig3, use_container_width=True)

    with right2:
        st.markdown("<div class='section-header'>Top 10 Stations – Violation Heatmap</div>",
                    unsafe_allow_html=True)
        top10 = stations.nlargest(10, 'total_violations')
        dow_data = df[df['police_station'].isin(top10['police_station'])].groupby(
            ['police_station', 'day_name']
        ).size().reset_index(name='count')
        pivot = dow_data.pivot(index='police_station', columns='day_name', values='count').fillna(0)
        day_order = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
        pivot = pivot.reindex(columns=[d for d in day_order if d in pivot.columns])

        fig4 = go.Figure(go.Heatmap(
            z=pivot.values,
            x=pivot.columns.tolist(),
            y=pivot.index.tolist(),
            colorscale=[[0,'#0a0e1a'],[0.3,'#1a4a7f'],[0.7,'#ff6d00'],[1.0,'#ff1744']],
            showscale=True,
            hoverongaps=False,
        ))
        fig4.update_layout(
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=10),
            margin=dict(l=10, r=10, t=10, b=10),
            height=270,
            xaxis=dict(color='#cfd8dc'),
            yaxis=dict(color='#cfd8dc'),
        )
        st.plotly_chart(fig4, use_container_width=True)

    # ── Row 4: Validation status + Multi-violation + Top Junctions ────────────
    st.markdown("<div class='section-header'>Data Quality & Enforcement Metrics</div>",
                unsafe_allow_html=True)
    q1, q2, q3 = st.columns(3)

    with q1:
        vstat = df['validation_status'].value_counts()
        status_colors = {'approved':'#69f0ae','rejected':'#ff1744',
                         'duplicate':'#ffea00','processing':'#4fc3f7'}
        fig5 = go.Figure(go.Bar(
            x=vstat.index.tolist(), y=vstat.values.tolist(),
            marker_color=[status_colors.get(s,'#78909c') for s in vstat.index],
            text=vstat.values.tolist(), textposition='outside',
        ))
        fig5.update_layout(
            title=dict(text='Validation Status', font=dict(color='#cfd8dc', size=12)),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=11),
            margin=dict(l=5, r=5, t=35, b=5),
            yaxis=dict(gridcolor='#1e3a5f', color='#cfd8dc'),
            xaxis=dict(color='#cfd8dc'),
            height=220,
        )
        st.plotly_chart(fig5, use_container_width=True)

    with q2:
        multiv = df['num_violations'].value_counts().sort_index()
        fig6 = go.Figure(go.Bar(
            x=[f"{v} violation{'s' if v>1 else ''}" for v in multiv.index],
            y=multiv.values.tolist(),
            marker_color=['#69f0ae','#ffea00','#ff6d00','#ff1744','#ce93d8'][:len(multiv)],
            text=multiv.values.tolist(), textposition='outside',
        ))
        fig6.update_layout(
            title=dict(text='Violations per Record', font=dict(color='#cfd8dc', size=12)),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=11),
            margin=dict(l=5, r=5, t=35, b=5),
            yaxis=dict(gridcolor='#1e3a5f', color='#cfd8dc'),
            xaxis=dict(color='#cfd8dc'),
            height=220,
        )
        st.plotly_chart(fig6, use_container_width=True)

    with q3:
        junc = df['junction_name'].value_counts().head(6).reset_index()
        junc.columns = ['Junction','Count']
        junc['Junction'] = junc['Junction'].apply(
            lambda x: x.replace('BTP','BTP ').replace(' - ',' · ')[:30] + ('…' if len(x)>30 else '')
        )
        fig7 = go.Figure(go.Bar(
            x=junc['Count'], y=junc['Junction'],
            orientation='h',
            marker_color='#4fc3f7',
            text=junc['Count'], textposition='outside',
        ))
        fig7.update_layout(
            title=dict(text='Top Junctions', font=dict(color='#cfd8dc', size=12)),
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#cfd8dc', size=10),
            margin=dict(l=5, r=50, t=35, b=5),
            xaxis=dict(gridcolor='#1e3a5f', color='#cfd8dc'),
            yaxis=dict(color='#cfd8dc'),
            height=220,
        )
        st.plotly_chart(fig7, use_container_width=True)