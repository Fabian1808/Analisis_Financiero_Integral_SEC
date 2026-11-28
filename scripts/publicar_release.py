#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Crea el release de GitHub y sube los .zip de datos como assets.

Autenticación (elige una):

    set GITHUB_TOKEN=ghp_...          # token con permiso 'repo'
    python scripts/publicar_release.py --tag v1.0.0

    # o reutiliza la credencial que ya usa git (Git Credential Manager)
    python scripts/publicar_release.py --tag v1.0.0 --token-de-git

Los assets se suben por streaming (no se cargan en memoria). Si un asset ya
existe con el mismo tamaño, se omite, de modo que el script es reanudable.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = "Fabian1808/Analisis_Financiero_Integral_SEC"
API = f"https://api.github.com/repos/{REPO}"
UPLOADS = f"https://uploads.github.com/repos/{REPO}"
RAIZ = Path(__file__).resolve().parent.parent


def humano(n: float) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:,.1f} {unidad}"
        n /= 1024
    return f"{n:,.1f} GB"


def token_de_git() -> str:
    """Pide a Git Credential Manager la credencial ya guardada para github.com."""
    entrada = "protocol=https\nhost=github.com\n\n"
    salida = subprocess.run(["git", "credential", "fill"], input=entrada, text=True,
                            capture_output=True, check=True).stdout
    for linea in salida.splitlines():
        if linea.startswith("password="):
            return linea.split("=", 1)[1]
    sys.exit("No se pudo obtener el token desde git credential.")


def api(metodo: str, url: str, token: str, cuerpo: dict | None = None) -> dict:
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, method=metodo, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "publicar-release/1.0",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise ApiError(e.code, e.read().decode(errors="replace")) from e


class ApiError(Exception):
    def __init__(self, codigo: int, detalle: str) -> None:
        super().__init__(f"HTTP {codigo}: {detalle[:400]}")
        self.codigo = codigo
        self.detalle = detalle


def subir(asset: Path, upload_url: str, token: str) -> dict:
    tam = asset.stat().st_size
    url = f"{upload_url}?name={urllib.parse.quote(asset.name)}"
    tipo = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
    print(f"  -> {asset.name} ({humano(tam)})", flush=True)
    t0 = time.time()
    with open(asset, "rb") as f:
        req = urllib.request.Request(url, data=f, method="POST", headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "publicar-release/1.0",
            "Content-Type": tipo,
            "Content-Length": str(tam),
        })
        with urllib.request.urlopen(req, timeout=1800) as r:
            cuerpo = json.loads(r.read().decode())
    print(f"     OK en {time.time() - t0:,.0f} s "
          f"({humano(tam / max(time.time() - t0, 1))}/s)", flush=True)
    return cuerpo


def main() -> None:
    p = argparse.ArgumentParser(description="Publica el release con los datos.")
    p.add_argument("--tag", default="v1.0.0")
    p.add_argument("--titulo", default=None)
    p.add_argument("--notas", default=None)
    p.add_argument("--assets", default=str(RAIZ / "release_assets"))
    p.add_argument("--token-de-git", action="store_true",
                   help="obtener el token de Git Credential Manager")
    p.add_argument("--solo", nargs="+", metavar="ZIP", help="subir solo estos .zip")
    args = p.parse_args()

    token = token_de_git() if args.token_de_git else os.environ.get("GITHUB_TOKEN", "")
    if not token:
        sys.exit("Falta el token: exporta GITHUB_TOKEN o usa --token-de-git.")

    carpeta = Path(args.assets)
    zips = sorted(carpeta.glob("*.zip"))
    if args.solo:
        zips = [z for z in zips if z.stem in set(args.solo)]
    if not zips:
        sys.exit(f"No hay .zip en {carpeta}. Ejecuta antes scripts/comprimir_datos.py.")

    titulo = args.titulo or f"Datos v{args.tag.lstrip('v')}"
    notas = args.notas or (
        "Datos del análisis financiero integral de la SEC.\n\n"
        "- 7 trimestres de *Financial Statement Data Sets* (2025Q1–2026Q3)\n"
        "- Base analítica DuckDB (`edgar.duckdb`)\n"
        "- Dataset de gastos (`data.csv`)\n\n"
        "Descarga automática:\n```\npython scripts/descargar_datos.py\n```"
    )

    # ¿existe ya el release?
    try:
        rel = api("GET", f"{API}/releases/tags/{args.tag}", token)
        print(f"Release {args.tag} ya existe (id {rel['id']}). Se reutiliza.")
    except ApiError as e:
        if e.codigo != 404:
            sys.exit(str(e))
        rel = api("POST", f"{API}/releases", token, {
            "tag_name": args.tag, "name": titulo, "body": notas, "draft": False,
        })
        print(f"Release {args.tag} creado (id {rel['id']}).")

    existentes = {a["name"]: a["size"] for a in rel.get("assets", [])}
    upload_url = rel["upload_url"].split("{")[0]

    subidos = 0
    for z in zips:
        if existentes.get(z.name) == z.stat().st_size:
            print(f"  = {z.name}: ya subido, se omite.")
            continue
        try:
            subir(z, upload_url, token)
            subidos += 1
        except urllib.error.HTTPError as e:
            detalle = e.read().decode(errors="replace")
            if e.code == 422 and "already_exists" in detalle:
                print("     ya existía en el release.")
            else:
                print(f"     ERROR {e.code}: {detalle[:300]}")
                sys.exit(1)

    print("\n" + "=" * 62)
    print(f"Listo: {subidos} asset(s) subidos.")
    print(f"https://github.com/{REPO}/releases/tag/{args.tag}")


if __name__ == "__main__":
    main()
