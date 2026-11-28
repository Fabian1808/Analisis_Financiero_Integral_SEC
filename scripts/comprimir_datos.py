#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Empaqueta los datos en los .zip que se publican como assets del release.

GitHub limita cada archivo a 2 GiB, así que se genera un asset por elemento:
los siete trimestres de la SEC, la base DuckDB y ``data.csv``.

Uso
---
    python scripts/comprimir_datos.py
    python scripts/comprimir_datos.py --salida D:\\assets --nivel 9

Los .zip resultantes se suben con ``gh release create`` o desde la web.
"""
from __future__ import annotations

import argparse
import sys
import time
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"


def humano(n: float) -> str:
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:,.1f} {unidad}"
        n /= 1024
    return f"{n:,.1f} GB"


def comprimir(origen: Path, destino: Path, nivel: int) -> tuple[int, int]:
    """Comprime ``origen`` (archivo o carpeta) conservando su nombre en la raíz."""
    archivos = [origen] if origen.is_file() else sorted(p for p in origen.rglob("*") if p.is_file())
    bruto = sum(p.stat().st_size for p in archivos)
    print(f"  {origen.name}: {len(archivos)} archivo(s), {humano(bruto)}")

    t0, escritos, ultimo = time.time(), 0, 0.0
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=nivel) as z:
        for p in archivos:
            z.write(p, arcname=p.relative_to(origen.parent).as_posix())
            escritos += p.stat().st_size
            if time.time() - ultimo > 1.0:
                ultimo = time.time()
                print(f"\r    {100 * escritos / bruto:5.1f} %   ", end="", flush=True)
    print(f"\r    comprimido: {humano(destino.stat().st_size)} "
          f"({100 * destino.stat().st_size / bruto:.1f} % del original, "
          f"{time.time() - t0:,.0f} s)")
    return bruto, destino.stat().st_size


def main() -> None:
    p = argparse.ArgumentParser(description="Genera los .zip de los datos para el release.")
    p.add_argument("--salida", default=str(RAIZ / "release_assets"), help="carpeta de destino")
    p.add_argument("--nivel", type=int, default=6, choices=range(1, 10), help="compresión (1-9)")
    args = p.parse_args()

    if not DATA.is_dir():
        sys.exit(f"No existe {DATA}. Descarga o genera los datos primero.")

    elementos = [(f"sec-{d.name}", d) for d in sorted(DATA.iterdir())
                 if d.is_dir() and d.name[:4].isdigit() and "q" in d.name]
    for suelto in ("edgar.duckdb", "data.csv"):
        if (DATA / suelto).exists():
            elementos.append(({"edgar.duckdb": "edgar-duckdb", "data.csv": "data-csv"}[suelto],
                              DATA / suelto))

    if not elementos:
        sys.exit("No se encontró nada que comprimir en data/.")

    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)

    total_bruto = total_zip = 0
    print(f"Destino: {salida}\n")
    for nombre, origen in elementos:
        destino = salida / f"{nombre}.zip"
        if destino.exists():
            print(f"  {nombre}.zip ya existe, se omite.")
            total_zip += destino.stat().st_size
            continue
        b, z = comprimir(origen, destino, args.nivel)
        total_bruto += b
        total_zip += z

    print("\n" + "=" * 62)
    print(f"Original: {humano(total_bruto)} | Comprimido: {humano(total_zip)}")
    print(f"Assets generados en {salida}")
    print("\nSubida (ejemplo con GitHub CLI):")
    print("  gh release create v1.0.0 release_assets/*.zip --title \"Datos v1.0.0\" \\")
    print("     --notes \"Datos SEC 2025Q1-2026Q3, base DuckDB y data.csv\"")


if __name__ == "__main__":
    main()
