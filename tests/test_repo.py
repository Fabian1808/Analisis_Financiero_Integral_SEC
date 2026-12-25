"""Controles de integridad del repositorio SEC (sin descargar los 5.4 GB)."""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NOTEBOOK = RAIZ / "Codigo" / "python.ipynb"
CHECKSUMS = RAIZ / "CHECKSUMS.sha256"


def test_notebook_principal_ejecutado():
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(code) == 42
    assert all(c.get("execution_count") is not None for c in code)
    errores = [
        o for c in code for o in c.get("outputs", [])
        if o.get("output_type") == "error"
    ]
    assert errores == []
    imagenes = [
        o for c in code for o in c.get("outputs", [])
        if "image/png" in o.get("data", {})
    ]
    assert len(imagenes) >= 20


def test_checksums_de_assets_del_release():
    lineas = [
        line.strip() for line in CHECKSUMS.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(lineas) == 9
    nombres = set()
    for linea in lineas:
        m = re.fullmatch(r"([0-9a-f]{64})\s+(.+)", linea)
        assert m, f"formato de checksum inválido: {linea}"
        nombres.add(m.group(2))
    esperados = {
        "data-csv.zip", "edgar-duckdb.zip",
        *(f"sec-{q}.zip" for q in [
            "2025q1", "2025q2", "2025q3", "2025q4",
            "2026q1", "2026q2", "2026q3",
        ]),
    }
    assert nombres == esperados


def test_scripts_sintacticamente_validos():
    scripts = sorted((RAIZ / "scripts").glob("*.py"))
    assert len(scripts) >= 3
    for ruta in scripts:
        ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))


def test_original_archivado_en_legacy():
    assert (RAIZ / "legacy" / "python_original.ipynb").exists()
    assert not (RAIZ / "Codigo" / "python_original.ipynb").exists()


def test_informe_ejecutivo_y_figuras_del_notebook():
    informe = RAIZ / "docs" / "informe_ejecutivo.html"
    html = informe.read_text(encoding="utf-8")
    figuras = re.findall(r'<img\s+[^>]*src="(figuras/[^"]+)"', html)
    assert len(figuras) == 6
    for rel in figuras:
        figura = RAIZ / "docs" / rel
        assert figura.is_file(), f"Falta figura: {rel}"
        assert figura.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f"No es PNG: {rel}"
    assert "Codigo/python.ipynb" in html
    assert "../README.md" in html
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "docs/informe_ejecutivo.html" in readme
