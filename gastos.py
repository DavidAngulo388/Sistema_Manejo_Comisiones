"""
Módulo Gastos

Notas:
- Los gastos son específicamente en pesos mexicanos (MXN) y se guardan en centavos (int).
- Cada gasto registra el concepto (en qué se gastó), la fecha ("AAAA-MM-DD", cuándo se gastó)
  y el monto en centavos (cuánto se gastó).
- El folio se asigna automáticamente con la fecha y hora de registro: "AAAAMMDD-HHMMSS"
  (con "-2", "-3"... si se repite en el mismo segundo).
- Cada gasto se asocia al mes "AAAA-MM" de su fecha.
"""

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
    def __init__(self, concepto, monto, fecha, folio=None, registro=None):
        self.folio = folio        # "20261028-153045", lo asigna registrar()
        self.registro = registro  # fecha y hora de registro ISO
        self.concepto = concepto  # en qué se gastó (ej. "Spotify", "Alimento para gato")
        self.monto = monto        # cuánto se gastó, en centavos de MXN
        self.fecha = fecha        # cuándo se gastó ("AAAA-MM-DD")

    def mes(self):
        """Mes del gasto como "AAAA-MM" según su fecha."""
        return self.fecha[:7] if self.fecha else None


def base():
    ARCHIVO.parent.mkdir(exist_ok=True)
    return TinyDB(ARCHIVO, indent=2, ensure_ascii=False)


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
    """Valida que la fecha del gasto exista, tenga formato "AAAA-MM-DD" y no sea futura."""
    fecha = ganancias.validar_fecha(texto, "fecha del gasto")

    if not fecha:
        raise ValueError("Falta la fecha del gasto")
    if fecha > date.today().isoformat():
        raise ValueError("La fecha del gasto no puede ser posterior a hoy")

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


# ---------- Registro ----------

"""
HU: Como usuario quiero poder poner mis gastos personales para tener un conteo de los egresos monetarios
Modulo: [Gastos]
"""
def registrar(concepto, monto, fecha):
    """Registra un gasto nuevo.

    `concepto` es la descripción del gasto (ej. "Spotify").
    `monto` es la cantidad en centavos de peso (ej. 7900 = $79.00 MXN).
    `fecha` es la fecha del gasto en formato "AAAA-MM-DD".

    Lanza ValueError con un mensaje para el usuario si algún dato es inválido.
    """
    concepto, fecha = validar_datos(concepto, monto, fecha)

    db = base()
    momento = datetime.now()
    gasto = Gasto(
        concepto,
        monto,
        fecha,
        folio=ganancias.nuevo_folio(db, momento),
        registro=momento.isoformat(timespec="seconds"),
    )
    db.insert(gasto.__dict__)

    return gasto


# ---------- Buscar, editar y eliminar ----------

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
    """Todos los gastos registrados, del más reciente al más antiguo por fecha."""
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


