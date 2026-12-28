import streamlit as st
import nuke_numpy_hotfix  # narrow UFC NumPy cast guard; no-op for normal np.where calls

BUY_ME_A_COFFEE_URL = "https://buymeacoffee.com/nukedfs"
VENMO_URL = "https://account.venmo.com/u/Bryson-Anderson-1"


def _clean_player_takes(field):
    takes=dict(st.session_state.get("nuke_player_takes",{}) or {})
    cleaned={}
    for pid,pref in takes.items():
        p=dict(pref or {})
        if field=="boost": p["boost"]=0.0
        elif field=="min": p["min"]=0.0
        elif field=="max": p.pop("max",None)
        boost=float(p.get("boost",0.0) or 0.0); mn=float(p.get("min",0.0) or 0.0); has_max="max" in p
        if abs(boost)>1e-9 or mn>1e-9 or has_max:
            cleaned[int(pid)]={"boost":boost,"min":mn,**({"max":float(p["max"])} if has_max else {})}
    st.session_state["nuke_player_takes"]=cleaned
    st.session_state.pop("player_takes_editor",None)
    st.rerun()


def render_nav():
    st.markdown("""
        <style>
        div[data-testid="stMetricValue"], div[data-testid="stMetricValue"] *,
        div[data-testid="stMetricLabel"], div[data-testid="stMetricLabel"] * {
            max-width:none!important;width:auto!important;overflow:visible!important;text-overflow:clip!important;white-space:normal!important;overflow-wrap:anywhere!important;
        }
        div[data-testid="stMetric"], div[data-testid="stMetric"] > div {overflow:visible!important;min-width:0!important;}
        </style>
    """,unsafe_allow_html=True)

    with st.sidebar:
        st.page_link("pages/14_NUKE_SIM.py", label="NFL Sim", icon="🏈")
        st.page_link("pages/21_NFL_SPY.py", label="NFL SPY Builder", icon="🎯")
        st.page_link("pages/24_NFL_PLAYOFF_BESTBALL.py", label="NFL Playoff Bestball", icon="🏆")
        st.page_link("pages/13_SHOWDOWN_SIM.py", label="NFL Showdown Sim", icon="⚡")
        st.page_link("pages/15_PGA_SIM.py", label="PGA Sim", icon="⛳")
        st.page_link("pages/22_PGA_BESTBALL.py", label="PGA Bestball Tool", icon="⛳")
        st.page_link("pages/23_MLB_BESTBALL.py", label="MLB Bestball Tool", icon="⚾")
        st.page_link("pages/16_NHL_SIM.py", label="NHL Sim", icon="🏒")
        st.page_link("pages/17_MMA_SIM.py", label="MMA 150-Max Sim", icon="🥊")
        st.page_link("pages/19_UFC_SINGLE_ENTRY.py", label="UFC Single Entry", icon="🥋")
        st.page_link("pages/18_CONTEST_FILL.py", label="Contest Fill Tracker", icon="📈")
        st.page_link("pages/11_GUIDE.py", label="Guide / About", icon="❓")


        if st.session_state.get("nuke_player_takes"):
            st.divider(); st.markdown("### SIM Player Takes"); st.caption("Clear every saved override in one click.")
            r1,r2,r3=st.columns(3)
            if r1.button("Boosts",key="nav_clear_boosts",use_container_width=True,help="Clear all player Boost values"): _clean_player_takes("boost")
            if r2.button("Min %",key="nav_clear_mins",use_container_width=True,help="Clear all player minimum exposure targets"): _clean_player_takes("min")
            if r3.button("Max %",key="nav_clear_maxes",use_container_width=True,help="Clear all player-specific maximums and return them to the global Max player % setting"): _clean_player_takes("max")

        st.divider(); st.markdown("### ❤️ Support NUKE")
        st.caption("NUKE is completely free. If it helps your DFS process and you want to support continued development, any contribution is appreciated.")
        c1,c2=st.columns(2)
        with c1: st.link_button("☕ Coffee",BUY_ME_A_COFFEE_URL,use_container_width=True)
        with c2: st.link_button("💸 Venmo",VENMO_URL,use_container_width=True)
        st.caption("Buy Me a Coffee supports one-time or monthly contributions.")
        st.divider()
        st.caption("NUKE DFS is an independent fantasy sports research and lineup-building tool. It is not affiliated with or endorsed by DraftKings, FanDuel, or the NFL. Simulations and model outputs are estimates and do not guarantee outcomes or winnings. Play responsibly and follow applicable laws and platform rules.")

# Streamlit Cloud nav refresh marker: 2026-10-17 UFC single-entry deploy

