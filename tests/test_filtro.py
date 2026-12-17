"""Tests del filtro de lista negra. Ejecutar: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from filtro import motivos  # noqa: E402


def pieza(seccion="news", sensible="no", cuerpo="Texto neutro.", titular="Titular"):
    return {"seccion": seccion, "sensible": sensible, "titular": titular, "bajada": "", "cuerpo": cuerpo,
            "caption": "", "carrusel": {"slides": []}, "reel": None}


class Filtro(unittest.TestCase):
    def test_pieza_normal_pasa(self):
        self.assertEqual(motivos(pieza(cuerpo="Jaworski ganó el absoluto con un Z-lock.")), [])

    def test_morbo_bloquea(self):
        self.assertTrue(motivos(pieza(cuerpo="Una lesión sangrienta en la final.")))

    def test_muerte_en_humor_bloquea(self):
        self.assertTrue(motivos(pieza(seccion="gym", sensible="muerte")))

    def test_muerte_en_news_sobria_pasa(self):
        p = pieza(sensible="muerte", cuerpo="El equipo comunicó el fallecimiento del profesor y le rindió homenaje.")
        self.assertEqual(motivos(p), [])

    def test_menor_con_nombre_completo_bloquea(self):
        p = pieza(sensible="menores", cuerpo="Juan Pérez, de 12 años, ganó su categoría.")
        self.assertTrue(motivos(p))

    def test_menores_sin_nombre_pasa(self):
        p = pieza(sensible="menores", cuerpo="la federación anunció una nueva categoría para menores de edad.")
        self.assertEqual(motivos(p), [])

    def test_menores_en_humor_bloquea(self):
        self.assertTrue(motivos(pieza(seccion="gym", cuerpo="El niño que sube a rolar con los adultos.")))

    def test_acusacion_en_humor_bloquea(self):
        self.assertTrue(motivos(pieza(seccion="ref", sensible="judicial")))

    def test_acusacion_atribuida_en_news_pasa(self):
        p = pieza(sensible="judicial", cuerpo="Según el comunicado de la federación, el atleta está acusado de...")
        self.assertEqual(motivos(p), [])


if __name__ == "__main__":
    unittest.main()
