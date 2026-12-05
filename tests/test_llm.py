"""Capa LLM: con la cuota agotada no se espera minutos; se usa el tier de respaldo y se registra el modelo real."""
import httpx
import pytest

from app import llm


def _respuesta_429(retry_after: str) -> httpx.HTTPStatusError:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(429, headers={"retry-after": retry_after}, request=req)
    return httpx.HTTPStatusError("429: tokens per day", request=req, response=resp)


def test_cuota_diaria_agotada_usa_respaldo(monkeypatch):
    llamados = []

    def falso(cfg, tier_cfg, *args):
        llamados.append(tier_cfg["model"])
        if tier_cfg["model"] == "openai/gpt-oss-120b":
            raise _respuesta_429("1845")
        return "hola", 10, 5

    monkeypatch.setitem(llm.PROVIDERS, "groq", falso)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setattr(llm.time, "sleep", lambda s: pytest.fail(f"no debe esperar {s}s"))
    r = llm.complete([{"role": "user", "content": "x"}], "fuerte")
    assert llamados == ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]
    assert r.tier == "rapido" and r.trace_metrics()["modelo"] == "openai/gpt-oss-20b"


def test_sin_respaldo_falla_rapido(monkeypatch):
    monkeypatch.setitem(llm.PROVIDERS, "groq", lambda *a: (_ for _ in ()).throw(_respuesta_429("1845")))
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setattr(llm.time, "sleep", lambda s: pytest.fail(f"no debe esperar {s}s"))
    with pytest.raises(llm.LLMError):
        llm.complete([{"role": "user", "content": "x"}], "rapido")
