"""Módulo Gestión mensual: cálculos por mes a partir de los datos de los otros módulos.

Notas:
- La ganancia de un mes es lo que se cobró en ese mes según la FECHA DE PAGO de cada comisión, sin importar su fecha límite.
  Ej.: una comisión con fecha límite en octubre pagada en marzo suma a la ganancia de marzo.
- Los montos son centavos de peso (las comisiones en USD cuentan con su equivalente en MXN, fijado al pagarse).
- La meta mensual es una sola cantidad que aplica a todos los meses; se guarda en "datos_tinydb/gestionmensual.json".
"""

from pathlib import Path
from tinydb import TinyDB, Query
import ganancias
import gastos

ARCHIVO = Path(__file__).parent / "datos_tinydb" / "gestionmensual.json"


def base():
    ARCHIVO.parent.mkdir(exist_ok=True)
    return TinyDB(ARCHIVO, indent=2, ensure_ascii=False)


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


# ---------- Meta mensual ----------

"""
HU11: Como usuario, quiero definir una meta de ganancias mensual para poder saber cuánto me falta por alcanzar
Modulo: [Meta mensual]
Asignación: Angel y Jovanna
"""
def meta_mensual():
    """Meta de ganancias mensual en centavos de peso, o None si no se ha definido."""
    guardado = base().get(Query().clave == "meta_mensual")
    return guardado["valor"] if guardado else None


def cambiar_meta_mensual(centavos):
    """Guarda la meta de ganancias mensual (centavos de peso, mayor a 0). Regresa la meta guardada."""
    if not isinstance(centavos, int) or centavos <= 0:
        raise ValueError("La meta mensual debe ser mayor a 0")
    base().upsert({"clave": "meta_mensual", "valor": centavos}, Query().clave == "meta_mensual")
    return meta_mensual()


def quitar_meta_mensual():
    """Borra la meta mensual."""
    base().remove(Query().clave == "meta_mensual")


def falta_para_meta(mes):
    """Centavos de peso que faltan para alcanzar la meta en el mes "AAAA-MM".

    Regresa 0 si ya se alcanzó o se superó, y None si no hay meta definida.
    """
    meta = meta_mensual()
    if meta is None:
        return None
    return max(meta - ganancia_del_mes(mes), 0)
