# mobile_fix.py - mobile ma sidebar ले page nadhakos, dashboard scroll hos
import streamlit as st

CSS = """
<style>
@media (max-width: 768px) {
  html, body, .stApp,
  [data-testid="stAppViewContainer"],
  [data-testid="stMain"], section.main {
    overflow-y: auto !important;
    -webkit-overflow-scrolling: touch;
  }
  .block-container {
    max-height: none !important;
    overflow: visible !important;
    max-width: 100% !important;
    padding: 1rem 0.75rem 4rem 0.75rem !important;
  }
  [data-testid="stSidebar"] { max-width: 85vw !important; }
  [data-testid="stSidebar"] > div:first-child { overflow-y: auto !important; }
  [data-baseweb="tab-list"] { overflow-x: auto !important; flex-wrap: nowrap !important; }
}
</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)
