import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))


def pytest_configure(config):
    config.addinivalue_line("markers", "integracion: llama a Groq y GEOCATMIN (lento, requiere backend/.env)")
