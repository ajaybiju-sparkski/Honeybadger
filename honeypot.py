"""
honeypot.py – Paramiko-based SSH Honeypot server.

Listens for inbound SSH connections on SSH_PORT (default 2222), accepts
any username / password, presents an interactive fake shell backed by
Ollama for AI-generated responses, and logs everything to SQLite.

Usage:
    python honeypot.py
"""

import logging
import os
import select
import socket
import threading

import paramiko

import database
import ollama_client
from config import HOST_KEY_PATH, SSH_BANNER, SSH_HOST, SSH_PORT

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("honeybadger.honeypot")

# Mute noisy Paramiko internals
logging.getLogger("paramiko.transport").setLevel(logging.WARNING)

# ── Host key ──────────────────────────────────────────────────────────────────

def _load_or_generate_host_key() -> paramiko.RSAKey:
    if os.path.exists(HOST_KEY_PATH):
        logger.info("Loading existing host key from %s", HOST_KEY_PATH)
        return paramiko.RSAKey(filename=HOST_KEY_PATH)
    logger.info("Generating new RSA host key → %s", HOST_KEY_PATH)
    key = paramiko.RSAKey.generate(2048)
    key.write_private_key_file(HOST_KEY_PATH)
    return key


HOST_KEY = _load_or_generate_host_key()


# ── Paramiko server interface ─────────────────────────────────────────────────

class _HoneypotInterface(paramiko.ServerInterface):
    """Accept any credentials; store them for later logging."""

    def __init__(self):
        self.username: str = ""
        self.password: str = ""
        # Fired when the client sends a shell/exec request
        self.shell_event = threading.Event()

    def check_channel_request(self, kind: str, chanid: int) -> int:
        if kind == "session":
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_auth_none(self, username: str) -> int:
        # Reject 'none' so the client retries with password
        return paramiko.AUTH_FAILED

    def check_auth_password(self, username: str, password: str) -> int:
        logger.info("Auth attempt – user=%r  pass=%r", username, password)
        self.username = username
        self.password = password
        return paramiko.AUTH_SUCCESSFUL

    def check_auth_publickey(self, username: str, key) -> int:  # noqa: ANN001
        self.username = username
        return paramiko.AUTH_SUCCESSFUL

    def get_allowed_auths(self, username: str) -> str:
        return "password,publickey"

    def check_channel_shell_request(self, channel) -> bool:  # noqa: ANN001
        self.shell_event.set()
        return True

    def check_channel_pty_request(
        self, channel, term, width, height, pixelwidth, pixelheight, modes
    ) -> bool:
        return True

    def check_channel_exec_request(self, channel, command: bytes) -> bool:
        self.shell_event.set()
        return True


# ── Session handler ───────────────────────────────────────────────────────────

_PROMPT = b"root@srv-prod-01:~# "


def _handle_client(client_sock: socket.socket, addr: tuple) -> None:
    ip, port = addr
    logger.info("New connection from %s:%s", ip, port)

    transport = paramiko.Transport(client_sock)
    transport.local_version = SSH_BANNER
    transport.add_server_key(HOST_KEY)

    server_iface = _HoneypotInterface()
    try:
        transport.start_server(server=server_iface)
    except paramiko.SSHException as exc:
        logger.warning("SSH negotiation failed with %s: %s", ip, exc)
        return

    # Wait up to 30 s for the client to open a session channel
    channel = transport.accept(30)
    if channel is None:
        logger.warning("No channel opened by %s", ip)
        transport.close()
        return

    # Wait up to 15 s for a shell/exec request on that channel
    if not server_iface.shell_event.wait(15):
        logger.warning("No shell request from %s – closing", ip)
        channel.close()
        transport.close()
        return

    channel.settimeout(None)  # blocking reads

    # Log session to DB
    session_id = database.create_session(
        ip=ip,
        port=port,
        username=server_iface.username,
        password=server_iface.password,
    )
    logger.info(
        "Session #%d – %s logged in as %r", session_id, ip, server_iface.username
    )

    # Welcome banner
    channel.send(
        b"\r\nWelcome to Ubuntu 22.04.4 LTS (GNU/Linux 5.15.0-97-generic x86_64)\r\n\r\n"
        b" * Documentation:  https://help.ubuntu.com\r\n"
        b" * Management:     https://landscape.canonical.com\r\n"
        b" * Support:        https://ubuntu.com/pro\r\n\r\n"
    )
    channel.send(_PROMPT)

    buf = b""
    try:
        while True:
            # Use select so we can detect dead transports without blocking forever
            r, _, _ = select.select([channel], [], [], 5)
            if not r:
                if not transport.is_active():
                    break
                continue

            data = channel.recv(1024)
            if not data:
                break

            # Echo characters back (TTY behaviour)
            for byte in data:
                b = bytes([byte])
                if b in (b"\r", b"\n"):
                    channel.send(b"\r\n")
                    command = buf.decode("utf-8", errors="replace").strip()
                    buf = b""

                    if not command:
                        channel.send(_PROMPT)
                        continue

                    if command.lower() in ("exit", "logout", "quit"):
                        channel.send(b"logout\r\n")
                        raise StopIteration

                    logger.info("Session #%d [%s] CMD: %r", session_id, ip, command)

                    # Get AI response
                    response_text = ollama_client.get_response(session_id, command)
                    response_bytes = (
                        response_text.replace("\n", "\r\n") + "\r\n"
                    ).encode("utf-8", errors="replace")

                    channel.send(response_bytes)
                    database.log_command(session_id, command, response_text)
                    channel.send(_PROMPT)

                elif b == b"\x7f":  # Backspace
                    if buf:
                        buf = buf[:-1]
                        channel.send(b"\x08 \x08")
                elif b == b"\x03":  # Ctrl-C
                    channel.send(b"^C\r\n")
                    buf = b""
                    channel.send(_PROMPT)
                else:
                    buf += b
                    channel.send(b)  # Echo

    except StopIteration:
        pass
    except Exception as exc:
        logger.warning("Session #%d error: %s", session_id, exc)
    finally:
        ollama_client.clear_history(session_id)
        database.close_session(session_id)
        logger.info("Session #%d closed (%s)", session_id, ip)
        try:
            channel.close()
        except Exception:
            pass
        transport.close()


# ── Main server loop ──────────────────────────────────────────────────────────

def main() -> None:
    database.init_db()
    logger.info("Database initialised at %s", __import__("config").DB_PATH)

    # Warm up Ollama so the model is loaded before first attacker connects
    logger.info("Warming up Ollama model (this may take a moment)…")
    try:
        warmup_reply = ollama_client.get_response(-1, "echo ready")
        ollama_client.clear_history(-1)
        logger.info("Ollama ready – warmup response: %r", warmup_reply[:60])
    except Exception as exc:
        logger.warning("Ollama warm-up failed (will retry on first connection): %s", exc)

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((SSH_HOST, SSH_PORT))
    server_sock.listen(100)
    logger.info("🍯 Honeybadger listening on %s:%s", SSH_HOST, SSH_PORT)

    try:
        while True:
            client_sock, addr = server_sock.accept()
            t = threading.Thread(
                target=_handle_client,
                args=(client_sock, addr),
                daemon=True,
            )
            t.start()
    except KeyboardInterrupt:
        logger.info("Shutting down – goodbye!")
    finally:
        server_sock.close()


if __name__ == "__main__":
    main()
