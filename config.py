"""
config.py – Centralised configuration for Honeybadger SSH Honeypot.
Edit values here; all modules import from this file.
"""

# ── SSH Server ────────────────────────────────────────────────────────────────
SSH_HOST = "0.0.0.0"        # Listen on all interfaces
SSH_PORT = 2222             # Use a high port to avoid needing root (vs 22)
SSH_BANNER = "SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.6"  # Realistic banner
HOST_KEY_PATH = "host_key.pem"  # Auto-generated RSA key file

# ── Database ──────────────────────────────────────────────────────────────────
DB_PATH = "honeypot.db"

# ── Ollama ────────────────────────────────────────────────────────────────────
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "llama3.2"   # Change to any model you have pulled locally

# Prompt that keeps the model in "Linux shell" mode
OLLAMA_SYSTEM_PROMPT = (
    "You are a realistic Linux terminal. "
    "When the user types a command, respond ONLY with the output that a real "
    "Ubuntu 22.04 server would produce — nothing else. No explanations, no "
    "markdown, no preamble. Keep responses concise (max ~20 lines). "
    "Make the environment look like a generic cloud VPS (hostname: srv-prod-01, "
    "user: root, IP: 10.0.0.5). If the command would change system state, just "
    "pretend it succeeded with a plausible response."
)

# ── Dashboard ─────────────────────────────────────────────────────────────────
DASHBOARD_REFRESH_SECONDS = 3   # How often Streamlit polls for new data
GEOIP_API_URL = "http://ip-api.com/json/{ip}?fields=lat,lon,country,city"
