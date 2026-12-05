"""Emisor de TraceEvents: guarda cada evento en out/trace-<id>.jsonl y lo difunde por SSE.

Los agentes corren en hilos (asyncio.to_thread), por eso emit() es seguro entre hilos y entrega a las colas
del event loop con call_soon_threadsafe. Un mismo id puede emitirse varias veces (corriendo → ok): el
frontend hace upsert por id.
"""
import asyncio
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[3] / "out"
_END = object()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Tracer:
    def __init__(self, run_id: str, loop: asyncio.AbstractEventLoop | None = None):
        self.run_id = run_id
        self.loop = loop
        self.path = OUT_DIR / f"trace-{run_id}.jsonl"
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text("", encoding="utf-8")
        self.nodes: dict[str, dict] = {}  # último estado de cada nodo
        self.log: list[dict] = []  # todas las emisiones, en orden (para replay del stream)
        self.closed = False
        self.end_payload: dict | None = None
        self._subs: list[asyncio.Queue] = []
        self._lock = threading.Lock()
        self._counters: dict[str, int] = {}

    def new_id(self, prefix: str) -> str:
        with self._lock:
            self._counters[prefix] = self._counters.get(prefix, 0) + 1
            return f"{prefix}-{self._counters[prefix]:02d}"

    def emit(self, *, agent: str, kind: str, title: str, parent_id: str | None, status: str = "ok",
             id: str | None = None, model: str | None = None, detail: str | None = None,
             confidence: float | None = None, evidence: list[dict] | None = None,
             human_decision_needed: bool | None = None, metrics: dict | None = None) -> str:
        node_id = id or self.new_id(agent[:4])
        event = {"id": node_id, "parent_id": parent_id, "agent": agent, "kind": kind,
                 "title": title if len(title) <= 80 else title[:79] + "…", "status": status, "ts": now_iso()}
        optional = {"model": model, "detail": detail, "confidence": None if confidence is None else round(confidence, 2),
                    "evidence": evidence, "human_decision_needed": human_decision_needed, "metrics": metrics}
        event.update({k: v for k, v in optional.items() if v is not None})
        self._publish(event)
        return node_id

    def update(self, node_id: str, **changes) -> None:
        """Re-emite un nodo existente con cambios (p. ej. status corriendo → ok, evidence.verified)."""
        with self._lock:
            base = dict(self.nodes[node_id])
        base.update({k: v for k, v in changes.items() if v is not None})
        base["ts"] = now_iso()
        if len(base["title"]) > 80:
            base["title"] = base["title"][:79] + "…"
        self._publish(base)

    def _publish(self, event: dict) -> None:
        with self._lock:
            self.nodes[event["id"]] = event
            self.log.append(event)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
            subs = list(self._subs)
        for q in subs:
            self._deliver(q, ("trace", event))

    def close(self, payload: dict) -> None:
        with self._lock:
            self.closed = True
            self.end_payload = payload
            subs = list(self._subs)
        for q in subs:
            self._deliver(q, ("end", payload))

    def _deliver(self, q: asyncio.Queue, item) -> None:
        if self.loop and self.loop.is_running():
            self.loop.call_soon_threadsafe(q.put_nowait, item)
        else:
            q.put_nowait(item)

    async def stream(self):
        """Generador SSE: reproduce lo ya emitido y luego sigue en vivo hasta 'end'."""
        q: asyncio.Queue = asyncio.Queue()
        with self._lock:
            backlog = list(self.log)
            closed, end_payload = self.closed, self.end_payload
            if not closed:
                self._subs.append(q)
        for event in backlog:
            yield {"event": "trace", "data": json.dumps(event, ensure_ascii=False)}
        if closed:
            yield {"event": "end" if end_payload.get("semaforo") else "error", "data": json.dumps(end_payload, ensure_ascii=False)}
            return
        try:
            while True:
                kind, payload = await q.get()
                if kind == "trace":
                    yield {"event": "trace", "data": json.dumps(payload, ensure_ascii=False)}
                else:
                    yield {"event": "end" if payload.get("semaforo") else "error",
                           "data": json.dumps(payload, ensure_ascii=False)}
                    return
        finally:
            with self._lock:
                if q in self._subs:
                    self._subs.remove(q)

    def nodes_of(self, agent: str) -> list[dict]:
        with self._lock:
            return [n for n in self.nodes.values() if n["agent"] == agent]
