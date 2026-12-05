"""Capturas de la web con Playwright (requiere start.ps1 corriendo). Uso:
    backend/.venv/Scripts/python tests/e2e_capturas.py [ancho alto]
Guarda PNG en out/capturas/ e imprime errores de consola. Hace una consulta real (La Molina, 3 pisos).
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:5190"
OUT = Path(__file__).resolve().parents[1] / "out" / "capturas"


def main(width: int = 1920, height: int = 1080) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    errores: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("PLAYWRIGHT_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": height})
        page.on("console", lambda m: errores.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errores.append(f"[pageerror] {e}"))
        page.goto(URL, wait_until="networkidle")
        page.screenshot(path=OUT / f"1_consultor_inicio_{width}.png")

        page.get_by_label("Distrito", exact=True).select_option(label="La Molina")
        page.get_by_role("button", name="Siguiente").click()
        page.locator("input[type=number]").first.fill("120")
        page.locator("input[type=range]").evaluate(
            "(el) => { const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;"
            " s.call(el, '3'); el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true})); }")
        page.get_by_role("button", name="Siguiente").click()
        page.get_by_role("button", name="Siguiente").click()
        page.get_by_role("button", name="Analizar").click()
        page.get_by_role("heading", name="Análisis del proyecto").wait_for()
        page.get_by_role("button", name="Orquestador").wait_for()
        page.screenshot(path=OUT / f"2_flujo_en_vivo_{width}.png")

        page.get_by_role("heading", name="Resultados de la consulta").wait_for(timeout=150_000)
        page.get_by_role("heading", name="Qué no sabemos").wait_for()
        page.screenshot(path=OUT / f"3_resultado_{width}.png", full_page=True)

        page.get_by_role("tab", name="Flujo de análisis").click()
        page.get_by_role("button", name="Suelos").click()
        nodo = page.locator(".react-flow__node[aria-label]").filter(has_text="Riesgo del terreno")
        nodo.first.click()
        page.get_by_role("complementary", name="Inspector de operaciones").wait_for()
        page.screenshot(path=OUT / f"4_panel_evidencia_{width}.png", full_page=True)

        page.get_by_role("button", name="Observatorio", exact=True).click()
        page.get_by_role("heading", name="Noticias y eventos").wait_for()
        page.screenshot(path=OUT / f"5_observatorio_{width}.png", full_page=True)
        browser.close()
    print("ERRORES/AVISOS DE CONSOLA:", len(errores))
    for e in errores[:30]:
        print(" ", e[:300])


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:3]))
