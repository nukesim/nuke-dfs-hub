"""2027 PGA Bestball draft lab, V2: portfolio ownership."""
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from nuke_nav import render_nav

st.set_page_config(page_title="PGA Bestball Tool | NUKE", page_icon="⛳", layout="wide")
render_nav()
asset = Path(__file__).resolve().parents[1] / "assets" / "pga_bestball_2027.html"
if asset.is_file():
    components.html(asset.read_text(encoding="utf-8"), height=1250, scrolling=True)
else:
    st.error("PGA Bestball data asset is missing.")
