"""Módulo Ganancias: registro de comisiones y sus datos.

Notas:
- El dinero se guarda en centavos (int).
- Una comisión pertenece al mes de su fecha de pago; sin fecha de pago está "por cobrar".
- El folio tiene la forma {00001, 00002, ...}.
"""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tinydb import TinyDB, Query

ARCHIVO = Path(__file__).parent / "datos_tinydb" / "ganancias.json"
TIPOS   = ["Full color", "Semi full", "Flat color", "Sketch"]


class Comision:
    def __init__(self, nombre, cliente, tipo, precio, fecha_limite=None,
                 fecha_pago=None, folio=None, registro=None):
        self.folio        = folio         # "00001", lo asigna registrar()
        self.registro     = registro      # fecha y hora de registro, ISO
        self.nombre       = nombre
        self.cliente      = cliente
        self.tipo         = tipo
        self.precio       = precio        # centavos
        self.fecha_limite = fecha_limite  # "AAAA-MM-DD" o None
        self.fecha_pago   = fecha_pago    # "AAAA-MM-DD" o None si no ha pagado

    def pagada(self):
        return self.fecha_pago is not None

    def mes(self):
        """Mes de la ganancia como "AAAA-MM", o None si aún no se paga."""
        return self.fecha_pago[:7] if self.pagada() else None


def base():
    ARCHIVO.parent.mkdir(exist_ok=True)
    return TinyDB(ARCHIVO, indent=2, ensure_ascii=False)


# ---------- Conversión y validación ----------

def a_centavos(pesos):
    """Convierte pesos (número o texto, ej. 150.5) a centavos enteros (15050)."""
    try:
        centavos = Decimal(str(pesos)) * 100
    except InvalidOperation:
        raise ValueError(f"Precio inválido: {pesos}")
    if centavos != centavos.to_integral_value():
        raise ValueError("El precio no puede tener más de 2 decimales")
    return int(centavos)


def formato_dinero(centavos):
    """15050 -> "$150.50" """
    signo = "-" if centavos < 0 else ""
    pesos, cent = divmod(abs(centavos), 100)
    return f"{signo}${pesos:,}.{cent:02d}"


def validar_fecha(texto, campo):
    """Regresa la fecha "AAAA-MM-DD" o None si viene vacía."""
    if not texto:
        return None
    try:
        return date.fromisoformat(texto).isoformat()
    except (TypeError, ValueError):
        raise ValueError(f"La {campo} debe tener el formato AAAA-MM-DD")


def validar_fecha_pago(texto):
    """Como validar_fecha(), pero el pago no puede ser en el futuro."""
    fecha = validar_fecha(texto, "fecha de pago")
    if fecha and fecha > date.today().isoformat():
        raise ValueError("La fecha de pago no puede ser posterior a hoy")
    return fecha


# ---------- Registro ----------

def siguiente_folio(db):
    contadores = db.table("contadores")
    Contador   = Query()
    actual     = contadores.get(Contador.nombre == "folio")
    numero     = (actual["ultimo"] if actual else 0) + 1
    contadores.upsert({"nombre": "folio", "ultimo": numero}, Contador.nombre == "folio")
    return f"{numero:05d}"


def registrar(nombre, cliente, tipo, precio, fecha_limite=None, fecha_pago=None):
    """Registra una comisión nueva. `precio` va en centavos.

    Lanza ValueError con un mensaje para el usuario si algún dato es inválido.
    """
    nombre  = (nombre or "").strip()
    cliente = (cliente or "").strip()
    if not nombre:
        raise ValueError("Falta el nombre de la comisión")
    if not cliente:
        raise ValueError("Falta el nombre del cliente")
    if tipo not in TIPOS:
        raise ValueError(f"Tipo de producto inválido: {tipo}")
    if not isinstance(precio, int) or precio <= 0:
        raise ValueError("El precio debe ser mayor a 0")

    db = base()
    comision = Comision(nombre, cliente, tipo, precio,
                        fecha_limite=validar_fecha(fecha_limite, "fecha límite"),
                        fecha_pago=validar_fecha_pago(fecha_pago),
                        folio=siguiente_folio(db),
                        registro=datetime.now().isoformat(timespec="seconds"))
    db.insert(comision.__dict__)
    return comision


# ---------- Pago (HU7) ----------

def _actualizar(folio, cambios):
    if not base().update(cambios, Query().folio == folio):
        raise ValueError(f"No existe la comisión con folio {folio}")


def marcar_pagada(folio, fecha_pago):
    """Etiqueta la comisión como pagada en `fecha_pago` ("AAAA-MM-DD")."""
    fecha = validar_fecha_pago(fecha_pago)
    if not fecha:
        raise ValueError("Falta la fecha de pago")
    _actualizar(folio, {"fecha_pago": fecha})


def quitar_pago(folio):
    """Regresa la comisión a "por cobrar" (para corregir un pago marcado por error)."""
    _actualizar(folio, {"fecha_pago": None})


# ---------- Consultas ----------

def todas():
    return [Comision(**d) for d in base().all()]


def del_mes(mes):
    """Comisiones pagadas en el mes "AAAA-MM"."""
    return [c for c in todas() if c.mes() == mes]


def por_cobrar():
    return [c for c in todas() if not c.pagada()]


def meses():
    """Meses con al menos un pago, del más reciente al más antiguo."""
    return sorted({c.mes() for c in todas() if c.pagada()}, reverse=True)


def total(comisiones):
    return sum(c.precio for c in comisiones)


def adeudos_por_cliente():
    """{cliente: centavos que debe}, del que más debe al que menos."""
    adeudos = {}
    for c in por_cobrar():
        adeudos[c.cliente] = adeudos.get(c.cliente, 0) + c.precio
    return dict(sorted(adeudos.items(), key=lambda par: par[1], reverse=True))
