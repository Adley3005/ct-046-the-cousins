"""Extrae del PDF oficial de la R.J. 244-2026-INEI los IUPC (base dic-2025=100) del Área 4 (Lima y Callao)
y escribe kb/presupuesto/iupc_lima.csv. Uso (desde backend/): .venv/Scripts/python scripts/extract_iupc.py
"""
import csv
import re
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "kb" / "pdf" / "RJ_244-2026-INEI.pdf"
OUT = ROOT / "kb" / "presupuesto" / "iupc_lima.csv"
URL = "https://cdn.www.gob.pe/uploads/document/file/4308785/4025211-r-j-n-244-2026-inei-indices-mes-de-octubre-2026.pdf"
AREA = 4  # Área 4: Lima y Provincia Constitucional del Callao (Art. 2 de la R.J.)
# Nombres según R.J. 016-2026-INEI (cambio de base a dic-2025)
CODES = {"03": "Acero de construcción corrugado", "04": "Agregado fino", "05": "Agregado grueso",
         "17": "Bloque y ladrillo", "21": "Cemento Portland tipo I", "39": "Índice General de Precios al Consumidor (INEI)",
         "47": "Mano de obra (incluye leyes sociales)"}


def main() -> None:
    text = "\n".join(p.extract_text() or "" for p in PdfReader(PDF).pages)
    block = text[text.find("Cód. 1 2 3"):]
    block = re.sub(r"\n(?=\d{1,3},\d\d)", " ", block)  # une filas partidas en dos líneas
    rows = []
    for code, name in CODES.items():
        m = re.search(rf"(?m)^{code} ((?:(?:\d{{1,3}},\d\d|\(\*\))\s*){{13}})", block)
        if not m:
            raise SystemExit(f"No encontré el código {code} en el PDF")
        values = re.findall(r"\d{1,3},\d\d|\(\*\)", m.group(1))
        rows.append({"codigo": code, "nombre": name, "indice": values[AREA - 1].replace(",", "."),
                     "mes": "2026-10", "base": "dic-2025=100", "area": "Área 4 (Lima y Callao)",
                     "fuente": "R.J. 244-2026-INEI (17-nov-2026)", "url": URL})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r["codigo"], r["nombre"], r["indice"])


if __name__ == "__main__":
    main()
