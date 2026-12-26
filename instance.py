# PDF Lite - aligera PDFs.
# Copyright (C) 2026 Miguel González Oreiro
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instancia única: si ya hay una ventana abierta, los PDFs nuevos se le envían a ella.

La instancia principal escucha en 127.0.0.1 (puerto efímero) y publica el puerto y un token
aleatorio en un archivo de su carpeta de configuración; solo quien pueda leerlo puede enviarle
rutas. Lo único que acepta son rutas, que luego se filtran como PDFs existentes.
"""
from __future__ import annotations

import hmac
import json
import os
import queue
import secrets
import socket
import threading
import time

import settings

LOCK_STALE_S = 10
WAIT_S = 6


def _info_path() -> str:
    return os.path.join(settings.config_dir(), "instance.json")


def _lock_path() -> str:
    return os.path.join(settings.config_dir(), "instance.lock")


def send_to_running(paths: list[str]) -> bool:
    """Envía las rutas a la instancia principal. False si no hay ninguna que responda."""
    try:
        with open(_info_path(), encoding="utf-8") as f:
            info = json.load(f)
        with socket.create_connection(("127.0.0.1", int(info["port"])), timeout=1.5) as s:
            s.settimeout(3)
            s.sendall(json.dumps({"token": info["token"], "paths": paths}).encode() + b"\n")
            return s.recv(8).startswith(b"ok")
    except (OSError, ValueError, KeyError):
        return False


def _try_lock() -> bool:
    os.makedirs(settings.config_dir(), exist_ok=True)
    for _ in range(2):
        try:
            os.close(os.open(_lock_path(), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except FileExistsError:
            try:                                      # bloqueo huérfano de una caída anterior
                if time.time() - os.path.getmtime(_lock_path()) > LOCK_STALE_S:
                    os.remove(_lock_path())
                    continue
            except OSError:
                pass
            return False
        except OSError:
            return False
    return False


def _unlock() -> None:
    try:
        os.remove(_lock_path())
    except OSError:
        pass


class Server:
    """Recibe rutas de otras instancias y las deja en `inbox`."""

    def __init__(self):
        self.inbox: queue.Queue = queue.Queue()
        self._token = secrets.token_hex(16)
        self._sock = socket.socket()
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(8)
        self._closed = False

    def start(self) -> None:
        with open(_info_path(), "w", encoding="utf-8") as f:
            json.dump({"port": self._sock.getsockname()[1], "token": self._token,
                       "pid": os.getpid()}, f)
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        while not self._closed:
            try:
                conn, _ = self._sock.accept()
            except OSError:
                return
            with conn:
                try:
                    conn.settimeout(3)
                    data = b""
                    while not data.endswith(b"\n") and len(data) < (1 << 20):
                        chunk = conn.recv(65536)
                        if not chunk:
                            break
                        data += chunk
                    msg = json.loads(data)
                    if hmac.compare_digest(str(msg.get("token", "")), self._token):
                        paths = [p for p in msg.get("paths", []) if isinstance(p, str)]
                        self.inbox.put(paths)
                        conn.sendall(b"ok\n")
                except (OSError, ValueError):
                    pass

    def close(self) -> None:
        self._closed = True
        try:
            self._sock.close()
        except OSError:
            pass
        try:
            with open(_info_path(), encoding="utf-8") as f:
                mine = json.load(f).get("pid") == os.getpid()
            if mine:                       # fuera del with: Windows no borra archivos abiertos
                os.remove(_info_path())
        except (OSError, ValueError):
            pass


def acquire(paths: list[str]) -> tuple[Server | None, bool]:
    """Devuelve (servidor, reenviado).

    - (Server, False): somos la instancia principal.
    - (None, True): ya había una; se le enviaron las rutas y este proceso debe terminar.
    - (None, False): no se pudo coordinar (p. ej. carpeta no escribible); se ejecuta sin más.
    """
    paths = [os.path.abspath(p) for p in paths]
    deadline = time.time() + WAIT_S
    while True:
        if send_to_running(paths):
            return None, True
        if _try_lock():
            break
        if time.time() > deadline:
            return None, False
        time.sleep(0.15)
    try:
        server = Server()
        server.start()
        return server, False
    except OSError:
        return None, False
    finally:
        _unlock()
