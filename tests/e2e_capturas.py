"""Capturas de la web con Playwright (requiere start.ps1 corriendo). Uso:
    backend/.venv/Scripts/python tests/e2e_capturas.py [ancho alto]
Guarda PNG en out/capturas/ e imprime errores de consola. Hace una consulta real (La Molina, 3 pisos).
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:5190"
OUT = Path(__file__).resolve().parents[1] / "out" / "capturas"


def main(width: int = 1920, height: int = 1080) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    errores: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.on("console", lambda m: errores.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errores.append(f"[pageerror] {e}"))
        page.goto(URL, wait_until="networkidle")
        page.screenshot(path=OUT / f"1_consultor_inicio_{width}.png")

        page.select_option("select", label="La Molina")
        page.get_by_role("button", name="Siguiente").click()
        page.locator("input[type=number]").first.fill("120")
        page.locator("input[type=range]").evaluate(
            "(el) => { const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;"
            " s.call(el, '3'); el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true})); }")
        page.get_by_role("button", name="Siguiente").click()
        page.get_by_role("button", name="Siguiente").click()
        page.get_by_role("button", name="Analizar").click()
        page.wait_for_timeout(6000)
        page.screenshot(path=OUT / f"2_arbol_en_vivo_{width}.png")
        page.get_by_text("Qué no sabemos").first.wait_for(timeout=150_000)
        page.wait_for_timeout(1500)
        page.screenshot(path=OUT / f"3_arbol_completo_{width}.png")
        page.screenshot(path=OUT / f"3b_pagina_completa_{width}.png", full_page=True)

        nodo = page.locator(".react-flow__node").filter(has_text="Riesgo del terreno").first
        if nodo.count():
            page.locator(".react-flow__controls-fitview").click()  # como el presentador: ver todo el árbol
            page.wait_for_timeout(800)
            nodo.click()
            page.wait_for_timeout(800)
            page.screenshot(path=OUT / f"4_panel_evidencia_{width}.png")

        page.get_by_role("button", name="2. Observatorio").click()
        page.wait_for_timeout(2500)
        page.screenshot(path=OUT / f"5_observatorio_{width}.png", full_page=True)
        browser.close()
    print("ERRORES/AVISOS DE CONSOLA:", len(errores))
    for e in errores[:30]:
        print(" ", e[:300])


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:3]))
