"""Renderiza los carruseles de las piezas aprobadas a PNG (1080x1350).

Uso:
    python scripts/render_carrusel.py                # todas las piezas de aprobadas/
    python scripts/render_carrusel.py <id> [<id>...] # solo esas piezas

Salida: salida/carruseles/<id>/01.png, 02.png, ...
Requiere: pip install playwright && playwright install chromium
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "carrusel.html"
APROBADAS = RAIZ / "aprobadas"
SALIDA = RAIZ / "salida" / "carruseles"


def piezas(ids):
    archivos = sorted(APROBADAS.glob("*.json"))
    if ids:
        archivos = [a for a in archivos if a.stem in ids]
    return [json.loads(a.read_text(encoding="utf-8")) for a in archivos]


def main():
    lista = piezas(sys.argv[1:])
    if not lista:
        print("No hay piezas para renderizar.")
        return
    with sync_playwright() as p:
        navegador = p.chromium.launch()
        pagina = navegador.new_page(viewport={"width": 1080, "height": 1350})
        pagina.goto(PLANTILLA.as_uri())
        for pieza in lista:
            pagina.evaluate("p => window.dibujar(p)", pieza)
            pagina.evaluate("document.fonts.ready")
            destino = SALIDA / pieza["id"]
            destino.mkdir(parents=True, exist_ok=True)
            for viejo in destino.glob("*.png"):
                viejo.unlink()
            slides = pagina.locator("section.slide")
            for i in range(slides.count()):
                slides.nth(i).screenshot(path=str(destino / f"{i + 1:02d}.png"))
            print(f"{pieza['id']}: {slides.count()} slides")
        navegador.close()


if __name__ == "__main__":
    main()
