import streamlit as st

from app.frontend_state import reset_workspace_cache

def clear_auth():
    for key in ("access_token", "user"):
        st.session_state.pop(key, None)
    for key in ("auth_api_url", "current_user"):
        st.session_state.pop(key, None)
    reset_workspace_cache(st.session_state)
