# Historia 21
import re
from pathlib import Path
from tinydb import TinyDB, Query
import ganancias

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
