"""
dashboard.py – Streamlit real-time dashboard for Honeybadger.

Launch with:
    streamlit run dashboard.py

The page auto-refreshes every DASHBOARD_REFRESH_SECONDS seconds.
"""

import time
import requests
import pandas as pd
import streamlit as st

from config import DASHBOARD_REFRESH_SECONDS, GEOIP_API_URL
from database import get_all_commands, get_all_sessions, get_stats

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="🍯 Honeybadger – SSH Honeypot",
    page_icon="🍯",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@400;600&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    /* Dark terminal feel */
    .stApp {
        background: linear-gradient(135deg, #0d0d0d 0%, #1a1a2e 50%, #16213e 100%);
        color: #e0e0e0;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f3460 0%, #16213e 100%);
        border-right: 1px solid #e94560;
    }

    section[data-testid="stSidebar"] * {
        color: #e0e0e0 !important;
    }

    /* Metric cards */
    [data-testid="metric-container"] {
        background: rgba(233,69,96,0.1);
        border: 1px solid rgba(233,69,96,0.4);
        border-radius: 12px;
        padding: 16px;
        backdrop-filter: blur(8px);
    }

    [data-testid="metric-container"] label {
        color: #e94560 !important;
        font-weight: 600;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 1px;
    }

    [data-testid="metric-container"] [data-testid="stMetricValue"] {
        color: #ffffff !important;
        font-size: 2rem;
        font-weight: 700;
    }

    /* Dataframe */
    .stDataFrame {
        border: 1px solid rgba(233,69,96,0.3);
        border-radius: 8px;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        background: rgba(255,255,255,0.03);
        border-radius: 8px;
        gap: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        color: #aaa;
        border-radius: 6px;
    }
    .stTabs [aria-selected="true"] {
        background: rgba(233,69,96,0.25) !important;
        color: #e94560 !important;
        font-weight: 600;
    }

    /* Title */
    .honeybadger-title {
        font-size: 2.4rem;
        font-weight: 700;
        background: linear-gradient(90deg, #e94560, #f5a623, #e94560);
        background-size: 200%;
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        animation: shimmer 3s infinite linear;
        margin-bottom: 0;
    }
    .honeybadger-sub {
        color: #777;
        font-size: 0.9rem;
        margin-top: 2px;
    }
    @keyframes shimmer {
        0%   { background-position: 0% 50%; }
        100% { background-position: 200% 50%; }
    }

    /* Live badge */
    .live-badge {
        display: inline-block;
        background: #e94560;
        color: white;
        font-size: 0.7rem;
        font-weight: 700;
        padding: 2px 10px;
        border-radius: 99px;
        letter-spacing: 1px;
        animation: pulse 1.5s ease-in-out infinite;
        vertical-align: middle;
        margin-left: 12px;
    }
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50%       { opacity: 0.4; }
    }

    /* Command cell monospace */
    code { font-family: 'JetBrains Mono', monospace; }
    </style>
    """,
    unsafe_allow_html=True,
)


# ── Geo-IP cache (simple in-memory) ──────────────────────────────────────────
@st.cache_data(ttl=3600)
def _geolocate(ip: str) -> dict:
    """Return lat/lon/country/city for an IP, or empty dict on failure."""
    if ip in ("127.0.0.1", "::1", "localhost"):
        return {}
    try:
        r = requests.get(GEOIP_API_URL.format(ip=ip), timeout=5)
        data = r.json()
        if data.get("lat") and data.get("lon"):
            return data
    except Exception:
        pass
    return {}


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown(
    '<p class="honeybadger-title">🍯 Honeybadger'
    '<span class="live-badge">● LIVE</span></p>'
    '<p class="honeybadger-sub">SSH Honeypot · Real-time Attacker Intelligence</p>',
    unsafe_allow_html=True,
)
st.divider()


# ── Sidebar stats ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📊 Statistics")
    stats = get_stats()

    st.metric("Total Sessions", stats["total_sessions"])
    st.metric("Unique IPs", stats["unique_ips"])
    st.metric("Commands Captured", stats["total_commands"])

    st.divider()
    st.markdown("## ⚙️ Settings")
    refresh = st.slider(
        "Refresh interval (s)", min_value=1, max_value=30,
        value=DASHBOARD_REFRESH_SECONDS
    )
    st.divider()
    st.markdown(
        "<small style='color:#555'>Honeybadger v1.0 · Powered by Ollama & Paramiko</small>",
        unsafe_allow_html=True,
    )


# ── Main tabs ─────────────────────────────────────────────────────────────────
tab_sessions, tab_commands, tab_map = st.tabs(
    ["🖥  Sessions", "💬  Commands", "🗺  Attacker Map"]
)


# ── Sessions tab ──────────────────────────────────────────────────────────────
with tab_sessions:
    sessions = get_all_sessions()
    if sessions:
        df = pd.DataFrame(sessions)
        df.rename(
            columns={
                "id": "ID",
                "ip": "IP Address",
                "port": "Port",
                "username": "Username",
                "password": "Password",
                "connected_at": "Connected At",
                "disconnected_at": "Disconnected At",
            },
            inplace=True,
        )
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "ID": st.column_config.NumberColumn(width="small"),
                "Port": st.column_config.NumberColumn(width="small"),
                "Password": st.column_config.TextColumn(width="medium"),
            },
        )
    else:
        st.info("No attacker sessions yet — waiting for connections on port 2222…")


# ── Commands tab ──────────────────────────────────────────────────────────────
with tab_commands:
    commands = get_all_commands()
    if commands:
        df = pd.DataFrame(commands)
        df.rename(
            columns={
                "id": "ID",
                "ip": "IP Address",
                "username": "Username",
                "command": "Command",
                "response": "Response",
                "timestamp": "Timestamp",
            },
            inplace=True,
        )
        # Truncate long responses for display
        df["Response"] = df["Response"].str[:200] + df["Response"].str[200:].apply(
            lambda s: "…" if s else ""
        )
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Command": st.column_config.TextColumn(width="medium"),
                "Response": st.column_config.TextColumn(width="large"),
            },
        )
    else:
        st.info("No commands logged yet.")


# ── Map tab ───────────────────────────────────────────────────────────────────
with tab_map:
    sessions = get_all_sessions()
    if sessions:
        unique_ips = list({s["ip"] for s in sessions})
        geo_rows = []
        with st.spinner("Geolocating attacker IPs…"):
            for ip in unique_ips:
                geo = _geolocate(ip)
                if geo:
                    geo_rows.append(
                        {
                            "ip": ip,
                            "lat": geo["lat"],
                            "lon": geo["lon"],
                            "country": geo.get("country", ""),
                            "city": geo.get("city", ""),
                        }
                    )

        if geo_rows:
            import pydeck as pdk

            geo_df = pd.DataFrame(geo_rows)
            layer = pdk.Layer(
                "ScatterplotLayer",
                geo_df,
                get_position="[lon, lat]",
                get_color="[233, 69, 96, 200]",
                get_radius=80000,
                pickable=True,
            )
            view = pdk.ViewState(latitude=20, longitude=0, zoom=1.2)
            st.pydeck_chart(
                pdk.Deck(
                    layers=[layer],
                    initial_view_state=view,
                    tooltip={"text": "{ip}\n{city}, {country}"},
                    map_style="mapbox://styles/mapbox/dark-v10",
                )
            )
            st.dataframe(geo_df, use_container_width=True, hide_index=True)
        else:
            st.info("Could not geolocate any IPs (localhost connections are excluded).")
    else:
        st.info("No sessions yet.")


# ── Auto-refresh ──────────────────────────────────────────────────────────────
time.sleep(refresh)
st.rerun()
