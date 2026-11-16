"""Módulo Gestión mensual: cálculos por mes a partir de los datos de los otros módulos.

Notas:
- La ganancia de un mes es lo que se cobró en ese mes según la FECHA DE PAGO de cada comisión, sin importar su fecha límite.
  Ej.: una comisión con fecha límite en octubre pagada en marzo suma a la ganancia de marzo.
- Los montos son centavos de peso (las comisiones en USD cuentan con su equivalente en MXN, fijado al pagarse).
- La meta mensual es una sola cantidad que aplica a todos los meses; se guarda en "datos_tinydb/gestionmensual.json".
"""

from datetime import timedelta
from pathlib import Path
from tinydb import TinyDB, Query
from datetime import date # para el módulo de gestión mensual que permita ver las fechas 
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

"""
HU12: Como usuario quiero un contador de cuánto dinero 
me falta para alcanzar la meta mensual
Módulo: [Meta mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""

def contador(mes):
    # regresa un contador el cual indica la meta, 
    # la ganancia y lo que le falta al usuario

    meta = meta_mensual()
    ganancia = ganancia_del_mes(mes)
    falta = falta_para_meta(mes)
    return {
        "Mi Meta Mensual": meta,
        "Ganancias": ganancia,
        "Restante": falta
    }

# ------ Gestión Mensual ------
"""
HU24: Como usuario quiero que el sistema presente mis gastos y ganancias mensuales
de manera visual para tener una mejor idea de cómo va el negocio de manera rápida.
Módulo: [Gestión Mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""
def resumen_mensual(mes):
    ganancia = ganancia_del_mes(mes)
    gasto = gasto_del_mes(mes)
    balance = balance_del_mes(mes)
    return {
        "Ganancias del Mes": ganancia,
        "Gastos del Mes": gasto,
        "Balance del Mes": balance
    }


def resumen_por_mes():
    """{mes "AAAA-MM": resumen_mensual(mes)} de cada mes con pagos o gastos, del más antiguo al más reciente."""
    return {mes: resumen_mensual(mes) for mes in reversed(meses())}



"""
HU33: Como usuario quiero establecer un gasto máximo mensual para
no gasar más de lo que me puedo permitir.
Módulo: [Gestión Mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""

def gasto_maximo_mensual():
    saved = base().get(Query().clave == "gasto_maximo_mensual")
    return saved["Valor"] if saved else None

"""
HU34: Como usuario, quiero comparar los totales del mes actual
contra el anterior para saber si gané o perdí dinero. 
Módulo: [Gestión mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""
def mes_actual():
    return date.today().strftime("%Y-%m")

def mes_anterior():
    return (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

def comparar_meses():
    mes_act = mes_actual()
    mes_ant = mes_anterior()
    ganancia_act = ganancia_del_mes(mes_act)
    ganancia_ant = ganancia_del_mes(mes_ant)
    diferencia = ganancia_act - ganancia_ant
    return {
        "Gastos de Mes Actual": mes_act,
        "Ganancia Actual": ganancia_act,
        "Gastos de Mes Anterior": mes_ant,
        "Ganancia Anterior": ganancia_ant,
        "Diferencia": diferencia
    }

"""
HU35: Como usuario quiero ver un desglose de gastos fijos y personales
para ver en qué se va más dinero.
Módulo:[Gestión Mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""
def desglose_gastos(mes):

    # gastos fijos
    gastos_fijos = sum(g.monto for g in gastos.gastos_fijos_mes(mes))
    #personales
    gastos_personales = sum(g.monto for g in gastos.gastos_personales_mes(mes))

    return{
        "Mis Gastos Fijos del Mes": gastos_fijos,
        "Mis Gastos Personales del Mes": gastos_personales,
        "Total de Gastos del Mes": gastos_fijos + gastos_personales
    }
