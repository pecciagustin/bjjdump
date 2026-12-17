"""Filtro de lista negra: última barrera antes de publicar.

Bloquea piezas aprobadas que tengan términos de morbo, humor sobre temas sensibles
o datos que puedan identificar a un menor. No sustituye a la Edición: la respalda.

Uso: python scripts/filtro.py [archivo.json ...]   (por defecto: aprobadas/*.json)
Sale con código 1 si alguna pieza queda bloqueada.
"""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

MORBO = [
    r"sangr(e|iento|ienta)", r"brutal(mente)?", r"escalofriante", r"impactantes? im[aá]genes",
    r"hueso expuesto", r"fractura expuesta", r"lo destroz[oó]", r"carnicer[ií]a", r"no apto para",
]
MENORES = [
    r"\b(1[0-7]|[1-9])\s+años\b",          # una edad menor de 18
    r"\bniñ[oa]s?\b", r"\bmenor(es)? de edad\b", r"\bpeque(ño|ña)s?\b",
    r"\b(categor[ií]a )?(kids|infantil|juvenil|mirim|infanto)\b",
]
NOMBRE_COMPLETO = r"\b[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+ [A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\b"
SECCIONES_HUMOR = {"gym", "ref", "subs"}


def textos(p: dict) -> str:
    partes = [p.get("titular", ""), p.get("bajada", ""), p.get("cuerpo", ""), p.get("caption", "")]
    for s in p.get("carrusel", {}).get("slides", []):
        partes += [str(v) for v in s.values() if isinstance(v, str)]
        partes += [str(x) for x in s.get("items", [])]
    for linea in (p.get("reel") or {}).get("guion", []):
        partes.append(linea)
    return "\n".join(partes)


def motivos(p: dict) -> list[str]:
    t = textos(p)
    bajo = t.lower()
    out = []
    for patron in MORBO:
        if re.search(patron, bajo):
            out.append(f"morbo: '{re.search(patron, bajo).group(0)}'")
    menciona_menores = any(re.search(x, bajo) for x in MENORES) or p.get("sensible") == "menores"
    if menciona_menores:
        if p.get("seccion") in SECCIONES_HUMOR:
            out.append("menores en una sección de humor")
        if p.get("sensible") == "menores" and re.search(NOMBRE_COMPLETO, t):
            out.append("pieza sobre menores con un nombre completo")
    if p.get("sensible") in {"muerte", "menores", "judicial"} and p.get("seccion") in SECCIONES_HUMOR:
        out.append(f"tema sensible ({p['sensible']}) en una sección de humor")
    return out


def main(archivos: list[str]) -> int:
    rutas = [Path(a) for a in archivos] or sorted((RAIZ / "aprobadas").glob("*.json"))
    bloqueadas = 0
    for r in rutas:
        m = motivos(json.loads(r.read_text(encoding="utf-8")))
        if m:
            bloqueadas += 1
            print(f"✗ BLOQUEADA {r.name}: " + "; ".join(m))
    print(f"{len(rutas) - bloqueadas}/{len(rutas)} piezas pasan el filtro")
    return 1 if bloqueadas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
