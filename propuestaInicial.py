from datetime import date
from nicegui import ui
import ganancias

MESES      = ["", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
              "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
POR_COBRAR = "por_cobrar"


def titulo(mes):
    anio, numero = mes.split("-")
    return f"{MESES[int(numero)]} {anio}"


if not ganancias.todas():
    for datos in [("Dbujo de OC", "Ivana", "Full color", 15000, "2026-09-20", "2026-09-08"),
                  ("Boceto de mascota", "David", "Sketch", 4000, "2026-09-25", "2026-09-17"),
                  ("Icono para Twitch", "Jovanna", "Flat color", 8500, "2026-10-05", "2026-09-29"),
                  ("Personaje chistoso", "Axel", "Semi full", 6700, "2026-10-10", "2026-10-03"),
                  ("Ilustración de portada", "Ana Paulina", "Full color", 16000, "2026-10-31", "2026-10-14"),
                  ("Boceto de pareja", "Angel", "Sketch", 3500, "2026-11-05", None),
                  ("Emotes de stream", "Isaac", "Flat color", 9500, "2026-11-15", None)]:
        ganancias.registrar(*datos)

meses_pagados = ganancias.meses()
mes_visible   = meses_pagados[0] if meses_pagados else POR_COBRAR


with ui.column().classes("max-w-2xl mx-auto p-4"):

    ui.label("Comisiones").classes("text-3xl")

    with ui.card().classes("w-full"):
        nombre       = ui.input("Nombre de la comisión").classes("w-full")
        cliente      = ui.input("Nombre del cliente").classes("w-full")
        tipo         = ui.select(ganancias.TIPOS, label="Tipo de producto",
                                 value=ganancias.TIPOS[0]).classes("w-full")
        precio       = ui.number("Precio", value=0, min=0, step=0.01,
                                 prefix="$").classes("w-full")
        fecha_limite = ui.date_input("Fecha límite (opcional)", value="").classes("w-full")
        fecha_pago   = ui.date_input("Fecha de pago (vacía si aún no paga)",
                                     value="").classes("w-full")

        def registrar():
            try:
                comision = ganancias.registrar(nombre.value, cliente.value, tipo.value,
                                               ganancias.a_centavos(precio.value or 0),
                                               fecha_limite.value, fecha_pago.value)
            except ValueError as error:
                ui.notify(str(error), type="warning")
                return
            global mes_visible
            mes_visible = comision.mes() or POR_COBRAR  # mostrar donde quedó
            destino     = titulo(mes_visible) if comision.pagada() else "Por cobrar"
            ui.notify(f"Comisión registrada con folio {comision.folio} en {destino}",
                      type="positive")
            nombre.value       = ""
            cliente.value      = ""
            precio.value       = 0
            fecha_limite.value = ""
            fecha_pago.value   = ""
            historial.refresh()

        ui.button("Registrar", on_click=registrar).classes("w-full")

    @ui.refreshable
    def historial():
        def cambiar_mes(e):
            global mes_visible
            mes_visible = e.value
            historial.refresh()

        global mes_visible
        opciones = {POR_COBRAR: "Por cobrar"} | {m: titulo(m) for m in ganancias.meses()}
        if mes_visible not in opciones:  # el mes se quedó sin pagos
            mes_visible = POR_COBRAR
        with ui.element("div").classes("w-full overflow-x-auto"):
            ui.toggle(opciones, value=mes_visible, on_change=cambiar_mes).props("no-wrap")

        if mes_visible == POR_COBRAR:
            comisiones = ganancias.por_cobrar()
            adeudos    = ganancias.adeudos_por_cliente()
            if adeudos:
                with ui.card().classes("w-full bg-amber-50"):
                    ui.label("Clientes que te deben").classes("font-bold")
                    for cliente_deudor, monto in adeudos.items():
                        with ui.row().classes("w-full justify-between"):
                            ui.label(cliente_deudor)
                            ui.label(ganancias.formato_dinero(monto))
        else:
            comisiones = ganancias.del_mes(mes_visible)

        for c in comisiones:
            with ui.card().classes("w-full"):
                with ui.row().classes("w-full items-center justify-between"):
                    with ui.column().classes("gap-0"):
                        ui.label(f"#{c.folio}").classes("text-xs text-gray-400")
                        ui.label(c.nombre).classes("font-bold")
                        ui.label(c.cliente).classes("text-sm text-gray-500")
                    ui.badge(c.tipo)
                    with ui.column().classes("gap-0 text-sm text-gray-500"):
                        if c.fecha_limite:
                            ui.label(f"Límite: {c.fecha_limite}")
                        ui.label(f"Pago: {c.fecha_pago}" if c.pagada() else "Sin pagar")
                    with ui.column().classes("gap-0 items-end"):
                        ui.label(ganancias.formato_dinero(c.precio)).classes("text-lg")
                        if c.pagada():
                            ui.button("Quitar pago",
                                      on_click=lambda c=c: quitar_pago(c)).props("flat dense size=sm")
                        else:
                            ui.button("Marcar pagada",
                                      on_click=lambda c=c: dialogo_pago(c)).props("dense size=sm")

        ui.label(f"Total: {len(comisiones)} comisiones, "
                 f"{ganancias.formato_dinero(ganancias.total(comisiones))}").classes("text-gray-600")

    def dialogo_pago(comision):
        with ui.dialog() as dialogo, ui.card():
            ui.label(f"¿Cuándo pagó {comision.cliente} \"{comision.nombre}\"?")
            fecha = ui.date_input("Fecha de pago", value=date.today().isoformat())

            def confirmar():
                try:
                    ganancias.marcar_pagada(comision.folio, fecha.value)
                except ValueError as error:
                    ui.notify(str(error), type="warning")
                    return
                dialogo.close()
                ui.notify(f"#{comision.folio} marcada como pagada, pasó a "
                          f"{titulo(fecha.value[:7])}", type="positive")
                historial.refresh()

            with ui.row():
                ui.button("Cancelar", on_click=dialogo.close).props("flat")
                ui.button("Confirmar", on_click=confirmar)
        dialogo.open()

    def quitar_pago(comision):
        ganancias.quitar_pago(comision.folio)
        ui.notify(f"#{comision.folio} regresó a por cobrar")
        historial.refresh()

    historial()

ui.run(title="Comisiones", port=8081, reload=True)
