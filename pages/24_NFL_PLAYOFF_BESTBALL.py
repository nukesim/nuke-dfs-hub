"""NFL playoff bestball: The Mitten draft room and final-lineup paths."""
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from nuke_nav import render_nav
from nuke_playoff_data import render_playoff_html

st.set_page_config(page_title="NFL Playoff Bestball | NUKE", page_icon="🏆",
                   layout="wide", initial_sidebar_state="collapsed")
render_nav()
st.markdown("""
<style>
[data-testid="stMainBlockContainer"], .main .block-container {
    max-width:none!important; padding:3.1rem .45rem .2rem!important;
}
iframe[title="streamlit.components.v1.html"], [data-testid="stIFrame"] iframe {
    width:100%!important; height:calc(100vh - 3.8rem)!important;
    height:calc(100dvh - 3.8rem)!important; min-height:420px; border:0;
}
</style>
""", unsafe_allow_html=True)
try:
    html = render_playoff_html(Path(__file__).resolve().parents[1] / "assets")
    components.html(html, height=900, scrolling=True)
except (OSError, ValueError, KeyError) as error:
    st.error("NFL Playoff Bestball could not load its ADP or bracket assets.")
    st.caption(str(error))
