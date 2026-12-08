"""2027 PGA Bestball draft lab, V10: draft value and ADP trends."""
from pathlib import Path
import json
import base64
from urllib.parse import urlparse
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
    # Inject only a public Supabase project key. Never expose a service-role key.
    try:
        # The publishable key is intentionally public; authenticated row-level
        # security in Supabase protects each user's portfolio.
        cfg = {
            "url": "https://fsprrmcqtyocgimrhbia.supabase.co",
            "publishable_key": "sb_publishable_kAXxapkKk_d0lfRAeREnEg_lnk9CTwB",
        }
        try:
            # Allow a deployment-specific override if one is configured.
            cfg = st.secrets.get("pga_cloud", cfg)
        except Exception:
            pass
        url = str(cfg["url"]).rstrip("/")
        key = str(cfg["publishable_key"])
        parsed = urlparse(url)
        allowed = key.startswith("sb_publishable_")
        if not allowed and key.count(".") == 2:
            segment = key.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
            allowed = claims.get("role") == "anon"
        if (allowed and parsed.scheme == "https" and parsed.hostname
                and parsed.hostname.endswith(".supabase.co")
                and not parsed.path and not parsed.query and not parsed.fragment
                and not parsed.username and not parsed.password and not parsed.port):
            config = json.dumps({"url": url, "key": key}, ensure_ascii=True).replace("<", "\\u003c")
            html = html.replace("/*NUKE_CLOUD_CONFIG*/ null", "/*NUKE_CLOUD_CONFIG*/ " + config, 1)
    except Exception:
        # Unconfigured or invalid credentials: remain in local-only mode.
        pass
    components.html(html, height=900, scrolling=True)
else:
    st.error("PGA Bestball data asset is missing.")
