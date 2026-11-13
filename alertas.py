# Historia 26
from datetime import date
from pathlib import Path
from tinydb import TinyDB, Query
import ganancias

ARCHIVO = Path(__file__).parent / "datos_tinydb" / "alertas.json"
DIAS_INICIO = 3
DIAS_MAXIMO = 365
SIN_ALERTA = {"entregado", "cancelado"}


def base():
    ARCHIVO.parent.mkdir(exist_ok=True)
    return TinyDB(ARCHIVO, indent=2, ensure_ascii=False)


def dias_anticipacion():
    guardado = base().get(Query().clave == "dias_anticipacion")
    return guardado["valor"] if guardado else DIAS_INICIO


def cambiar_dias_anticipacion(dias):
    try:
        numero = float(dias)
    except (TypeError, ValueError):
        raise ValueError("Los días de anticipación deben ser un número")
    if not numero.is_integer() or not 0 <= numero <= DIAS_MAXIMO:
        raise ValueError(f"Los días de anticipación deben ser un entero entre 0 y {DIAS_MAXIMO}")
    base().upsert({"clave": "dias_anticipacion", "valor": int(numero)}, Query().clave == "dias_anticipacion")
    return dias_anticipacion()


def dias_restantes(comision, hoy=None):
    hoy = hoy or date.today()
    return (date.fromisoformat(comision.fecha_limite) - hoy).days


def proximas(hoy=None):
    limite = dias_anticipacion()
    avisos = [(c, dias_restantes(c, hoy)) for c in ganancias.todas() if c.fecha_limite and c.estado not in SIN_ALERTA]
    return sorted([(c, d) for c, d in avisos if d <= limite], key=lambda par: (par[1], par[0].folio))


def nivel(dias):
    return "vencida" if dias < 0 else "hoy" if dias == 0 else "proxima"


def texto(dias):
    if dias < -1:
        return f"Vencida hace {-dias} días"
    if dias == -1:
        return "Vencida ayer"
    if dias == 0:
        return "Vence hoy"
    if dias == 1:
        return "Vence mañana"
    return f"Vence en {dias} días"
