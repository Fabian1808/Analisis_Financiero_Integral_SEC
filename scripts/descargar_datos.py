#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Descarga los datos del proyecto desde GitHub Releases y reconstruye ``data/``.

Los 5,26 GB de datos (7 trimestres de la SEC + la base DuckDB + data.csv) no se
versionan en Git: viajan como *assets* de un release. Este script los descarga,
verifica y descomprime en la carpeta ``data/`` del proyecto.

Uso
---
    python scripts/descargar_datos.py                 # descarga todo
    python scripts/descargar_datos.py --solo sec-2026q3 data-csv
    python scripts/descargar_datos.py --conservar     # no borra los .zip
    python scripts/descargar_datos.py --force         # vuelve a descargar

Requisitos: solo la biblioteca estándar (Python 3.9+).

Si el repositorio fuese privado, exporta un token con permiso de lectura:

    set GITHUB_TOKEN=ghp_...
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPO = "Fabian1808/Analisis_Financiero_Integral_SEC"
API = f"https://api.github.com/repos/{REPO}/releases"

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
TMP = DATA / "_descargas"

# asset -> archivo que debe existir después de extraer (para verificar)
ESPERADOS = {
    "sec-2025q1": DATA / "2025q1" / "num.txt",
    "sec-2025q2": DATA / "2025q2" / "num.txt",
    "sec-2025q3": DATA / "2025q3" / "num.txt",
    "sec-2025q4": DATA / "2025q4" / "num.txt",
    "sec-2026q1": DATA / "2026q1" / "num.txt",
    "sec-2026q2": DATA / "2026q2" / "num.txt",
    "sec-2026q3": DATA / "2026q3" / "num.txt",
    "edgar-duckdb": DATA / "edgar.duckdb",
    "data-csv": DATA / "data.csv",
}


def humano(n: float) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:,.1f} {unidad}"
        n /= 1024
    return f"{n:,.1f} GB"


def api_get(url: str) -> dict:
    cabeceras = {"User-Agent": "descargar-datos-sec/1.0", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    peticion = urllib.request.Request(url, headers=cabeceras)
    with urllib.request.urlopen(peticion, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def release(tag: str | None) -> dict:
    try:
        return api_get(f"{API}/latest" if not tag else f"{API}/tags/{tag}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            sys.exit(
                "No se encontró el release.\n"
                f"Comprueba que existe en https://github.com/{REPO}/releases\n"
                "y que has escrito bien el tag (--tag v1.0.0)."
            )
        if e.code == 403:
            sys.exit("GitHub ha limitado las peticiones (rate limit). "
                     "Vuelve a intentarlo en unos minutos o exporta GITHUB_TOKEN.")
        raise


def descargar(url: str, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(destino.suffix + ".part")
    cabeceras = {"User-Agent": "descargar-datos-sec/1.0"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"

    peticion = urllib.request.Request(url, headers=cabeceras)
    with urllib.request.urlopen(peticion, timeout=120) as r, open(parcial, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        leido, t0, ultimo = 0, time.time(), 0.0
        while True:
            trozo = r.read(1024 * 1024)
            if not trozo:
                break
            f.write(trozo)
            leido += len(trozo)
            if time.time() - ultimo > 0.5:
                ultimo = time.time()
                pct = 100 * leido / total if total else 0
                vel = leido / max(time.time() - t0, 0.001)
                print(f"\r    {pct:5.1f} %  {humano(leido)} / {humano(total)}  "
                      f"({humano(vel)}/s)   ", end="", flush=True)
    print()
    parcial.replace(destino)


def extraer(zip_path: Path, destino: Path) -> None:
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(destino)


def main() -> None:
    p = argparse.ArgumentParser(description="Descarga los datos del release de GitHub.")
    p.add_argument("--tag", help="tag del release (por defecto, el último)")
    p.add_argument("--solo", nargs="+", metavar="ASSET",
                   help="descargar solo estos assets (p. ej. sec-2026q3)")
    p.add_argument("--conservar", action="store_true", help="no borrar los .zip tras extraer")
    p.add_argument("--force", action="store_true", help="volver a descargar aunque existan")
    args = p.parse_args()

    rel = release(args.tag)
    print(f"Release: {rel.get('tag_name')} — {rel.get('name') or ''}".strip())
    assets = [a for a in rel.get("assets", []) if a["name"].endswith(".zip")]
    if not assets:
        sys.exit("El release no tiene assets .zip.")

    disponibles = {a["name"][:-4] for a in assets}
    pedidos = set(args.solo) if args.solo else disponibles
    desconocidos = pedidos - disponibles
    if desconocidos:
        sys.exit(f"Assets no encontrados: {', '.join(sorted(desconocidos))}\n"
                 f"Disponibles: {', '.join(sorted(disponibles))}")

    DATA.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    fallos: list[str] = []

    for i, a in enumerate(assets, 1):
        nombre = a["name"][:-4]
        if nombre not in pedidos:
            continue
        esperado = ESPERADOS.get(nombre)
        if esperado and esperado.exists() and not args.force:
            print(f"[{i}/{len(assets)}] {nombre}: ya existe ({esperado.relative_to(RAIZ)}), se omite.")
            continue

        destino = TMP / a["name"]
        print(f"[{i}/{len(assets)}] {nombre}: {humano(a['size'])}")
        try:
            if args.force or not destino.exists() or destino.stat().st_size != a["size"]:
                descargar(a["browser_download_url"], destino)
            extraer(destino, DATA)
            if not args.conservar:
                destino.unlink(missing_ok=True)
        except Exception as e:  # noqa: BLE001
            fallos.append(f"{nombre}: {e}")
            print(f"    ERROR: {e}")
            continue

        if esperado and not esperado.exists():
            fallos.append(f"{nombre}: falta {esperado.relative_to(RAIZ)} tras extraer")
            print(f"    AVISO: no aparece {esperado.relative_to(RAIZ)}")
        else:
            print(f"    OK -> {esperado.relative_to(RAIZ) if esperado else 'extraído'}")

    if not args.conservar and TMP.exists() and not any(TMP.iterdir()):
        TMP.rmdir()

    print("\n" + "=" * 62)
    if fallos:
        print("Terminado con incidencias:")
        for f in fallos:
            print("  -", f)
        sys.exit(1)

    print("Datos listos. Siguiente paso:")
    print("  jupyter nbconvert --to notebook --execute --inplace Codigo/python.ipynb")
    print("  (o abre Codigo/python.ipynb y ejecuta todo)")


if __name__ == "__main__":
    main()
