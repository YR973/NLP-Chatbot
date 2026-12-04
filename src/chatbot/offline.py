"""Offline guard (Rule 1). Blocks non-loopback connections made through `socket.socket.connect` and DNS lookups through
`socket.getaddrinfo` in this Python process, and tells Hugging Face libraries to use local files only.

Limits: `connect_ex`, UDP `sendto`, subprocesses and native code that opens sockets itself are not intercepted.
It is supporting evidence only; the team must still do one real run with Wi-Fi switched off before M3 (see README)."""
from __future__ import annotations

import os
import socket

_LOOPBACK = ("127.", "::1", "localhost")
_installed = False
# Every refused address or host name, for reporting.
blocked_attempts: list[str] = []


def _is_local(host) -> bool:
    """True for loopback hosts (127.*, ::1, localhost*), the empty string and 0.0.0.0."""
    h = str(host)
    return h.startswith(_LOOPBACK) or h in ("", "0.0.0.0")


def install() -> None:
    """
    Patch the socket functions and set the offline environment variables. Safe to call twice; there is no undo.

    Call it before importing the model libraries, because they read these variables at import time.
    """
    global _installed
    if _installed:
        return
    for var in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[var] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["ANONYMIZED_TELEMETRY"] = "False"
    real_connect, real_gai = socket.socket.connect, socket.getaddrinfo

    def guarded_connect(self, address, *a, **k):
        """Refuse non-loopback addresses (Unix sockets pass); otherwise call the real connect."""
        host = address[0] if isinstance(address, tuple) else address
        if self.family != getattr(socket, "AF_UNIX", -1) and not _is_local(host):
            blocked_attempts.append(str(address))
            raise OSError(f"offline guard: blocked connection to {address}")
        return real_connect(self, address, *a, **k)

    def guarded_gai(host, *a, **k):
        """Refuse DNS lookups of non-local hosts; otherwise call the real getaddrinfo."""
        if host is not None and not _is_local(host):
            blocked_attempts.append(str(host))
            raise socket.gaierror(f"offline guard: blocked DNS lookup for {host}")
        return real_gai(host, *a, **k)

    socket.socket.connect = guarded_connect
    socket.getaddrinfo = guarded_gai
    _installed = True


def network_is_off(host="8.8.8.8", port=53, timeout=2.0) -> bool:
    """True if a real outside connection fails (use with the Wi-Fi switched off; with the guard installed it is always True)."""
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return False
    except OSError:
        return True
