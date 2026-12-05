"""Capturas de la web con Playwright (requiere start.ps1 corriendo). Uso:
    backend/.venv/Scripts/python tests/e2e_capturas.py [ancho alto] [--vivo]
Sin --vivo reproduce el ejemplo guardado de Chosica (no usa Groq ni cupo). Con --vivo hace una consulta real
(La Molina, 120 m², 3 pisos). Guarda PNG en out/capturas/ e imprime errores de consola.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:5190"
OUT = Path(__file__).resolve().parents[1] / "out" / "capturas"


def main(width: int = 1366, height: int = 768, vivo: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    errores: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("PLAYWRIGHT_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": height})
        page.on("console", lambda m: errores.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errores.append(f"[pageerror] {e}"))
        page.goto(URL, wait_until="networkidle")
        analizar = page.get_by_role("button", name="Analizar proyecto")
        box, aviso = analizar.bounding_box(), page.locator(".professional-note").bounding_box()
        limite = aviso["y"] if aviso else height  # el aviso del CIP está fijo abajo y tapa lo que quede debajo
        print("Botón «Analizar proyecto» visible sin bajar:", bool(box and box["y"] + box["height"] <= limite))
        page.screenshot(path=OUT / f"1_consultor_inicio_{width}.png")

        if vivo:
            page.locator("select[name=distrito]").select_option(label="La Molina")
            page.locator("input[name=area_m2]").fill("120")
            page.locator("select[name=pisos]").select_option("3")
            page.locator("input[name=presupuesto_soles]").fill("180000")
            analizar.click()
        else:
            page.get_by_role("button", name="Chosica · 3 pisos").click()
        page.get_by_role("heading", name="Análisis del proyecto").wait_for()
        page.screenshot(path=OUT / f"2_flujo_en_vivo_{width}.png")

        page.get_by_role("heading", name="Resultados de la consulta").wait_for(timeout=180_000)
        page.get_by_role("heading", name="Qué no sabemos").wait_for()
        page.screenshot(path=OUT / f"3_resultado_{width}.png", full_page=True)

        for i, tab in enumerate(("Flujo de análisis", "Evidencias", "Presupuesto"), 4):
            page.get_by_role("tab", name=tab).click()
            page.wait_for_timeout(1200)
            page.screenshot(path=OUT / f"{i}_{tab.split()[0].lower()}_{width}.png", full_page=True)

        page.get_by_role("button", name="Observatorio", exact=True).click()
        page.wait_for_timeout(2500)
        page.screenshot(path=OUT / f"7_observatorio_{width}.png", full_page=True)
        browser.close()
    print("ERRORES/AVISOS DE CONSOLA:", len(errores))
    for e in errores[:30]:
        print(" ", e[:300])


if __name__ == "__main__":
    nums = [int(a) for a in sys.argv[1:] if a.isdigit()]
    main(*nums[:2], vivo="--vivo" in sys.argv)
