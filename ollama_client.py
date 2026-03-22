"""
ollama_client.py – Thin wrapper around the Ollama /api/chat REST endpoint.

Sends attacker commands with a per-session conversation history to the
local Ollama instance and returns a realistic fake Linux shell response.
"""

import json
import logging
import requests

from config import OLLAMA_MODEL, OLLAMA_SYSTEM_PROMPT, OLLAMA_URL

logger = logging.getLogger("honeybadger.ollama")

# Per-session message history  {session_id: [{"role": ..., "content": ...}, ...]}
_SESSIONS: dict[int, list[dict]] = {}


def _get_history(session_id: int) -> list[dict]:
    if session_id not in _SESSIONS:
        # Seed with the system message so every session starts in "shell mode"
        _SESSIONS[session_id] = [
            {"role": "system", "content": OLLAMA_SYSTEM_PROMPT}
        ]
    return _SESSIONS[session_id]


def clear_history(session_id: int) -> None:
    """Drop the conversation history when the attacker disconnects."""
    _SESSIONS.pop(session_id, None)


def get_response(session_id: int, command: str) -> str:
    """
    Send *command* to Ollama using the /api/chat endpoint.

    Returns the AI-generated fake terminal output as a plain string.
    Falls back to a generic error string if Ollama is unavailable.
    """
    history = _get_history(session_id)
    history.append({"role": "user", "content": command})

    payload = {
        "model": OLLAMA_MODEL,
        "messages": history,
        "stream": True,
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, stream=True, timeout=180)
        response.raise_for_status()

        full_response: list[str] = []
        for raw_line in response.iter_lines():
            if not raw_line:
                continue
            try:
                chunk = json.loads(raw_line)
            except json.JSONDecodeError:
                continue

            # /api/chat streams: {"message": {"role": "assistant", "content": "..."}, "done": bool}
            content = chunk.get("message", {}).get("content", "")
            if content:
                full_response.append(content)

            if chunk.get("done", False):
                break

        result = "".join(full_response).strip()

        if result:
            # Save the assistant reply so follow-up commands have context
            history.append({"role": "assistant", "content": result})
        else:
            # Empty reply — remove the user message we just added so history stays clean
            history.pop()
            result = f"bash: {command}: command not found"

        return result

    except requests.exceptions.ConnectionError:
        logger.warning("Ollama not reachable – returning fallback response")
        history.pop()
        return f"bash: {command}: command not found"
    except requests.exceptions.Timeout:
        logger.warning("Ollama timed out for command %r (try a simpler model or wait for warm-up)", command)
        history.pop()
        return f"bash: {command}: command not found"
    except Exception as exc:
        logger.error("Unexpected Ollama error: %s", exc)
        history.pop()
        return f"bash: {command}: command not found"
