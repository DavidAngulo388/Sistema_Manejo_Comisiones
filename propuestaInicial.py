from datetime import date
from pathlib import Path
from nicegui import ui
from tinydb import TinyDB

CARPETA = Path(__file__).parent / "datos_tinydb"
TIPOS   = ["Full color", "Semi full", "Flat color", "Sketch"]
MESES   = ["", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
           "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]


class Comision:
    def __init__(self, cliente, tipo, precio, entrega):
        self.cliente = cliente
        self.tipo    = tipo
        self.precio  = precio
        self.entrega = entrega

    def mes(self):
        anio, mes, dia = self.entrega.split("-")
        return f"{mes}_{anio}"


def base(mes):
    CARPETA.mkdir(exist_ok=True)
    return TinyDB(CARPETA / f"historial_{mes}.json", indent=2, ensure_ascii=False)


def cargar(mes):
    return [Comision(**d) for d in base(mes).all()]


def guardar(mes, comisiones):
    db = base(mes)
    db.truncate()
    db.insert_multiple([c.__dict__ for c in comisiones])


def agregar(comision):
    base(comision.mes()).insert(comision.__dict__)


def meses():
    CARPETA.mkdir(exist_ok=True)
    archivos = CARPETA.glob("historial_*.json")
    return sorted((a.stem.replace("historial_", "") for a in archivos), reverse=True)


def titulo(mes):
    numero, anio = mes.split("_")
    return f"{MESES[int(numero)]} {anio}"


if not meses():
    guardar("09_2026", [Comision("Ivana", "Full color", 150, "2026-09-08"),
                        Comision("David", "Sketch", 40, "2026-09-17"),
                        Comision("Jovanna", "Flat color", 85, "2026-09-29")])
    guardar("10_2026", [Comision("Axel", "Semi full", 110, "2026-10-03"),
                        Comision("Ana Paulina", "Full color", 160, "2026-10-14"),
                        Comision("Angel", "Sketch", 35, "2026-10-21"),
                        Comision("Isaac", "Flat color", 95, "2026-10-30")])

mes_visible = meses()[0]


with ui.column().classes("max-w-2xl mx-auto p-4"):

    ui.label("Comisiones").classes("text-3xl")

    with ui.card().classes("w-full"):
        cliente = ui.input("Nombre del cliente").classes("w-full")
        tipo    = ui.select(TIPOS, label="Tipo de dibujo", value=TIPOS[0]).classes("w-full")
        precio  = ui.number("Precio", value=0, min=0, prefix="$").classes("w-full")
        entrega = ui.date_input("Fecha de entrega",
                                value=date.today().isoformat()).classes("w-full")

        def registrar():
            if not cliente.value or not precio.value:
                ui.notify("Falta el cliente o el precio")
                return
            agregar(Comision(cliente.value, tipo.value, precio.value, entrega.value))
            cliente.value = ""
            precio.value  = 0
            historial.refresh()

        ui.button("Registrar", on_click=registrar).classes("w-full")

    @ui.refreshable
    def historial():
        def cambiar_mes(e):
            global mes_visible
            mes_visible = e.value
            historial.refresh()

        ui.toggle({m: titulo(m) for m in meses()},
                  value=mes_visible, on_change=cambiar_mes)

        comisiones = cargar(mes_visible)
        for c in comisiones:
            with ui.card().classes("w-full"):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label(c.cliente).classes("font-bold")
                    ui.badge(c.tipo)
                    ui.label(c.entrega).classes("text-sm text-gray-500")
                    ui.label(f"${c.precio:,.2f}").classes("text-lg")

        total = sum(c.precio for c in comisiones)
        ui.label(f"{len(comisiones)} comisiones, ${total:,.2f}").classes("text-gray-600")

    historial()

ui.run(title="Comisiones", port=8081, reload=False)
