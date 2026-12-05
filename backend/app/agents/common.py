"""Utilidades compartidas por los agentes."""
import csv
import json
import re
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
KB = ROOT / "kb"
CIP_AVISO = ("Orientación preventiva. No reemplaza a un ingeniero civil colegiado (CIP) ni al estudio de "
             "mecánica de suelos ni a la licencia de edificación. La decisión final es tuya.")


@dataclass
class Caso:
    distrito: str
    area_m2: float
    pisos: int
    sistema: str = "albanileria_confinada"
    presupuesto_soles: float | None = None
    lat: float | None = None
    lon: float | None = None

    def resumen(self) -> str:
        return f"{self.distrito}: lote {self.area_m2:g} m², {self.pisos} pisos, albañilería confinada"


@dataclass
class Uso:
    """Acumula métricas de LLM y tiempo de un agente."""
    start: float = field(default_factory=time.perf_counter)
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    llm_calls: int = 0

    def add(self, result) -> None:
        self.tokens_in += result.tokens_in
        self.tokens_out += result.tokens_out
        self.cost_usd += result.cost_usd
        self.llm_calls += 1

    def as_dict(self) -> dict:
        return {"latency_ms": round((time.perf_counter() - self.start) * 1000), "tokens_in": self.tokens_in,
                "tokens_out": self.tokens_out, "cost_usd": round(self.cost_usd, 6), "llm_calls": self.llm_calls}


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().lower()


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def manifest() -> dict[str, dict]:
    data = json.loads((KB / "normas_manifest.json").read_text(encoding="utf-8"))
    return {m["norma"]: m for m in data}


def parse_json(text: str) -> dict:
    """Extrae el primer objeto JSON de una respuesta de LLM."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


OVERCLAIM_RE = re.compile(r"\b(cumple[ns]?|cumplirá|aprobad[oa]s?|garantiz\w*|segur[oa]s?|sin riesgo|resistirá|a prueba de)\b", re.I)
