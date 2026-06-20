"""AI Copilot – Natural language Q&A over ParkPulseAI data using Cohere API."""
import streamlit as st
import pandas as pd
import json
import numpy as np
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from src.utils.config import cfg

BASE = "data/processed"

@st.cache_data
def load_context():
    df       = pd.read_parquet(f"{BASE}/cleaned.parquet")
    clusters = pd.read_parquet(f"{BASE}/hotspot_features.parquet")
    stations = pd.read_parquet(f"{BASE}/station_features.parquet")

    from collections import Counter
    all_v = []
    for v in df['violation_list']:
        if isinstance(v, list):
            all_v.extend(v)
    top_violations = dict(Counter(all_v).most_common(10))

    ctx = {
        "dataset_summary": {
            "total_records": len(df),
            "date_range": "November 2023 – April 2024",
            "city": "Bengaluru, Karnataka, India",
            "source": "Bengaluru Traffic Police – ASTraM Unit",
        },
        "violation_stats": {
            "top_violation_types": top_violations,
            "multi_violation_records": int((df['num_violations'] > 1).sum()),
            "approval_rate_pct": round((df['validation_status'] == 'approved').mean() * 100, 1),
        },
        "vehicle_breakdown": {k: int(v) for k, v in df['vehicle_type'].value_counts().head(8).items()},
        "hotspot_summary": {
            "total_clusters": len(clusters),
            "critical_zones": int((clusters['risk_level'] == 'CRITICAL').sum()),
            "high_zones":     int((clusters['risk_level'] == 'HIGH').sum()),
            "top_5_clusters": [
                {k: (int(v) if isinstance(v, np.integer) else
                     float(v) if isinstance(v, np.floating) else str(v))
                 for k, v in row.items()}
                for row in clusters.head(5)[
                    ['rank','cri_score','risk_level','count','station','top_violation']
                ].to_dict(orient='records')
            ],
        },
        "station_summary": {
            "total_stations": len(stations),
            "top_5_by_workload": [
                {k: (int(v) if isinstance(v, np.integer) else
                     float(v) if isinstance(v, np.floating) else str(v))
                 for k, v in row.items()}
                for row in stations.head(5)[
                    ['police_station','total_violations','approval_rate','top_violation']
                ].to_dict(orient='records')
            ],
        },
        "temporal_insights": {
            "peak_hours": "04:00–06:00 and 20:00–23:00",
            "busiest_day": "Friday",
            "peak_month": "January (8,894 violations)",
            "weekend_vs_weekday": f"{df['is_weekend'].mean()*100:.1f}% weekend violations",
        },
    }
    return ctx


SYSTEM_PROMPT = """You are ParkPulseAI Copilot, an expert AI assistant for the Bengaluru Traffic Police Parking Enforcement Intelligence System.

You have access to real parking violation analytics data from Bengaluru. Your role is to:
1. Answer natural language questions about parking violation patterns, hotspots, and enforcement strategy
2. Generate actionable recommendations for traffic police officers
3. Explain ML model outputs (DBSCAN clustering, CRI scoring, GBM forecasting) clearly
4. Suggest patrol strategies based on risk data
5. Provide data-backed insights about congestion impact

You are speaking with traffic police officers, enforcement planners, and data analysts.
Be precise, actionable, and concise. Use bullet points for recommendations.
Always ground your answers in the data context provided.
When suggesting patrol strategies, be specific about timing and officer counts.
When explaining CRI scores, contextualize them (e.g. "CRI 87 puts this zone in the top 5% for risk").
"""

SUGGESTED_QUESTIONS = [
    "Which zones need urgent patrol deployment tonight?",
    "What's driving high violations in Shivajinagar?",
    "How many officers to cover all critical hotspots?",
    "Which vehicle types cause the most main-road blockages?",
    "Explain how the CRI score is calculated",
    "What's the repeat offender pattern and how to address it?",
    "Which junctions have the highest spillover parking risk?",
    "Compare Upparpet and Malleshwaram workloads",
    "What enforcement actions reduce congestion the most?",
    "When is the best time for surprise enforcement sweeps?",
]


def call_cohere(messages: list, context: dict) -> str:
    """Call Cohere Chat API with conversation history."""
    api_key = cfg.cohere_api_key
    if not api_key or "PASTE" in api_key:
        return (
            "⚠️ **Cohere API key not configured.**\n\n"
            "Add your key to the `.env` file:\n"
            "```\nCOHERE_API_KEY=your_key_here\n```\n"
            "Get a free key at [dashboard.cohere.com](https://dashboard.cohere.com/api-keys)"
        )

    try:
        import cohere
        co = cohere.ClientV2(api_key=api_key)

        # Build system message with context
        system_content = (
            SYSTEM_PROMPT
            + f"\n\n## Live Dataset Context\n```json\n{json.dumps(context, indent=2)}\n```"
        )

        # Convert to Cohere message format
        cohere_messages = [{"role": "system", "content": system_content}]
        for m in messages:
            role = "user" if m["role"] == "user" else "assistant"
            cohere_messages.append({"role": role, "content": m["content"]})

        response = co.chat(
            model=cfg.cohere_model,
            messages=cohere_messages,
            max_tokens=800,
            temperature=0.3,
        )

        # Extract text from response
        for block in response.message.content:
            if hasattr(block, 'text'):
                return block.text
        return "No response generated."

    except ImportError:
        return "⚠️ Cohere package not installed. Run: `pip install cohere`"
    except Exception as e:
        err = str(e)
        if "401" in err or "unauthorized" in err.lower():
            return "Invalid Cohere API key. Check your `.env` file."
        if "429" in err:
            return "Cohere rate limit hit. Wait a moment and try again."
        return f"Cohere API error: {err}"


def render():
    context = load_context()

    st.markdown("## AI Copilot — ParkPulseAI Intelligence Assistant")
    st.markdown(
        "Ask anything about Bengaluru parking violations, hotspots, risk scores, "
        "or enforcement strategy. Powered by **Cohere Command R+** with live dataset context."
    )

    # API key status banner
    warnings = cfg.validate()
    cohere_warn = [w for w in warnings if "COHERE" in w]
    if cohere_warn:
        st.warning(f"⚠️ {cohere_warn[0]}", icon="🔑")
    else:
        st.success("Cohere API connected · Model: `" + cfg.cohere_model + "`", icon="🤖")

    st.divider()

    # ── Init chat ─────────────────────────────────────────────────────────────
    if "copilot_messages" not in st.session_state:
        st.session_state.copilot_messages = []

    # ── Suggested Questions ────────────────────────────────────────────────────
    if not st.session_state.copilot_messages:
        st.markdown("<div class='section-header'>💡 Suggested Questions</div>",
                    unsafe_allow_html=True)
        cols = st.columns(2)
        for i, q in enumerate(SUGGESTED_QUESTIONS[:6]):
            with cols[i % 2]:
                if st.button(q, key=f"sq_{i}", use_container_width=True):
                    st.session_state.copilot_messages.append({"role": "user", "content": q})
                    with st.spinner("🤖 Analyzing with Cohere..."):
                        reply = call_cohere(st.session_state.copilot_messages, context)
                    st.session_state.copilot_messages.append({"role": "assistant", "content": reply})
                    st.rerun()
        st.markdown("")

    # ── Chat Messages ──────────────────────────────────────────────────────────
    for msg in st.session_state.copilot_messages:
        if msg["role"] == "user":
            st.markdown(f"""
            <div style='display:flex;justify-content:flex-end;margin:8px 0'>
              <div style='background:linear-gradient(135deg,#1a4a7f,#0d2040);
                          border:1px solid #2a4a7f;border-radius:12px 12px 2px 12px;
                          padding:10px 14px;max-width:75%;color:#e0e0e0;font-size:.92rem'>
                {msg["content"]}
              </div>
            </div>""", unsafe_allow_html=True)
        else:
            formatted = msg["content"].replace("\n", "<br>")
            st.markdown(f"""
            <div style='display:flex;justify-content:flex-start;margin:8px 0'>
              <div style='margin-right:8px;font-size:1.3rem;align-self:flex-start;padding-top:4px'>🤖</div>
              <div style='background:linear-gradient(135deg,#0f1f3d,#0a0e1a);
                          border:1px solid #1e3a5f;border-radius:2px 12px 12px 12px;
                          padding:12px 16px;max-width:80%;color:#cfd8dc;font-size:.9rem;line-height:1.6'>
                {formatted}
              </div>
            </div>""", unsafe_allow_html=True)

    # ── Input ─────────────────────────────────────────────────────────────────
    st.markdown("")
    col_in, col_btn = st.columns([5, 1])
    with col_in:
        user_input = st.text_input(
            "Ask the AI Copilot...",
            placeholder="e.g. Which area needs the most urgent patrol tonight?",
            label_visibility="collapsed",
            key="copilot_input",
        )
    with col_btn:
        send = st.button("Send 🚀", use_container_width=True, type="primary")

    if send and user_input.strip():
        st.session_state.copilot_messages.append({"role": "user", "content": user_input.strip()})
        with st.spinner("🤖 Thinking..."):
            reply = call_cohere(st.session_state.copilot_messages, context)
        st.session_state.copilot_messages.append({"role": "assistant", "content": reply})
        st.rerun()

    col_clr, col_info = st.columns([1, 4])
    with col_clr:
        if st.button("🗑️ Clear Chat", use_container_width=True):
            st.session_state.copilot_messages = []
            st.rerun()
    with col_info:
        st.caption(
            "💬 Full conversation context maintained · Grounded in live ASTraM dataset · "
            f"Model: {cfg.cohere_model}"
        )

    st.divider()

    with st.expander("🔍 Dataset Context Sent to Cohere"):
        st.json(context)
