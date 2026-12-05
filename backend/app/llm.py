"""Capa de LLM independiente del proveedor.

    from app.llm import complete
    r = complete([{"role": "user", "content": "Hola"}], model_tier="medio")
    r.text, r.trace_metrics()   # → {"latency_ms","tokens_in","tokens_out","cost_usd"} para TraceEvent.metrics

Proveedor: LLM_PROVIDER en backend/.env (groq | anthropic). Modelos y precios: llm_models.yaml.
Nunca se registran claves: solo modelo, tokens, latencia y costo.
"""
import json
import logging
import os
import random
import time
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import httpx
import yaml
from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND / ".env")
CALLS_LOG = BACKEND.parent / "out" / "llm_calls.jsonl"

Tier = Literal["rapido", "medio", "fuerte"]
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504}
MAX_WAIT_S = 20  # nunca dejar una consulta esperando minutos por un límite de cuota
log = logging.getLogger("llm")


class LLMError(RuntimeError):
    pass


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    tier: str
    tokens_in: int
    tokens_out: int
    latency_ms: float
    cost_usd: float
    attempts: int

    def trace_metrics(self) -> dict:
        """Formato de TraceEvent.metrics (schemas/trace-event.schema.json)."""
        return {"latency_ms": round(self.latency_ms), "tokens_in": self.tokens_in,
                "tokens_out": self.tokens_out, "cost_usd": round(self.cost_usd, 6),
                "tier": self.tier, "modelo": self.model}  # tier/modelo reales (pueden ser el respaldo)


@lru_cache
def _config() -> dict:
    return yaml.safe_load((Path(__file__).with_name("llm_models.yaml")).read_text(encoding="utf-8"))


def provider_name() -> str:
    return os.getenv("LLM_PROVIDER", "groq").strip().lower()


def _api_key(cfg: dict) -> str:
    key = os.getenv(cfg["api_key_env"])
    if not key:
        raise LLMError(f"Falta {cfg['api_key_env']} en backend/.env")
    return key


def _call_groq(cfg: dict, tier_cfg: dict, messages: list[dict], max_tokens: int, temperature: float,
               timeout: float, json_mode: bool) -> tuple[str, int, int]:
    body = {"model": tier_cfg["model"], "messages": messages, "max_completion_tokens": max_tokens,
            "temperature": temperature}
    if tier_cfg.get("reasoning_effort"):
        body["reasoning_effort"] = tier_cfg["reasoning_effort"]
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    r = httpx.post(f"{cfg['base_url']}/chat/completions", json=body, timeout=timeout,
                   headers={"Authorization": f"Bearer {_api_key(cfg)}"})
    if r.status_code != 200:
        raise httpx.HTTPStatusError(f"{r.status_code}: {r.text[:300]}", request=r.request, response=r)
    data = r.json()
    usage = data.get("usage", {})
    choice = data["choices"][0]
    text = choice["message"].get("content") or ""
    if not text.strip() and choice.get("finish_reason") == "length":
        raise LLMError(f"{tier_cfg['model']} agotó max_tokens={max_tokens} razonando sin responder; sube max_tokens")
    return text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)


def _call_anthropic(cfg: dict, tier_cfg: dict, messages: list[dict], max_tokens: int, temperature: float,
                    timeout: float, json_mode: bool) -> tuple[str, int, int]:
    import anthropic  # opcional: solo si LLM_PROVIDER=anthropic

    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    if json_mode:
        system += "\nResponde solo con JSON válido."
    client = anthropic.Anthropic(api_key=_api_key(cfg), timeout=timeout, max_retries=0)
    resp = client.messages.create(model=tier_cfg["model"], max_tokens=max_tokens, temperature=temperature,
                                  system=system or anthropic.NOT_GIVEN,
                                  messages=[m for m in messages if m["role"] != "system"])
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, resp.usage.input_tokens, resp.usage.output_tokens


PROVIDERS = {"groq": _call_groq, "anthropic": _call_anthropic}


def _retryable(exc: Exception) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRY_STATUS
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    status = getattr(exc, "status_code", None)  # errores del SDK de Anthropic
    return status in RETRY_STATUS or exc.__class__.__name__ in ("APITimeoutError", "APIConnectionError")


def _retry_after(exc: Exception) -> float | None:
    resp = getattr(exc, "response", None)
    try:
        return float(resp.headers.get("retry-after")) if resp is not None else None
    except (TypeError, ValueError):
        return None


def complete(messages: list[dict], model_tier: Tier = "medio", *, max_tokens: int = 2048,
             temperature: float = 0.2, timeout: float = 60.0, retries: int = 3,
             json_mode: bool = False) -> LLMResult:
    """Llama al modelo del tier indicado con reintentos (backoff exponencial + jitter) y mide uso."""
    provider = provider_name()
    if provider not in PROVIDERS:
        raise LLMError(f"LLM_PROVIDER desconocido: {provider}")
    cfg = _config()[provider]
    tier_cfg = cfg["tiers"][model_tier]
    start = time.perf_counter()
    attempt = 0
    while True:
        attempt += 1
        try:
            text, t_in, t_out = PROVIDERS[provider](cfg, tier_cfg, messages, max_tokens, temperature, timeout, json_mode)
            break
        except Exception as exc:
            wait = _retry_after(exc) or min(2 ** (attempt - 1), 8) + random.uniform(0, 0.5)
            fallback = tier_cfg.get("fallback")
            # Cuota agotada (p. ej. límite diario): no se espera minutos; se pasa al tier de respaldo si existe
            if _retryable(exc) and wait > MAX_WAIT_S and fallback and fallback != model_tier:
                log.warning("LLM %s sin cuota (espera %.0fs): uso respaldo %s", tier_cfg["model"], wait, fallback)
                model_tier, tier_cfg = fallback, cfg["tiers"][fallback]
                continue
            if attempt > retries or not _retryable(exc) or wait > MAX_WAIT_S:
                raise LLMError(f"{provider}/{tier_cfg['model']} falló tras {attempt} intento(s): {exc}") from exc
            log.warning("LLM reintento %s en %.1fs: %s", attempt, wait, exc)
            time.sleep(wait)
    latency_ms = (time.perf_counter() - start) * 1000
    cost = (t_in * tier_cfg.get("price_in", 0) + t_out * tier_cfg.get("price_out", 0)) / 1_000_000
    result = LLMResult(text, provider, tier_cfg["model"], model_tier, t_in, t_out, latency_ms, cost, attempt)
    _log_call(result)
    return result


def _log_call(result: LLMResult) -> None:
    """Registro por llamada (sin texto ni claves) para el panel de métricas."""
    try:
        CALLS_LOG.parent.mkdir(exist_ok=True)
        row = {k: v for k, v in asdict(result).items() if k != "text"}
        row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with CALLS_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass
