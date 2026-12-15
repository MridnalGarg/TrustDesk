# TrustDesk Streamlit UI

This folder contains the modular support-workspace views used by the root
Streamlit entrypoint. Start the API and frontend from the project root using
the root `requirements.txt`:

```powershell
streamlit run streamlit_app.py
```

Set `TRUSTDESK_API_URL` to the FastAPI base URL, or update it in the sidebar.
The default is `http://127.0.0.1:8000`.

All views use the shared `app.frontend_api.APIClient`. Tenant scoping and
authorization remain enforced by the API; the UI holds the JWT in
Streamlit session state and does not persist it to disk.
