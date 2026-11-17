# Historia 21
import re
from pathlib import Path
from tinydb import TinyDB, Query
import ganancias
import gastos

ARCHIVO = Path(__file__).parent / "datos_tinydb" / "clientes.json"
PLATAFORMAS = ["Telegram", "Correo", "Discord", "WhatsApp", "Número de teléfono", "X", "Otro"]
TELEFONICAS = {"WhatsApp", "Número de teléfono"}


class Cliente:
    def __init__(self, nombre, plataforma=None, contacto=None, clave=None):
        self.clave = clave or clave_de(nombre)
        self.nombre = nombre
        self.plataforma = plataforma
        self.contacto = contacto

    def tiene_contacto(self):
        return bool(self.plataforma and self.contacto)

    def texto_contacto(self):
        return f"{self.plataforma}: {self.contacto}" if self.tiene_contacto() else "Sin contacto"


def base():
    ARCHIVO.parent.mkdir(exist_ok=True)
    return TinyDB(ARCHIVO, indent=2, ensure_ascii=False)


def clave_de(nombre):
    return " ".join((nombre or "").split()).casefold()


def validar_contacto(plataforma, contacto):
    contacto = " ".join((contacto or "").split())
    if not plataforma and not contacto:
        return None, None
    if plataforma not in PLATAFORMAS:
        raise ValueError("Elige la plataforma del contacto")
    if not contacto:
        raise ValueError(f"Falta el contacto de {plataforma}")
    if plataforma == "Correo" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contacto):
        raise ValueError("El correo no es válido (ej. nombre@correo.com)")
    if plataforma in TELEFONICAS:
        digitos = re.sub(r"\D", "", contacto)
        if not re.fullmatch(r"\+?[\d\s\-()]+", contacto) or not 7 <= len(digitos) <= 15:
            raise ValueError("El número debe tener entre 7 y 15 dígitos (ej. +52 662 123 4567)")
    return plataforma, contacto


def buscar(nombre):
    datos = base().get(Query().clave == clave_de(nombre))
    return Cliente(**datos) if datos else None


def guardar_contacto(nombre, plataforma, contacto):
    nombre = " ".join((nombre or "").split())
    if not nombre:
        raise ValueError("Falta el nombre del cliente")
    plataforma, contacto = validar_contacto(plataforma, contacto)
    cliente = Cliente(nombre, plataforma, contacto)
    base().upsert(cliente.__dict__, Query().clave == cliente.clave)
    return cliente


def contactos():
    return {d["clave"]: Cliente(**d) for d in base().all()}


def contacto_de(nombre, guardados=None):
    guardados = contactos() if guardados is None else guardados
    cliente = guardados.get(clave_de(nombre))
    return cliente.texto_contacto() if cliente else "Sin contacto"


def nombres():
    vistos = {}
    for nombre in [c.cliente for c in ganancias.todas()] + [c.nombre for c in contactos().values()]:
        vistos.setdefault(clave_de(nombre), nombre)
    return sorted(vistos.values(), key=str.casefold)


TODOS = "Todos"  # Historia 27
MIXTO = "Ambos" if len(ganancias.PRODUCTOS) == 2 else "Varios"
SIN_COMISIONES = "Sin comisiones"
TIPOS = [TODOS, *ganancias.PRODUCTOS, MIXTO, SIN_COMISIONES]
ORDENES = {"mayor": "Recibido: de mayor a menor", "menor": "Recibido: de menor a mayor"}


class Ficha:  # Historia 27
    def __init__(self, nombre, guardado, comisiones, tasa):
        self.nombre = nombre
        self.contacto = guardado.texto_contacto() if guardado else "Sin contacto"
        self.usuario = guardado.contacto if guardado and guardado.tiene_contacto() else ""
        self.comisiones = sorted(comisiones, key=lambda c: c.folio, reverse=True)
        pagadas = [c for c in comisiones if c.pagada()]
        self.tipo = tipo_de(comisiones)
        self.metodos = sorted({c.metodo_pago for c in pagadas if c.metodo_pago})
        self.monedas = [m for m in ganancias.MONEDAS if any(c.moneda == m for c in comisiones)]
        self.pagado = ganancias.totales_por_moneda(pagadas)
        self.recibido = ganancias.total(pagadas)
        self.impuestos = sum(gastos.calcular_impuesto(c.monto_mxn(), tasa) for c in pagadas)
        self.neto = self.recibido - self.impuestos
        self.debe = ganancias.totales_por_moneda([c for c in comisiones if c.por_cobrar()])

    def coincide(self, texto):
        buscado = clave_de(texto)
        return not buscado or buscado in clave_de(self.nombre) or buscado in clave_de(self.usuario)


def tipo_de(comisiones):  # Historia 27
    productos = {c.producto for c in comisiones if not c.cancelada()} or {c.producto for c in comisiones}
    if not productos:
        return SIN_COMISIONES
    return productos.pop() if len(productos) == 1 else MIXTO


def directorio(tipo=TODOS, orden="mayor", texto=""):  # Historia 27
    guardados = contactos()
    grupos, nombres_vistos = {}, {}
    for c in ganancias.todas():
        clave = clave_de(c.cliente)
        grupos.setdefault(clave, []).append(c)
        nombres_vistos.setdefault(clave, c.cliente)
    tasa = gastos.tasa_impuesto()
    fichas = []
    for clave in grupos.keys() | guardados.keys():
        guardado = guardados.get(clave)
        nombre = guardado.nombre if guardado else nombres_vistos[clave]
        fichas.append(Ficha(nombre, guardado, grupos.get(clave, []), tasa))
    fichas = [f for f in fichas if (tipo == TODOS or f.tipo == tipo) and f.coincide(texto)]
    signo = -1 if orden == "mayor" else 1
    return sorted(fichas, key=lambda f: (signo * f.recibido, f.nombre.casefold()))
