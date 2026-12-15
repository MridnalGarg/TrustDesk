import streamlit as st

from app.frontend_api import APIError
from trustdesk_streamlit.utils.session import clear_auth


def show_error(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except APIError as error:
        if error.status_code == 401:
            clear_auth()
            st.warning("Your session expired. Sign in again to continue.")
            st.rerun()
        st.error(str(error))
        st.stop()

def records_table(records, columns=None):
    if not records:
        st.info("No records found.")
        return
    import pandas as pd
    df = pd.DataFrame(records)
    if columns:
        keep = [c for c in columns if c in df.columns]
        df = df[keep]
    st.dataframe(df, hide_index=True, alt="Records returned by the TrustDesk API")

def human_time(value):
    return str(value or "—").replace("T", " ").replace("Z", " UTC")
