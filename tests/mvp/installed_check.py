"""Offline smoke test for a wheel installed into a fresh virtual environment.

Run this script with the wheel's interpreter in isolated mode. Use only the HTTP cache of
a recent real preparation. The reader and all writes use a throwaway independent profile.
"""

from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from html import unescape
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

import anime_project
from anime_project.release import home


def command(root, *args):
    return {
        "args": [sys.executable, "-I", "-X", "utf8", "-u", "-m", "anime_project", *args],
        "cwd": root,
        "encoding": "utf-8",
        "env": {
            **{
                k: v
                for k, v in os.environ.items()
                if k.upper()
                not in (
                    "HTTP_PROXY",
                    "HTTPS_PROXY",
                    "ALL_PROXY",
                    "NO_PROXY",
                    "ANNICT_TOKEN",
                    "ANIME_POC_CONTACT",
                )
            },
            "ANIME_POC_DATA_DIR": str(root),
            "HTTP_PROXY": "http://127.0.0.1:1",
            "HTTPS_PROXY": "http://127.0.0.1:1",
            "NO_PROXY": "127.0.0.1",
        },
    }


@contextmanager
def running(root):
    with socket.socket() as address:
        address.bind(("127.0.0.1", 0))
        port = address.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    config = command(root, "serve", "--port", str(port))
    # The process owns only this temporary test server, never a user's running instance.
    with subprocess.Popen(**config, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
        try:
            with httpx.Client(base_url=base, trust_env=False, timeout=5) as client:
                deadline = time.monotonic() + 90
                while process.poll() is None and time.monotonic() < deadline:
                    try:
                        response = client.get("/")
                        response.raise_for_status()
                        break
                    except httpx.ConnectError:
                        time.sleep(0.15)
                else:
                    raise RuntimeError("No arrancó la instalación de prueba en 90 s")
                yield client
        finally:
            if process.poll() is None:
                process.terminate()
            output, _ = process.communicate(timeout=10)
            print(output.strip())
            assert base in output
            assert "solicitudes de red" not in output or " 0 solicitudes de red" in output


def post_action(client, html, action):
    form = re.search(r'<form method="post" action="([^"]+)"[^>]*>(.*?)</form>', html, re.DOTALL)
    assert form and f'value="{action}"' in form[2]
    fields = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', form[2]))
    result = client.post(
        unescape(form[1]),
        data={**fields, "action": action},
        headers={"Origin": str(client.base_url).rstrip("/")},
    )
    assert result.status_code == 303


def post_file(client):
    """Import an invented list. What nobody can identify must survive the restart."""
    headers = {"Origin": str(client.base_url).rstrip("/")}
    rows = "".join(
        f"<anime><series_animedb_id>{999000 + n}</series_animedb_id><series_title>An invented work {n}</series_title>"
        "<my_status>Watching</my_status></anime>"
        for n in range(400)
    )
    token = re.search(r'name="csrf" value="([^"]+)"', client.get("/import").text)[1]
    content = gzip.compress(f"<myanimelist>{rows}</myanimelist>".encode(), 0)
    assert len(content) > 50_000, "larger than the limit of the other forms"
    file = {"file": ("animelist.xml.gz", content)}
    sent = client.post("/import", data={"csrf": token}, files=file, headers=headers, follow_redirects=True)
    assert "Todavía no se ha guardado nada" in sent.text
    draft = re.search(r'name="token" value="([^"]+)"', sent.text)[1]
    fields = {"csrf": token, "token": draft, "policy": "keep", "action": "confirm"}
    done = client.post("/import/confirm", data=fields, headers=headers, follow_redirects=True)
    assert "400 por identificar" in done.text


def main():
    assert sys.flags.isolated and Path(anime_project.__file__).resolve().is_relative_to(
        Path(sys.prefix).resolve()
    )
    print("Paquete instalado", version("anime-data-poc"), sys.version.split()[0])
    cache = home() / "cache" / "wikidata"
    assert cache.is_dir(), "Primero ejecuta una preparación real con conexión"
    with TemporaryDirectory(prefix="anime-wheel-") as tmp:
        root = Path(tmp)
        shutil.copytree(cache, root / "mvp" / "cache" / "wikidata")
        with running(root) as client:
            assert "Busca un anime" in client.get("/").text
            assert (
                client.get("/static/app.css").status_code == client.get("/static/app.js").status_code == 200
            )
            assert "Aún no guardaste" in client.get("/list").text
            post_action(client, client.get("/?kind=season").text, "plan")
            assert "Guardado en Por ver" in client.get("/list").text
            post_file(client)
        before = subprocess.run(**command(root, "audit"), capture_output=True, timeout=60, check=True)
        checked = json.loads(before.stdout)
        assert checked["passes_local_checks"]
        rebuilt = subprocess.run(
            **command(root, "prepare", "--offline"), capture_output=True, timeout=90, check=True
        )
        assert json.loads(rebuilt.stdout)["fingerprint"] == checked["fingerprint"]
        with running(root) as client:
            html = client.get("/list").text
            assert "status planned" in html
            post_action(client, html, "advance")
            assert "1 ep." in client.get("/list").text or "1 /" in client.get("/list").text
            assert "An invented work" in client.get("/import/pending").text
            mine = client.get("/export").json()
            assert len(mine["entries"]) == 1 and len(mine["unresolved"]) == 400
        print(
            f"Reinicio, reconstrucción y progreso correctos. {checked['visible']} fichas. {checked['fingerprint']}"
        )


if __name__ == "__main__":
    main()
