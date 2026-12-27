import os

MCP_SERVER_NAME = "Twiggy Genie MCP"

MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8001"))

BACKEND_API_URL = os.getenv(
    "TWIGGY_API_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

HTTP_TIMEOUT_SECONDS = float(
    os.getenv("HTTP_TIMEOUT_SECONDS", "15")
)
