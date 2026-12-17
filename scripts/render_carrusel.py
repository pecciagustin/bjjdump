"""Renderiza los carruseles (PNG 1080x1350) y la portada web (JPG 1200x750) de las piezas aprobadas.

Uso:
    python scripts/render_carrusel.py                # todas las piezas de aprobadas/
    python scripts/render_carrusel.py <id> [<id>...] # solo esas piezas

Salida: salida/carruseles/<id>/NN.png, salida/ig/<id>/NN.jpg y salida/portadas/<id>.jpg
Requiere: pip install playwright && playwright install chromium
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "plantillas" / "carrusel.html"
PLANTILLA_PORTADA = RAIZ / "plantillas" / "portada.html"
APROBADAS = RAIZ / "aprobadas"
SALIDA = RAIZ / "salida" / "carruseles"
SALIDA_PORTADAS = RAIZ / "salida" / "portadas"
SALIDA_IG = RAIZ / "salida" / "ig"  # JPG para la API de Instagram (no acepta PNG)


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
            destino_ig = SALIDA_IG / pieza["id"]
            destino_ig.mkdir(parents=True, exist_ok=True)
            for viejo in destino_ig.glob("*.jpg"):
                viejo.unlink()
            slides = pagina.locator("section.slide")
            for i in range(slides.count()):
                slides.nth(i).screenshot(path=str(destino / f"{i + 1:02d}.png"))
                slides.nth(i).screenshot(path=str(destino_ig / f"{i + 1:02d}.jpg"), type="jpeg", quality=92)
            print(f"{pieza['id']}: {slides.count()} slides")

        # portada web: la primera slide como tarjeta sobre fondo de marca
        SALIDA_PORTADAS.mkdir(parents=True, exist_ok=True)
        portada = navegador.new_page(viewport={"width": 1200, "height": 750})
        portada.goto(PLANTILLA_PORTADA.as_uri())
        for pieza in lista:
            primera = SALIDA / pieza["id"] / "01.png"
            eco = next((s.get("titulo") for s in pieza["carrusel"]["slides"] if s.get("tipo") == "portada"), pieza["titular"])
            portada.evaluate("d => window.dibujar(d)", {"img": primera.as_uri(), "eco": f"{eco} {eco}"})
            portada.evaluate("document.fonts.ready")
            portada.locator(".p").screenshot(path=str(SALIDA_PORTADAS / f"{pieza['id']}.jpg"), type="jpeg", quality=86)
        print(f"{len(lista)} portadas web")
        navegador.close()


if __name__ == "__main__":
    main()
