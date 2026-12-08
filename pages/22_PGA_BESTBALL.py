"""2027 PGA Bestball draft lab, V8.1: sortable draft board."""
from pathlib import Path
import json
import streamlit as st
import streamlit.components.v1 as components
from nuke_nav import render_nav

st.set_page_config(page_title="PGA Bestball Tool | NUKE", page_icon="⛳", layout="wide", initial_sidebar_state="collapsed")
render_nav()
# Scope the viewport layout to this page only; the iframe is the single vertical
# scrolling surface for the dashboard. Horizontal scrolling is retained for wide matrices.
st.markdown("""
<style>
    [data-testid="stMainBlockContainer"], .main .block-container {
        max-width: none !important;
        padding: 3.1rem 0.45rem 0.2rem !important;
    }
    iframe[title="streamlit.components.v1.html"],
    [data-testid="stIFrame"] iframe {
        width: 100% !important;
        height: calc(100vh - 3.8rem) !important;
        height: calc(100dvh - 3.8rem) !important;
        min-height: 420px;
        border: 0;
    }
</style>
""", unsafe_allow_html=True)
asset = Path(__file__).resolve().parents[1] / "assets" / "pga_bestball_2027.html"
if asset.is_file():
    html = asset.read_text(encoding="utf-8")
    marker = '/*NUKE_HISTORY_PAYLOAD*/ {"seasons":[],"errors":["Archive unavailable; using individually checked fallback records."]}'
    if marker in html:
        try:
            from pga_bestball_history import historical_payload
            payload = historical_payload()
            # Do not allow source text to close the iframe script tag.
            data = json.dumps(payload, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
            html = html.replace(marker, "/*NUKE_HISTORY_PAYLOAD*/ " + data, 1)
        except Exception:
            # Standalone verified fallback stays in the asset.
            pass
    components.html(html, height=900, scrolling=True)
else:
    st.error("PGA Bestball data asset is missing.")
