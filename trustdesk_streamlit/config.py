import os
from dotenv import load_dotenv
load_dotenv()
APP_TITLE = "TrustDesk"
API_BASE_URL = os.getenv("TRUSTDESK_API_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = float(os.getenv("TRUSTDESK_REQUEST_TIMEOUT", "30"))
PAGE_SIZE = 50
