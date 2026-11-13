"""Módulo Gestión mensual: cálculos por mes a partir de los datos de los otros módulos.

Notas:
- La ganancia de un mes es lo que se cobró en ese mes según la FECHA DE PAGO de cada comisión, sin importar su fecha límite.
  Ej.: una comisión con fecha límite en octubre pagada en marzo suma a la ganancia de marzo.
- Los montos son centavos de peso (las comisiones en USD cuentan con su equivalente en MXN, fijado al pagarse).
"""

import ganancias
import gastos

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


def por_metodo_pago(mes):
    """{método: centavos de peso} cobrados en el mes "AAAA-MM" con cada método."""
    totales = {}
    for c in cobradas_en_mes(mes):
        metodo = c.metodo_pago or "Sin especificar"
        totales[metodo] = totales.get(metodo, 0) + c.monto_mxn()
    return totales

"""HU15: Que el sistema calcule automáticamente el total de gastos de cada mes
Modulo: [Gestión mensual]
Autor: Axel
Asignación: Angel y Jovanna"""

def gasto_del_mes(mes):
    """Centavos de peso gastados en el mes "AAAA-MM"."""
    return gastos.gasto_del_mes(mes)

def meses():
    """Meses con al menos un pago o un gasto, del más reciente al más antiguo."""
    con_pagos = {c.mes_pago() for c in ganancias.todas() if c.pagada()}
    return sorted(con_pagos | set(gastos.meses()), reverse=True)

"""
HU16: Que el sistema calcule el balance de cada mes (ganancias - gastos)
Modulo: [Gestión mensual]
Autor: Axel
Asignación: Angel y Jovanna
"""
def balance_del_mes(mes):
    """Centavos de peso: ganancia del mes menos gastos del mes (puede ser negativo)."""
    return ganancia_del_mes(mes) - gasto_del_mes(mes)

