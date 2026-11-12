"""Módulo Gestión mensual: cálculos por mes a partir de los datos de los otros módulos.

Notas:
- La ganancia de un mes es lo que se cobró en ese mes según la FECHA DE PAGO de cada comisión, sin importar su fecha límite.
  Ej.: una comisión con fecha límite en octubre pagada en marzo suma a la ganancia de marzo.
- Los montos son centavos de peso (las comisiones en USD cuentan con su equivalente en MXN, fijado al pagarse).
"""

import ganancias

# ---------- Total de ganancias de cada mes ----------

"""
HU14: Que el sistema calcule automáticamente el total de ganancias de cada mes
Modulo: [Gestión mensual]
Autor: Axel
Asignación: Angel y Jovanna
"""
def cobradas_en_mes(mes):
    """Comisiones cuya fecha de pago cae en el mes "AAAA-MM"."""
    return [c for c in ganancias.todas() if c.mes_pago() == mes]


def ganancia_del_mes(mes):
    """Centavos de peso cobrados en el mes "AAAA-MM"."""
    return ganancias.total(cobradas_en_mes(mes))


def meses():
    """Meses con al menos un pago, del más reciente al más antiguo."""
    return sorted({c.mes_pago() for c in ganancias.todas() if c.pagada()}, reverse=True)


def por_metodo_pago(mes):
    """{método: centavos de peso} cobrados en el mes "AAAA-MM" con cada método."""
    totales = {}
    for c in cobradas_en_mes(mes):
        metodo = c.metodo_pago or "Sin especificar"
        totales[metodo] = totales.get(metodo, 0) + c.monto_mxn()
    return totales
