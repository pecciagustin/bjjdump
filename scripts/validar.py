"""Valida las piezas JSON contra config/pieza.schema.json.

Uso: python scripts/validar.py [carpeta ...]   (por defecto: pendientes aprobadas)
Sale con código 1 si alguna pieza no es válida.
"""
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

RAIZ = Path(__file__).resolve().parent.parent
ESQUEMA = json.loads((RAIZ / "config" / "pieza.schema.json").read_text(encoding="utf-8"))


def errores_de(pieza: dict) -> list[str]:
    v = Draft202012Validator(ESQUEMA)
    errs = [f"{'/'.join(map(str, e.path)) or '(raíz)'}: {e.message}" for e in v.iter_errors(pieza)]
    # reglas que el esquema no expresa
    if pieza.get("seccion") != "gym" and not pieza.get("fuentes"):
        errs.append("fuentes: solo las piezas de humor (gym) pueden ir sin fuentes")
    return errs


def main(carpetas: list[str]) -> int:
    total, malas = 0, 0
    for carpeta in carpetas:
        for archivo in sorted((RAIZ / carpeta).glob("*.json")):
            total += 1
            try:
                pieza = json.loads(archivo.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                print(f"✗ {archivo.relative_to(RAIZ)}: JSON inválido ({e})")
                malas += 1
                continue
            errs = errores_de(pieza)
            if pieza.get("id") != archivo.stem:
                errs.append(f"id: '{pieza.get('id')}' no coincide con el nombre del archivo")
            if errs:
                malas += 1
                print(f"✗ {archivo.relative_to(RAIZ)}")
                for e in errs:
                    print(f"    {e}")
    print(f"{total - malas}/{total} piezas válidas")
    return 1 if malas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["pendientes", "aprobadas"]))
