import runpy
import streamlit as st
from cev.config import ROOT

st.set_page_config(page_title='Community Energy Vault',page_icon='⚡',layout='wide')
view=st.sidebar.radio('View',['Simple demo','Advanced tools'],key='view')
if view=='Advanced tools':
    runpy.run_path(str(ROOT/'app/advanced.py'),run_name='__main__')
else:
    from cev.demo_ui import render
    render()
