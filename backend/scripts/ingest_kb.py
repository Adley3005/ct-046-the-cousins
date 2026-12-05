"""Ingesta reproducible de normas RNE (PDF oficiales) → kb/normas.sqlite (FTS5), troceado por artículo.

Uso (desde backend/):  .venv/Scripts/python scripts/ingest_kb.py [--download]
Los PDF se guardan en kb/pdf/ (no versionados). El manifiesto kb/normas_manifest.json sí se versiona.
"""
import json
import re
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
PDF_DIR = ROOT / "kb" / "pdf"
DB_PATH = ROOT / "kb" / "normas.sqlite"
MANIFEST = ROOT / "kb" / "normas_manifest.json"
MAX_CHARS = 4000  # artículos más largos se dividen en partes

# modo "articulo": encabezados "Artículo N.- Título"; modo "seccion": "N.M TÍTULO EN MAYÚSCULAS" (E.060)
NORMAS = [
    {
        "norma": "E.030", "titulo": "Diseño Sismorresistente", "archivo": "E030_2026.pdf", "modo": "articulo",
        "version": "2026", "dispositivo": "R.M. 183-2026-VIVIENDA",
        "url": "https://cdn.www.gob.pe/uploads/document/file/9902957/8081915-nt-e-030-diseno-sismorresistente-2026.pdf",
        "url_dispositivo": "https://www.gob.pe/institucion/vivienda/normas-legales/8081915-183-2026-vivienda",
        "verificacion": "PDF oficial (gob.pe) de la R.M. 183-2026-VIVIENDA. La R.M. 217-2026-VIVIENDA (El Peruano, 3-jun-2026) solo modifica la disposición complementaria transitoria (proyectos en curso pueden usar la versión anterior); no cambia el texto técnico. Verificado 2026-12-04.",
    },
    {
        "norma": "E.050", "titulo": "Suelos y Cimentaciones", "archivo": "E050_2018.pdf", "modo": "articulo",
        "version": "2018", "dispositivo": "R.M. 406-2018-VIVIENDA",
        "url": "https://cdn.www.gob.pe/uploads/document/file/2366655/54%20E.050%20SUELOS%20Y%20CIMENTACIONES%20RM%20N%C2%B0%20406-2018-VIVIENDA.pdf",
        "url_dispositivo": "https://www.gob.pe/institucion/vivienda/normas-legales/222983-406-2018-vivienda",
        "verificacion": "Separata especial de El Peruano del 3-dic-2018 (PDF oficial gob.pe). Reemplaza a la versión 2006.",
    },
    {
        "norma": "E.060", "titulo": "Concreto Armado", "archivo": "E060.pdf", "modo": "seccion",
        "version": "2009", "dispositivo": "D.S. 010-2009-VIVIENDA",
        "url": "https://cdn.www.gob.pe/uploads/document/file/2686419/E.060%20Concreto%20Armado%20DS%20N%C2%B0%20010-2009.pdf",
        "url_dispositivo": None,
        "verificacion": "PDF alojado en gob.pe (compendio RNE de municipalidad). Dispositivo tomado del nombre del archivo; no se verificaron modificatorias posteriores.",
    },
    {
        "norma": "E.070", "titulo": "Albañilería", "archivo": "E070.pdf", "modo": "articulo",
        "version": "2006", "dispositivo": "D.S. 011-2006-VIVIENDA",
        "url": "https://cdn.www.gob.pe/uploads/document/file/2366661/56%20E.070%20ALBA%C3%91ILERIA.pdf",
        "url_dispositivo": None,
        "verificacion": "PDF del compendio RNE del MVCS en gob.pe. No se verificaron modificatorias posteriores.",
    },
    {
        "norma": "R.M. 217-2026-VIVIENDA", "titulo": "Proyectos en curso: E.030 aplicable", "archivo": "RM_217-2026-VIVIENDA.pdf",
        "modo": "articulo", "version": "2026-06-03", "dispositivo": "R.M. 217-2026-VIVIENDA",
        "url": "https://cdn.www.gob.pe/uploads/document/file/10091246/8219609-rm-217-2026-vivienda.PDF",
        "url_dispositivo": "https://www.gob.pe/institucion/vivienda/normas-legales/8219609-217-2026-vivienda",
        "verificacion": "PDF oficial gob.pe; publicada en El Peruano el 3-jun-2026. Modifica la Única Disposición Complementaria Transitoria de la R.M. 183-2026-VIVIENDA.",
    },
]

ART_RE = re.compile(r"(?m)^[ \t]*Art[íi]culo\s+(\d+)\s*\.?\s*[-–]?\s*(.*)$")
ANEXO_RE = re.compile(r"(?m)^[ \t]*ANEXO\s+([IVX]+)\b[ \t]*(.*)$")
SEC_RE = re.compile(r"(?m)^[ \t]*(\d{1,2}\.\d{1,2})\s+([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,;()\-]{3,})\s*$")


def clean(text: str) -> str:
    text = re.sub(r"[-]", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def read_pdf(path: Path) -> tuple[str, list[int]]:
    """Texto completo y offsets de inicio de cada página (para ubicar la página de un chunk)."""
    parts, starts, pos = [], [], 0
    for page in PdfReader(path).pages:
        t = clean(page.extract_text() or "") + "\n"
        starts.append(pos)
        parts.append(t)
        pos += len(t)
    return "".join(parts), starts


def page_of(offset: int, starts: list[int]) -> int:
    return max(i for i, s in enumerate(starts) if s <= offset) + 1


def split_units(norma: dict, text: str, starts: list[int]) -> list[dict]:
    regex = ART_RE if norma["modo"] == "articulo" else SEC_RE
    heads = [m for m in regex.finditer(text) if "....." not in m.group(0)]  # descarta líneas del índice
    # los anexos (p. ej. Anexo II de la E.030: zona sísmica por distrito) son unidades propias, no parte del último artículo
    heads += [m for m in ANEXO_RE.finditer(text) if "....." not in m.group(0)]
    heads.sort(key=lambda m: m.start())
    units: dict[str, dict] = {}
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[m.start():end].strip()
        key = ("Anexo " + m.group(1)) if m.re is ANEXO_RE else m.group(1)
        # si el mismo número aparece varias veces (referencias, índice), se queda el bloque más largo
        if key not in units or len(body) > len(units[key]["texto"]):
            units[key] = {"articulo": key, "titulo": m.group(2).strip(" .-–")[:120], "texto": body,
                          "pagina": page_of(m.start(), starts)}
    return list(units.values())


def to_chunks(norma: dict, units: list[dict], retrieved_at: str) -> list[dict]:
    code = re.sub(r"[^A-Za-z0-9]", "", norma["norma"].replace(" ", "")) if norma["norma"].startswith("R.M") else norma["norma"].replace(".", "")
    prefix = "art" if norma["modo"] == "articulo" else "sec"
    chunks = []
    for u in units:
        texto = u["texto"]
        parts = [texto[i:i + MAX_CHARS] for i in range(0, len(texto), MAX_CHARS)] or [texto]
        for n, part in enumerate(parts, 1):
            slug = u["articulo"].replace("Anexo ", "anexo-")
            cid = (f"{code}-{slug}" if slug.startswith("anexo") else f"{code}-{prefix}-{slug}") + (f"-p{n}" if len(parts) > 1 else "")
            chunks.append({
                "chunk_id": cid, "norma": norma["norma"] if norma["norma"].startswith("R.M") else f"RNE {norma['norma']}", "articulo": u["articulo"],
                "titulo": u["titulo"], "texto": part, "pagina": u["pagina"], "url": norma["url"],
                "version": f"{norma['version']} ({norma['dispositivo']})", "retrieved_at": retrieved_at,
            })
    return chunks


def download(norma: dict) -> None:
    dest = PDF_DIR / norma["archivo"]
    if dest.exists():
        return
    req = urllib.request.Request(norma["url"], headers={"User-Agent": "ConstruThonBot/0.1 (hackathon)"})
    with urllib.request.urlopen(req, timeout=90) as r:
        dest.write_bytes(r.read())
    time.sleep(1)


def build(do_download: bool) -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if DB_PATH.exists():
        DB_PATH.unlink()
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
        CREATE TABLE chunks (chunk_id TEXT PRIMARY KEY, norma TEXT, articulo TEXT, titulo TEXT, texto TEXT,
                             pagina INTEGER, url TEXT, version TEXT, retrieved_at TEXT);
        CREATE VIRTUAL TABLE chunks_fts USING fts5(chunk_id UNINDEXED, norma, titulo, texto,
                             tokenize='unicode61 remove_diacritics 2');
        CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
    """)
    manifest = []
    for norma in NORMAS:
        if do_download:
            download(norma)
        path = PDF_DIR / norma["archivo"]
        if not path.exists():
            print(f"FALTA {path} (usa --download)")
            continue
        text, starts = read_pdf(path)
        chunks = to_chunks(norma, split_units(norma, text, starts), now)
        db.executemany("INSERT OR REPLACE INTO chunks VALUES (:chunk_id,:norma,:articulo,:titulo,:texto,:pagina,:url,:version,:retrieved_at)", chunks)
        db.executemany("INSERT INTO chunks_fts VALUES (:chunk_id,:norma,:titulo,:texto)", chunks)
        manifest.append({**{k: v for k, v in norma.items() if k not in ("archivo", "modo")},
                         "n_chunks": len(chunks), "retrieved_at": now})
        print(f"{norma['norma']}: {len(chunks)} chunks")
    db.execute("INSERT INTO meta VALUES ('ultima_actualizacion', ?)", (now,))
    db.commit()
    db.close()
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    build("--download" in sys.argv)
