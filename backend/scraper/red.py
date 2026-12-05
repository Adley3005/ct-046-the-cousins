"""Cliente HTTP cortés para el scraper.

- User-Agent de bot identificable (no se hace pasar por un navegador).
- robots.txt leído una vez por dominio con ese mismo cliente y en caché. 404 → todo permitido;
  401/403 → nada permitido; error de red → el dominio se trata como no disponible en esta corrida.
- Pausa mínima entre pedidos al mismo dominio (1 s por defecto; respeta Crawl-delay si es mayor).
- Reintentos con espera creciente ante 429/5xx/timeouts; respeta Retry-After (con tope).
"""
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "Mozilla/5.0 (compatible; ConstruThonBot/0.2; +https://github.com/Janiopi/AECODE-Hackathon)"
ROBOTS_AGENT = "ConstruThonBot"
REINTENTAR = {408, 429, 500, 502, 503, 504}


class Bloqueado(Exception):
    """robots.txt no permite la URL, o no se pudo leer robots.txt."""


class Cliente:
    def __init__(self, transport: httpx.BaseTransport | None = None, pausa_s: float = 1.0, timeout_s: float = 15.0,
                 reintentos: int = 2, espera_max_s: float = 20.0, dormir=time.sleep):
        self.http = httpx.Client(headers={"User-Agent": USER_AGENT, "Accept-Language": "es-PE,es;q=0.9"},
                                 timeout=timeout_s, follow_redirects=True, transport=transport)
        self.pausa_s, self.reintentos, self.espera_max_s, self._dormir = pausa_s, reintentos, espera_max_s, dormir
        self._robots: dict[str, RobotFileParser | Exception] = {}
        self._ultimo: dict[str, float] = {}
        self.pedidos = 0

    def close(self) -> None:
        self.http.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # --- cortesía -------------------------------------------------------------------------------------------
    def _esperar_turno(self, dominio: str, pausa: float) -> None:
        falta = self._ultimo.get(dominio, 0.0) + pausa - time.monotonic()
        if falta > 0:
            self._dormir(falta)
        self._ultimo[dominio] = time.monotonic()

    def _robots_de(self, dominio_url: str) -> RobotFileParser:
        if dominio_url not in self._robots:
            rp = RobotFileParser()
            try:
                self._esperar_turno(urlparse(dominio_url).netloc, self.pausa_s)
                self.pedidos += 1
                r = self.http.get(f"{dominio_url}/robots.txt")
                if r.status_code in (401, 403):
                    rp.disallow_all = True
                elif r.status_code >= 400:
                    rp.allow_all = True
                else:
                    rp.parse(r.text.splitlines())
                self._robots[dominio_url] = rp
            except httpx.HTTPError as e:
                self._robots[dominio_url] = e
        rp = self._robots[dominio_url]
        if isinstance(rp, Exception):
            raise Bloqueado(f"robots.txt no disponible en {dominio_url}: {rp}")
        return rp

    def permitido(self, url: str) -> bool:
        p = urlparse(url)
        return self._robots_de(f"{p.scheme}://{p.netloc}").can_fetch(ROBOTS_AGENT, url)

    # --- pedidos --------------------------------------------------------------------------------------------
    def get(self, url: str) -> httpx.Response:
        """GET respetando robots.txt, pausa por dominio y reintentos. Lanza Bloqueado o httpx.HTTPError."""
        p = urlparse(url)
        rp = self._robots_de(f"{p.scheme}://{p.netloc}")
        if not rp.can_fetch(ROBOTS_AGENT, url):
            raise Bloqueado(f"robots.txt no permite {url}")
        pausa = max(self.pausa_s, float(rp.crawl_delay(ROBOTS_AGENT) or 0))
        intento = 0
        while True:
            self._esperar_turno(p.netloc, pausa)
            self.pedidos += 1
            try:
                r = self.http.get(url)
                if r.status_code not in REINTENTAR or intento >= self.reintentos:
                    r.raise_for_status()
                    return r
                espera = _retry_after(r) or 2 ** intento
            except (httpx.TimeoutException, httpx.TransportError):
                if intento >= self.reintentos:
                    raise
                espera = 2 ** intento
            if espera > self.espera_max_s:  # no se bloquea la corrida esperando minutos
                raise httpx.HTTPError(f"{url}: el servidor pide esperar {espera:.0f} s")
            self._dormir(espera)
            intento += 1


def _retry_after(r: httpx.Response) -> float | None:
    try:
        return float(r.headers.get("Retry-After", ""))
    except ValueError:
        return None
