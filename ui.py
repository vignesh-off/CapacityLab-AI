"""Static dashboard chrome and locally drawn SVG illustrations."""

import base64
from html import escape

import streamlit as st


def shell(name, description, views, color, accent, svg):
    st.set_page_config(
        page_title=name, layout="wide", page_icon="◈", initial_sidebar_state="expanded"
    )
    st.html(
        """<style>
    [data-testid="stMainBlockContainer"]{padding:3.2rem 2.4rem 4rem;max-width:1150px}
    [data-testid="stSidebar"]{border-right:1px solid #e1e5ee}
    [data-testid="stSidebar"] [data-testid="stRadio"] label{padding:7px 3px}
    [data-testid="stVerticalBlockBorderWrapper"], [data-testid="stForm"]{background:#fff;border-radius:14px;border-color:#dce1ec}
    .brand{font:700 26px system-ui;letter-spacing:-1px}
    .hero{display:flex;justify-content:space-between;align-items:center;border-radius:18px;padding:20px 30px;min-height:144px;background:COLOR}
    .hero img{width:30%;max-height:117px}
    .hero h2{color:white;font:600 clamp(24px,3vw,39px)/1.12 system-ui;padding:0;letter-spacing:-1.3px;margin:7px 0}
    .hero p{color:#e1e9f7;font:14px/1.5 system-ui;margin:0}
    .hero small,.label{font:700 11px/1.4 system-ui;letter-spacing:1.6px;text-transform:uppercase;color:ACCENT}
    .label{color:#566381}
    div[data-testid=stMetricValue]{font-size:1.8rem;letter-spacing:-1px;font-weight:600}
    .stButton button,.stFormSubmitButton button{min-height:2.65rem;border-radius:10px}
    @media(max-width:820px){.hero img{display:none}.hero{padding:20px}[data-testid="stMainBlockContainer"]{padding:3.5rem 1rem}}
    </style>""".replace("COLOR", color).replace("ACCENT", accent)
    )
    with st.sidebar:
        st.html(f'<div class="brand" style="color:{color}">◈ &nbsp;{name}</div>')
        st.caption(description)
        st.divider()
        page = st.radio("Navigation", list(views), label_visibility="collapsed")
        st.divider()
        st.html('<div class="label">Local workspace</div>')
    img = base64.b64encode(
        (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 120">'
            + svg
            + "</svg>"
        ).encode()
    ).decode()
    title, subtitle = views[page]
    st.html(
        f'<div class="hero"><div><small>{escape(name)} &nbsp; / &nbsp; {escape(page)}</small><h2>{escape(title)}</h2><p>{escape(subtitle)}</p></div><img alt="" src="data:image/svg+xml;base64,{img}"></div>'
    )
    return page
