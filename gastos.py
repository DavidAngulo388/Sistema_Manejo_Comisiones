"""
Módulo Gastos

Notas:
- Los gastos son específicamente en pesos mexicanos (MXN) y se guardan en centavos (int).
- Cada gasto registra el concepto (en qué se gastó), la fecha ("AAAA-MM-DD", cuándo se gastó)
  y el monto en centavos (cuánto se gastó).
- Los gastos fijos (suscripciones o pagos periódicos mensuales) se guardan en la tabla "fijos"
  y generan automáticamente el gasto correspondiente en cada mes desde su fecha de inicio
  hasta el mes actual, sin que el usuario tenga que capturarlos manualmente cada vez.
- El folio se asigna automáticamente con la fecha y hora de registro: "AAAAMMDD-HHMMSS"
  (con "-2", "-3"... si se repite en el mismo segundo).
- Cada gasto se asocia al mes "AAAA-MM" de su fecha.
"""

import calendar
from datetime import date, datetime
from pathlib import Path
from tinydb import TinyDB, Query
import ganancias

ARCHIVO = Path(__file__).parent / "datos_tinydb" / "gastos.json"


"""
HU: Como usuario quiero tener una sección de gastos (egresos) donde registro el concepto del gasto, la fecha y el monto de cada gasto para saber en qué, cuándo y cuánto gasté
Modulo: [Gastos]
"""
class Gasto:
    def __init__(self, concepto, monto, fecha, folio=None, registro=None, fijo=False, folio_fijo=None):
        self.folio = folio              # "20261028-153045", lo asigna registrar()
        self.registro = registro        # fecha y hora de registro ISO
        self.concepto = concepto        # en qué se gastó (ej. "Spotify", "Alimento para gato")
        self.monto = monto              # cuánto se gastó, en centavos de MXN
        self.fecha = fecha              # cuándo se gastó ("AAAA-MM-DD")
        self.fijo = bool(fijo)          # True si proviene de un gasto fijo mensual
        self.folio_fijo = folio_fijo    # folio de la plantilla GastoFijo que lo generó

    def mes(self):
        """Mes del gasto como "AAAA-MM" según su fecha."""
        return self.fecha[:7] if self.fecha else None


"""
HU: Como usuario quiero registrar gastos fijos que se repiten periódicamente cada mes (Por ejemplo, suscripciones) para no tener que capturar manualmente cada vez
Modulo: [Gastos]
"""
class GastoFijo:
    def __init__(self, concepto, monto, dia, mes_inicio, folio=None, registro=None, activo=True, meses_generados=None):
        self.folio = folio          # identificador único del gasto fijo
        self.registro = registro    # fecha y hora de creación ISO
        self.concepto = concepto    # ej. "Spotify", "CrunchyRoll"
        self.monto = monto          # monto mensual en centavos de MXN
        self.dia = int(dia)         # día del mes en que se repite (1 a 31)
        self.mes_inicio = mes_inicio  # primer mes "AAAA-MM" en que aplica
        self.activo = bool(activo)  # si sigue activo para los meses siguientes
        self.meses_generados = list(meses_generados or [])  # ["AAAA-MM", ...] ya creados


def base():
    ARCHIVO.parent.mkdir(exist_ok=True)
    return TinyDB(ARCHIVO, indent=2, ensure_ascii=False)


def _tabla_fijos(db=None):
    db = db or base()
    return db.table("fijos")


# ---------- Conversión y validación ----------

def a_centavos(pesos):
    """Convierte pesos (número o texto, ej. 79 o 150.50) a centavos enteros (7900, 15050)."""
    try:
        return ganancias.a_centavos(pesos)
    except ValueError as error:
        raise ValueError(str(error).replace("Precio", "Monto").replace("precio", "monto"))


def formato_dinero(centavos):
    """7900 -> "$79.00" """
    return ganancias.formato_dinero(centavos, "MXN")


def validar_fecha_gasto(texto):
    """Valida que la fecha del gasto exista y tenga formato "AAAA-MM-DD"."""
    fecha = ganancias.validar_fecha(texto, "fecha del gasto")

    if not fecha:
        raise ValueError("Falta la fecha del gasto")

    return fecha


def validar_datos(concepto, monto, fecha):
    """Valida los datos de un gasto (al registrar o editar).

    Regresa (concepto, fecha) ya validados. Lanza ValueError si algo es inválido.
    """
    concepto = (concepto or "").strip()

    if not concepto:
        raise ValueError("Falta el concepto del gasto")
    if not isinstance(monto, int) or monto <= 0:
        raise ValueError("El monto del gasto debe ser mayor a 0")

    fecha = validar_fecha_gasto(fecha)
    return concepto, fecha


def _validar_datos_fijo(concepto, monto, dia, mes_inicio):
    """Valida los campos de un gasto fijo mensual."""
    concepto = (concepto or "").strip()
    if not concepto:
        raise ValueError("Falta el concepto del gasto fijo")
    if not isinstance(monto, int) or monto <= 0:
        raise ValueError("El monto del gasto fijo debe ser mayor a 0")
    if not isinstance(dia, int) or not 1 <= dia <= 31:
        raise ValueError("El día del mes debe estar entre 1 y 31")
    try:
        date.fromisoformat(f"{mes_inicio}-01")
    except (TypeError, ValueError):
        raise ValueError("El mes de inicio debe tener el formato AAAA-MM")
    return concepto


# ---------- Generación automática de gastos fijos por mes ----------

def _iterar_meses(desde_mes, hasta_mes):
    """Genera todos los meses "AAAA-MM" desde `desde_mes` hasta `hasta_mes` (inclusive)."""
    if desde_mes > hasta_mes:
        return
    anio, mes = map(int, desde_mes.split("-"))
    anio_fin, mes_fin = map(int, hasta_mes.split("-"))
    while (anio, mes) <= (anio_fin, mes_fin):
        yield f"{anio:04d}-{mes:02d}"
        if mes == 12:
            anio += 1
            mes = 1
        else:
            mes += 1


def _fecha_en_mes(mes, dia):
    """Construye "AAAA-MM-DD" ajustando `dia` al último día válido de `mes` (ej. 31 en febrero -> 28/29)."""
    anio, num_mes = map(int, mes.split("-"))
    ultimo_dia = calendar.monthrange(anio, num_mes)[1]
    return f"{anio:04d}-{num_mes:02d}-{min(dia, ultimo_dia):02d}"


def aplicar_fijos(hasta_mes=None):
    """Genera automáticamente los gastos de todas las suscripciones/gastos fijos activos
    desde su `mes_inicio` hasta `hasta_mes` (por defecto el mes actual).
    """
    mes_tope = hasta_mes or date.today().strftime("%Y-%m")
    db = base()
    tabla_fijos = _tabla_fijos(db)

    for doc in tabla_fijos.all():
        fijo = GastoFijo(**doc)
        if not fijo.activo:
            continue

        nuevos_meses = False
        for mes in _iterar_meses(fijo.mes_inicio, mes_tope):
            if mes in fijo.meses_generados:
                continue

            momento = datetime.now()
            gasto = Gasto(
                fijo.concepto,
                fijo.monto,
                _fecha_en_mes(mes, fijo.dia),
                folio=ganancias.nuevo_folio(db, momento),
                registro=momento.isoformat(timespec="seconds"),
                fijo=True,
                folio_fijo=fijo.folio,
            )
            db.insert(gasto.__dict__)
            fijo.meses_generados.append(mes)
            nuevos_meses = True

        if nuevos_meses:
            tabla_fijos.update({"meses_generados": fijo.meses_generados}, Query().folio == fijo.folio)


# ---------- Registro ----------

"""
HU: Como usuario quiero poder poner mis gastos personales para tener un conteo de los egresos monetarios
Modulo: [Gastos]
"""
def registrar(concepto, monto, fecha, fijo=False):
    """Registra un gasto nuevo.

    `concepto` es la descripción del gasto (ej. "Spotify").
    `monto` es la cantidad en centavos de peso (ej. 7900 = $79.00 MXN).
    `fecha` es la fecha del gasto en formato "AAAA-MM-DD".
    Si `fijo=True`, además queda registrado como gasto fijo mensual (suscripción)
    que se repetirá automáticamente cada mes a partir de `fecha`.

    Lanza ValueError con un mensaje para el usuario si algún dato es inválido.
    """
    concepto, fecha = validar_datos(concepto, monto, fecha)

    if fijo:
        plantilla = registrar_fijo(concepto, monto, fecha_inicio=fecha)
        generados = [Gasto(**d) for d in base().search(Query().folio_fijo == plantilla.folio)]
        for g in generados:
            if g.mes() == fecha[:7]:
                return g
        return generados[-1]

    db = base()
    momento = datetime.now()
    gasto = Gasto(
        concepto,
        monto,
        fecha,
        folio=ganancias.nuevo_folio(db, momento),
        registro=momento.isoformat(timespec="seconds"),
        fijo=False,
    )
    db.insert(gasto.__dict__)

    return gasto


def registrar_fijo(concepto, monto, fecha_inicio=None, dia=None):
    """Registra un gasto fijo mensual (ej. suscripción) y genera sus cargos hasta el mes actual.

    Puede recibir `fecha_inicio` ("AAAA-MM-DD", de donde toma el mes de inicio y el día de cobro)
    o bien `dia` (1-31) para iniciar en el mes actual.
    Regresa el objeto `GastoFijo` creado.
    """
    if fecha_inicio:
        fecha_valida = validar_fecha_gasto(fecha_inicio)
        mes_inicio = fecha_valida[:7]
        dia = dia if dia is not None else int(fecha_valida[8:10])
    else:
        hoy = date.today()
        mes_inicio = hoy.strftime("%Y-%m")
        dia = dia if dia is not None else hoy.day

    concepto = _validar_datos_fijo(concepto, monto, dia, mes_inicio)

    db = base()
    tabla_fijos = _tabla_fijos(db)
    momento = datetime.now()
    fijo = GastoFijo(
        concepto,
        monto,
        dia=dia,
        mes_inicio=mes_inicio,
        folio=ganancias.nuevo_folio(tabla_fijos, momento),
        registro=momento.isoformat(timespec="seconds"),
        activo=True,
        meses_generados=[],
    )
    tabla_fijos.insert(fijo.__dict__)
    aplicar_fijos()

    return buscar_fijo(fijo.folio)


# ---------- Gestión de gastos fijos ----------

def fijos(solo_activos=True):
    """Lista de gastos fijos mensuales registrados."""
    todos_fijos = [GastoFijo(**d) for d in _tabla_fijos().all()]
    if solo_activos:
        todos_fijos = [f for f in todos_fijos if f.activo]
    return sorted(todos_fijos, key=lambda f: f.concepto.lower())


def buscar_fijo(folio_fijo):
    datos = _tabla_fijos().get(Query().folio == folio_fijo)
    if datos is None:
        raise ValueError(f"No existe el gasto fijo con folio {folio_fijo}")
    return GastoFijo(**datos)


def editar_fijo(folio_fijo, concepto, monto, dia=None):
    """Actualiza el concepto, monto o día de cobro de un gasto fijo mensual."""
    actual = buscar_fijo(folio_fijo)
    nuevo_dia = actual.dia if dia is None else int(dia)
    concepto = _validar_datos_fijo(concepto, monto, nuevo_dia, actual.mes_inicio)

    _tabla_fijos().update({"concepto": concepto, "monto": monto, "dia": nuevo_dia}, Query().folio == folio_fijo)
    return buscar_fijo(folio_fijo)


def cancelar_fijo(folio_fijo):
    """Desactiva un gasto fijo para que deje de generarse en los próximos meses,
    conservando los gastos ya registrados en meses anteriores.
    """
    buscar_fijo(folio_fijo)
    _tabla_fijos().update({"activo": False}, Query().folio == folio_fijo)


def eliminar_fijo(folio_fijo, eliminar_generados=False):
    """Elimina la plantilla de gasto fijo; si `eliminar_generados=True`, también borra sus cargos."""
    buscar_fijo(folio_fijo)
    db = base()
    _tabla_fijos(db).remove(Query().folio == folio_fijo)
    if eliminar_generados:
        db.remove(Query().folio_fijo == folio_fijo)


# ---------- Buscar, editar y eliminar gastos ----------

def buscar(folio):
    datos = base().get(Query().folio == folio)

    if datos is None:
        raise ValueError(f"No existe el gasto con folio {folio}")

    return Gasto(**datos)


"""
HU18: Poder editar y eliminar comisiones y gastos
Modulo: [Calidad de vida]
Autor: Axel
Asignación: Isaac y Ana Paulina
"""
def editar(folio, concepto, monto, fecha):
    """Reemplaza el concepto, monto y fecha de un gasto. Regresa el gasto actualizado."""
    buscar(folio)
    concepto, fecha = validar_datos(concepto, monto, fecha)

    base().update({"concepto": concepto, "monto": monto, "fecha": fecha}, Query().folio == folio)
    return buscar(folio)


def eliminar(folio):
    """Borra el gasto por completo."""
    buscar(folio)
    base().remove(Query().folio == folio)


# ---------- Consultas ----------

def todos():
    """Todos los gastos registrados (aplicando antes los gastos fijos pendientes),
    del más reciente al más antiguo por fecha.
    """
    aplicar_fijos()
    return sorted([Gasto(**d) for d in base().all()], key=lambda g: (g.fecha, g.registro or ""), reverse=True)


def del_mes(mes):
    """Todos los gastos asociados al mes "AAAA-MM"."""
    return [g for g in todos() if g.mes() == mes]


def meses():
    """Meses con al menos un gasto, del más reciente al más antiguo."""
    return sorted({g.mes() for g in todos()} - {None}, reverse=True)


def total(lista_gastos=None):
    """Total en centavos de peso de una lista de gastos (o de todos si no se indica)."""
    if lista_gastos is None:
        lista_gastos = todos()
    return sum(g.monto for g in lista_gastos)


def conteo(lista_gastos=None):
    """Cantidad de gastos (egresos) registrados en la lista dada o en total."""
    if lista_gastos is None:
        lista_gastos = todos()
    return len(lista_gastos)


def resumen(lista_gastos=None):
    """Conteo de gastos personales y suma total de egresos monetarios en centavos:
    {"cantidad": int, "total": int}.
    """
    if lista_gastos is None:
        lista_gastos = todos()
    return {"cantidad": len(lista_gastos), "total": total(lista_gastos)}


def gasto_del_mes(mes):
    """Centavos de peso gastados en el mes "AAAA-MM"."""
    return total(del_mes(mes))
