"""HTTPS-only approval for the public DYE Controller release.

The HTTP radio process only receives non-sensitive controls. The credential
is delivered to the fixed, unprivileged authenticator on its stdin.
"""
from collections import deque
import http.client
import json
import os
import re
import socket
import struct
import secrets
import ssl
import subprocess
import threading
import time

from ic7300_updates import WEB_HELPER, web_authorization_available
from ic7300_update_page import page

tickets = {}
attempts = deque()
lock = threading.Lock()


def controller(action="", **fields):
    # No redirects, proxies, caller-supplied URLs or forwarded headers.
    conn = http.client.HTTPConnection("127.0.0.1", 8080, timeout=4)
    try:
        if action:
            body = json.dumps(dict(action=action, **fields))
            conn.request("POST", "/updates.json", body, {"Content-Type": "application/json"})
        else:
            conn.request("GET", "/updates.json")
        response = conn.getresponse()
        return response.status, json.loads(response.read(65536))
    finally:
        conn.close()


def target(status):
    if (not status.get("connected") or not status.get("available") or status.get("busy")
            or not status.get("staged") or not status.get("webAuthorizationAvailable")):
        return None
    return dict(current=status["current"], version=status["latest"], sha256=status["sha256"])


def _socket_path(job):
    if not isinstance(job, str) or not re.fullmatch("[a-f0-9]{32}", job):
        raise ValueError("Invalid job")
    # Abstract Linux socket: no file, no reliance on directory permissions.
    return "\0ic7300-update-" + job


def _same_user(connection):
    # Both processes run as ic7300. A caller from another local account
    # cannot receive credentials, even if it learns the socket name.
    _, uid, _ = struct.unpack("3i", connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED,
                                                          struct.calcsize("3i")))
    return uid == os.geteuid() and uid != 0


def _run_helper(password, approved, job):
    return subprocess.run([WEB_HELPER, "--web", approved["version"], approved["sha256"], job],
                          input=password, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          timeout=35).returncode


def open_approval(approved, job):
    """Called by the radio service only after an RX-checked reservation.

    Allow one same-uid peer to supply stdin for this job only. No shell,
    command or update metadata crosses the socket. The restricted HTTPS
    service keeps NoNewPrivileges and does not need to launch sudo.
    """
    pathname = _socket_path(job)
    receiver = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    receiver.settimeout(12)
    try:
        receiver.bind(pathname)
        receiver.listen(1)
    except OSError:
        receiver.close()
        raise

    def serve():
        try:
            with receiver:
                connection, _ = receiver.accept()
            with connection:
                connection.settimeout(5)
                if not _same_user(connection):
                    return
                with connection.makefile("rb") as stream:
                    password = stream.read(513)
                if not 0 < len(password) <= 512:
                    return
                code = _run_helper(password, approved, job)
                connection.sendall(bytes([code if code in (0, 3) else 4]))
        except (OSError, subprocess.SubprocessError):
            pass

    threading.Thread(target=serve, name="update-approval", daemon=True).start()


def authenticate(password, approved, job):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(38)
        connection.connect(_socket_path(job))
        if not _same_user(connection):
            return 4
        connection.sendall(password)
        connection.shutdown(socket.SHUT_WR)
        result = connection.recv(1)
        return result[0] if result else 4


def operate(data, peer):
    action = data.get("action")
    if set(data) == {"action"} and action in ("check", "download", "authorize", "cancel-authorization"):
        return controller(action)
    if action not in ("prepare", "install") or not web_authorization_available():
        return 400, {"error": "unavailable"}
    code, status = controller()
    approved = target(status)
    if code != 200 or not approved:
        return 409, {"error": "stale"}
    if not status.get("rxReady"):
        return 409, {"error": "rx"}
    now = time.monotonic()
    with lock:
        while attempts and attempts[0] <= now - 60:
            attempts.popleft()
        if len(attempts) >= 3:
            return 429, {"error": "limit"}
        if action == "prepare":
            if data != dict(action="prepare", **approved):
                return 409, {"error": "stale"}
            for key, entry in list(tickets.items()):
                if entry[0] <= now or entry[1] == peer:
                    del tickets[key]
            if len(tickets) >= 64:
                return 429, {"error": "limit"}
            token, job = secrets.token_urlsafe(32), secrets.token_hex(16)
            tickets[token] = (now + 180, peer, approved, job)
            return 200, dict(ticket=token, job=job, **approved)
        if set(data) != {"action", "ticket", "password"} or not isinstance(data["ticket"], str):
            return 400, {"error": "invalid"}
        entry = tickets.pop(data["ticket"], None)
        if not entry or entry[0] <= now or entry[1] != peer or entry[2] != approved:
            return 409, {"error": "stale"}
        password = data.pop("password")
        if (not isinstance(password, str) or not 1 <= len(password.encode()) <= 512
                or any(c in password for c in "\x00\r\n")):
            return 400, {"error": "invalid"}
        job = entry[3]
        attempts.append(now)
    # Reserve the exact version and SHA while checking PAM. The reservation
    # expires on its own if this service is stopped or loses its connection.
    code, _ = controller("reserve-web", job=job, **approved)
    if code != 202:
        return 409, {"error": "stale"}
    try:
        result = authenticate(password.encode(), approved, job)
    except OSError:
        result = 4
    if result:
        controller("release-web", job=job)
        return 403, {"error": "denied" if result == 3 else "unavailable"}
    return 202, {"job": job}


def handle(handler, origins, language):
    nonce = secrets.token_urlsafe(20)

    def send(code, data):
        is_html = isinstance(data, str)
        payload = (data if is_html else json.dumps(data)).encode()
        handler.send_response(code)
        handler.send_header("Content-Type", ("text/html" if is_html else "application/json") + "; charset=utf-8")
        handler.send_header("Content-Length", str(len(payload)))
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("Referrer-Policy", "no-referrer")
        handler.send_header("X-Content-Type-Options", "nosniff")
        handler.send_header("X-Frame-Options", "DENY")
        handler.send_header("Content-Security-Policy", "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
                            "form-action 'none'; connect-src 'self'; style-src 'nonce-" + nonce +
                            "'; script-src 'nonce-" + nonce + "'")
        handler.end_headers()
        handler.wfile.write(payload)

    host = "https://" + handler.headers.get("Host", "").lower()
    if not isinstance(handler.connection, ssl.SSLSocket) or host not in origins:
        return send(403, {"error": "origin"})
    try:
        if handler.command == "GET":
            if handler.path == "/updates":
                return send(200, page(language, nonce))
            if handler.path == "/updates.json":
                return send(*controller())
        elif handler.command == "POST" and handler.path == "/updates.json":
            if (handler.headers.get("Origin", "").lower() != host or handler.headers.get("X-DYE-Update") != "1"
                    or handler.headers.get_content_type() != "application/json" or "Transfer-Encoding" in handler.headers
                    or len(handler.headers.get_all("Content-Length", [])) != 1):
                return send(403, {"error": "origin"})
            size = int(handler.headers["Content-Length"])
            if 0 < size <= 4096:
                handler.connection.settimeout(8)
                data = json.loads(handler.rfile.read(size))
                if isinstance(data, dict):
                    return send(*operate(data, (handler.client_address[0], host)))
    except (ValueError, KeyError, TypeError, RecursionError):
        pass
    except (OSError, http.client.HTTPException, subprocess.SubprocessError):
        return send(503, {"error": "offline"})
    return send(400, {"error": "invalid"})
