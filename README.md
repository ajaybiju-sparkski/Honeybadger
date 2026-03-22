# 🍯 Honeybadger — SSH Honeypot

> A Python-based SSH honeypot that captures attacker sessions, generates AI-powered fake terminal responses via **Ollama**, and displays everything on a live **Streamlit** dashboard.

---

## Architecture

```
Attacker  ──SSH:2222──►  honeypot.py  ──►  database.py (SQLite)
                              │
                              └──►  ollama_client.py  ──►  Ollama API
                                                               │
                                              dashboard.py ◄──┘
```

## File Overview

| File | Purpose |
|---|---|
| `config.py` | Centralised settings (port, model, DB path, …) |
| `database.py` | SQLite schema & read/write helpers |
| `ollama_client.py` | Ollama REST API wrapper |
| `honeypot.py` | Paramiko SSH server (main honeypot) |
| `dashboard.py` | Streamlit real-time dashboard |

---

## Prerequisites

| Requirement | Notes |
|---|---|
| Python ≥ 3.10 | Tested on 3.11+ |
| [Ollama](https://ollama.com) | Must be running locally (`ollama serve`) |
| A pulled Ollama model | Default: `llama3.2` — change in `config.py` |

---

## Quick Start

### 1 — Install dependencies

```bash
cd /path/to/Honeybadger
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2 — Pull the Ollama model

```bash
ollama pull llama3.2
# or any other model, then update OLLAMA_MODEL in config.py
```

### 3 — Start the honeypot

```bash
bash run_honeypot.sh
# or: python honeypot.py
```

> The honeypot listens on **port 2222** by default (no root required).  
> To use port 22 you need `sudo` or set the capability:  
> `sudo setcap 'cap_net_bind_service=+ep' $(which python3)`

### 4 — Start the dashboard (new terminal)

```bash
bash run_dashboard.sh
# or: streamlit run dashboard.py
```

Open **http://localhost:8501** in your browser.

### 5 — Test it

```bash
ssh -p 2222 -o StrictHostKeyChecking=no root@localhost
```

Type any commands (e.g. `ls`, `whoami`, `cat /etc/passwd`). Watch them appear live in the dashboard.

---

## Configuration (`config.py`)

```python
SSH_PORT = 2222              # Honeypot listening port
OLLAMA_MODEL = "llama3.2"    # Ollama model to use
DB_PATH = "honeypot.db"      # SQLite database file
DASHBOARD_REFRESH_SECONDS = 3
```

---

## Dashboard Tabs

| Tab | Content |
|---|---|
| 🖥 Sessions | All inbound SSH connections with IP, credentials, timestamps |
| 💬 Commands | Every command typed + AI-generated response |
| 🗺 Attacker Map | World map of attacker IPs (geo-located via ip-api.com) |

---

## Security Notice

> **⚠️ Deploy responsibly.**  This tool is intended for research / lab environments. Do **not** expose port 2222 on a production machine without understanding the risks. The honeypot accepts any login — that is intentional.
