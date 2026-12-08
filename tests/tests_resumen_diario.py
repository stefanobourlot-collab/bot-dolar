import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from resumen_diario import armar_texto

BASE = {"oficial": 1640, "blue": 1670, "mep": 1659.5, "ccl": 1750.7, "riesgo_pais": 969}


def test_usa_el_resumen_de_ia_si_entra_en_un_tweet():
    t = armar_texto({"datos": BASE, "resumen_ia": "El oficial está en 1640."})
    assert t.startswith("El oficial está en 1640.")
    assert len(t) <= 280


def test_si_el_resumen_es_largo_usa_el_texto_con_numeros():
    t = armar_texto({"datos": BASE, "resumen_ia": "x" * 400})
    assert "Cierre del día" in t and "$1.640" in t
    assert len(t) <= 280


def test_sin_resumen_usa_el_texto_con_numeros():
    t = armar_texto({"datos": BASE, "resumen_ia": None})
    assert "969 pts" in t
