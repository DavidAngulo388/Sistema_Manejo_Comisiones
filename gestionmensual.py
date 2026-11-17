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


"""
HU12: Como usuario quiero un contador de cuánto dinero
me falta para alcanzar la meta mensual
Módulo: [Meta mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""
def falta_para_meta(mes):
    """Centavos de peso que faltan para alcanzar la meta en el mes "AAAA-MM".

    Regresa 0 si ya se alcanzó o se superó, y None si no hay meta definida.
    """
    meta = meta_mensual()
    if meta is None:
        return None
    return max(meta - ganancia_del_mes(mes), 0)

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
    return saved["valor"] if saved else None

def cambiar_gasto_maximo_mensual(centavos):
    """Guarda el gasto máximo mensual (centavos de peso, mayor a 0). Regresa lo guardado."""
    if not isinstance(centavos, int) or centavos <= 0:
        raise ValueError("El gasto máximo mensual debe ser mayor a 0")
    base().upsert(
        {"clave": "gasto_maximo_mensual", "valor": centavos},
        Query().clave == "gasto_maximo_mensual",
    )
    return gasto_maximo_mensual()


def quitar_gasto_maximo_mensual():
    """Borra el gasto máximo mensual."""
    base().remove(Query().clave == "gasto_maximo_mensual")


def margen_de_gasto(mes):
    """Centavos que aún se pueden gastar en el mes "AAAA-MM".

    Es negativo si ya se pasó del máximo, y None si no hay máximo definido.
    """
    maximo = gasto_maximo_mensual()
    if maximo is None:
        return None
    return maximo - gasto_del_mes(mes)

"""
HU34: Como usuario, quiero comparar los totales del mes actual
contra el anterior para saber si gané o perdí dinero. 
Módulo: [Gestión mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""
def mes_actual():
    return date.today().strftime("%Y-%m")

def mes_anterior(mes=None):
    if mes is None:
        primero = date.today().replace(day=1)
    else:
        anio, mes = map(int, mes.split("-"))
        primero = date(anio, mes, 1)
    return (primero - timedelta(days=1)).strftime("%Y-%m")

def comparar_meses(mes=None):
    mes_act = mes or mes_actual()
    mes_ant = mes_anterior(mes_act)

    balance_act = balance_del_mes(mes_act)
    balance_ant = balance_del_mes(mes_ant)
    diferencia = balance_act - balance_ant

    if diferencia > 0:
        resultado = "Ganaste más que el mes anterior"
    elif diferencia < 0:
        resultado = "Ganaste menos que el mes anterior"
    else:
        resultado = "Igual que el mes anterior"

    return {
        "Mes Actual": mes_act,
        "Ganancias Actual": ganancia_del_mes(mes_act),
        "Gastos Actual": gasto_del_mes(mes_act),
        "Balance Actual": balance_act,
        "Mes Anterior": mes_ant,
        "Ganancias Anterior": ganancia_del_mes(mes_ant),
        "Gastos Anterior": gasto_del_mes(mes_ant),
        "Balance Anterior": balance_ant,
        "Diferencia": diferencia,
        "Resultado": resultado,
    }

"""
HU35: Como usuario quiero ver un desglose de gastos fijos y personales
para ver en qué se va más dinero.
Módulo:[Gestión Mensual]
Autor: Jovanna
Asignación: Angel y Jovanna
"""
def desglose_gastos(mes):
    fijos = gastos.total(gastos.fijos_del_mes(mes))
    personales = gastos.total(gastos.personales_del_mes(mes))
    impuestos = gastos.total(gastos.impuestos_registrados_del_mes(mes))
    total = fijos + personales + impuestos

    def pct(parte):
        return round(parte / total * 100, 1) if total > 0 else 0

    return {
        "Mis Gastos Fijos del Mes": fijos,
        "Mis Gastos Personales del Mes": personales,
        "Impuestos del Mes": impuestos,
        "Total de Gastos del Mes": total,
        "% Fijos": pct(fijos),
        "% Personales": pct(personales),
        "% Impuestos": pct(impuestos),
    }