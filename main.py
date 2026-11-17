from datetime import date
from nicegui import run, ui
import alertas
import clientes
import datos_prueba
import estadisticas
import ganancias
import gastos
import gestionmensual

MESES = ["", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
POR_COBRAR = "por_cobrar"
SIN_FECHA = "sin_fecha"
COMPLETAS = "completadas"
PENDIENTES = "pendientes"  # por hacer: sin iniciar o en proceso
# Color de fondo de cada comisión según su estado de progreso
# (entregado = verde apagado #ACD19C)
COLOR_ESTADO = {"sin_iniciar": "bg-gray-200", "en_proceso": "bg-yellow-100", "terminado": "bg-green-100", "entregado": "bg-[#ACD19C]", "cancelado": "bg-red-200"}


def titulo(mes):
    anio, numero = mes.split("-")
    return f"{MESES[int(numero)]} {anio}"


def describir_extra(extra, comision):
    """Texto de un costo extra, ej. "+ Personaje extra: $50.00 × 2 por página = $300.00" """
    moneda = comision.moneda
    singular = ganancias.UNIDAD[comision.producto][0]
    if extra["tipo"] == "porcentaje":
        valor = f"{extra['valor']} % del precio de cada {singular}"
    else:
        valor = f"{ganancias.formato_dinero(extra['valor'], moneda)} por {singular}"
    veces = f" × {extra['veces']}" if extra["veces"] > 1 else ""
    total = sum(ganancias.monto_extra(extra, p) for p in comision.precios)
    return f"+ {extra['nombre']}: {valor}{veces} = {ganancias.formato_dinero(total, moneda)}"


class EditorPrecios:
    """Campo de cantidad y un precio independiente para cada unidad o página."""

    def __init__(self, producto, precios=(0,)):
        self.producto = producto
        self.valores = [p / 100 for p in precios]
        self.activo = True
        self.cantidad = ui.number(value=len(self.valores), min=1, step=1, precision=0, on_change=self._cambiar_cantidad).classes("w-28")
        self.campos = ui.column().classes("w-full gap-1")
        self._dibujar()

    def _cambiar_cantidad(self, e):
        n = int(e.value or 0)
        if n < 1 or n == len(self.valores):
            return
        # las nuevas copian el precio de la última, porque casi siempre se repite
        self.valores = self.valores[:n] + [self.valores[-1]] * (n - len(self.valores))
        self._dibujar()

    def _dibujar(self):
        singular, plural = ganancias.UNIDAD[self.producto]
        self.cantidad.props(f'label="{plural.capitalize()}"')
        self.campos.clear()
        with self.campos:
            for i, valor in enumerate(self.valores):
                guardar = lambda e, i=i: self.valores.__setitem__(i, e.value)
                campo = ui.number(f"Precio {singular} {i + 1}", value=valor, min=0, step=0.01, on_change=guardar).classes("w-full")
                campo.set_enabled(self.activo)

    def cambiar_producto(self, producto):
        self.producto = producto
        self._dibujar()

    def desactivar(self):
        self.activo = False
        self.cantidad.disable()
        self._dibujar()

    def reiniciar(self):
        self.valores = [0]
        self.cantidad.value = 1
        self._dibujar()

    def precios(self):
        """Precios en centavos (lanza ValueError si alguno es inválido)."""
        return [ganancias.a_centavos(v or 0) for v in self.valores]


class CampoContacto:  # Historia 21
    def __init__(self, campo_cliente, cliente=None, limpiar=True):
        guardado = clientes.buscar(cliente) if cliente else None
        self.limpiar = limpiar
        self.autollenado = None
        with ui.row().classes("w-full no-wrap"):
            self.plataforma = ui.select(clientes.PLATAFORMAS, label="Contacto (opcional)", value=None, clearable=True).classes("w-48")
            self.contacto = ui.input("Usuario, correo o número", value="").classes("grow")
        if guardado and guardado.tiene_contacto():
            self._llenar(guardado)
        campo_cliente.on_value_change(self._cambiar_cliente)

    def _llenar(self, guardado):
        self.plataforma.value, self.contacto.value = guardado.plataforma, guardado.contacto
        self.autollenado = (guardado.plataforma, guardado.contacto)

    def _cambiar_cliente(self, e):
        guardado = clientes.buscar(e.value or "")
        if guardado and guardado.tiene_contacto():
            self._llenar(guardado)
        elif self.limpiar and self.autollenado == self.valores():
            self.reiniciar()

    def valores(self):
        return self.plataforma.value, self.contacto.value

    def reiniciar(self):
        self.plataforma.value, self.contacto.value = None, ""
        self.autollenado = None


def montos(por_moneda):
    """{"MXN": 1000, "USD": 500} -> "$10.00 + US$5.00" """
    return " + ".join(ganancias.formato_dinero(v, m) for m, v in por_moneda.items()) or ganancias.formato_dinero(0)


# Sin animaciones: etiquetas de los campos fijas arriba y sin transiciones
for elemento in (ui.input, ui.number, ui.select, ui.date_input):
    elemento.default_props("stack-label")
ui.add_css("*, *::before, *::after { transition: none !important; animation: none !important; }")


if not ganancias.todas():
    datos_prueba.cargar()

meses_comisiones = ganancias.meses()
mes_visible = meses_comisiones[0] if meses_comisiones else POR_COBRAR
mes_gastos = None  # mes elegido en Gastos
mes_gestion = None  # mes elegido en Gestión mensual


with ui.column().classes("max-w-2xl mx-auto p-4 w-full"):

    with ui.row().classes("w-full no-wrap"):
        boton_comisiones = ui.button("Comisiones", on_click=lambda: mostrar("comisiones")).classes("grow")
        boton_gastos = ui.button("Gastos", on_click=lambda: mostrar("gastos")).classes("grow")
        boton_gestion = ui.button("Gestión mensual", on_click=lambda: mostrar("gestion")).classes("grow")
        boton_clientes = ui.button("Clientes", on_click=lambda: mostrar("clientes")).classes("grow")  # Historia 27

    # ---------- Sección Comisiones ----------
    with ui.column().classes("w-full") as seccion_comisiones:

        ui.label("Comisiones").classes("text-3xl")

        COLOR_ALERTA = {"vencida": "text-red-700", "hoy": "text-orange-600", "proxima": "text-amber-700"}  # Historia 26

        contenedor_aviso = ui.column().classes("w-full")

        def aviso_fechas():
            avisos = alertas.proximas()
            contenedor_aviso.clear()
            with contenedor_aviso, ui.card().classes("w-full bg-amber-50" if avisos else "w-full"):
                with ui.row().classes("w-full items-center justify-between no-wrap"):
                    ui.label("⚠ Fechas límite próximas" if avisos else "Sin fechas límite próximas").classes("font-bold" if avisos else "text-sm text-gray-500")
                    with ui.row().classes("items-center gap-2 no-wrap"):
                        campo_dias = ui.number("Días de anticipación", value=alertas.dias_anticipacion(), min=0, max=alertas.DIAS_MAXIMO, step=1, precision=0).props("dense").classes("w-36")
                        ui.button("Aplicar", on_click=lambda: guardar_dias(campo_dias.value)).props("dense size=sm")
                for c, dias in avisos:
                    with ui.row().classes(f"w-full items-center gap-2 no-wrap {COLOR_ALERTA[alertas.nivel(dias)]}"):
                        ui.label(alertas.texto(dias)).classes("font-semibold whitespace-nowrap")
                        ui.label(f"#{c.folio}").classes("text-xs text-gray-400")
                        ui.label(f"{c.nombre} ({c.cliente})").classes("text-sm")
                        ui.label(f"· {ganancias.ESTADOS[c.estado]}").classes("text-sm text-gray-500")

        def guardar_dias(valor):
            try:
                dias = alertas.cambiar_dias_anticipacion(valor)
            except ValueError as error:
                ui.notify(str(error), type="warning")
                return
            ui.notify(f"Te avisaré con {dias} días de anticipación", type="positive")
            historial.refresh()

        with ui.card().classes("w-full"):
            nombre = ui.input("Nombre de la comisión").classes("w-full")
            cliente = ui.input("Nombre del cliente", autocomplete=clientes.nombres()).classes("w-full")
            contacto = CampoContacto(cliente)  # Historia 21
            with ui.row().classes("w-full no-wrap"):
                producto = ui.select(list(ganancias.PRODUCTOS), label="Producto", value="Ilustración").classes("grow")
                variante = ui.select(ganancias.PRODUCTOS["Ilustración"], label="Variante", value=ganancias.PRODUCTOS["Ilustración"][0]).classes("grow")
            moneda = ui.select(ganancias.MONEDAS, label="Moneda", value="MXN").classes("w-24")
            precios = EditorPrecios("Ilustración")  # cantidad + un precio por unidad

            def cambiar_producto(e):
                """Ajusta variantes y etiquetas: la ilustración va por unidades, el cómic por páginas."""
                variante.set_options(ganancias.PRODUCTOS[e.value], value=ganancias.PRODUCTOS[e.value][0])
                precios.cambiar_producto(e.value)

            producto.on_value_change(cambiar_producto)
            fecha_limite = ui.date_input("Fecha límite (opcional)", value="").classes("w-full")
            fecha_pago = ui.date_input("Fecha de pago (vacía si aún no paga)", value="").classes("w-full")
            metodo_pago = ui.select(ganancias.METODO_PAGO, label="Método de pago (si ya pagó)", value=None).classes("w-full")
            tiempo = ui.input("Tiempo que tomó (HH:MM, opcional)").classes("w-full")

            async def registrar():
                boton_registrar.disable()  # la consulta al DOF puede tardar
                try:
                    datos = (nombre.value, cliente.value, producto.value, variante.value, precios.precios(), fecha_limite.value, fecha_pago.value, moneda.value, tiempo.value, metodo_pago.value)
                    clientes.validar_contacto(*contacto.valores())  # Historia 21
                    comision = await run.io_bound(ganancias.registrar, *datos)
                    clientes.guardar_contacto(comision.cliente, *contacto.valores())
                except ValueError as error:
                    ui.notify(str(error), type="warning")
                    return
                finally:
                    boton_registrar.enable()
                global mes_visible
                mes_visible = comision.mes(ganancias.criterio()) or SIN_FECHA  # donde quedó
                ui.notify(f"Comisión registrada con folio {comision.folio}", type="positive")
                nombre.value = ""
                cliente.value = ""
                contacto.reiniciar()  # Historia 21
                cliente.set_autocomplete(clientes.nombres())
                precios.reiniciar()
                moneda.value = "MXN"
                fecha_limite.value = ""
                fecha_pago.value = ""
                tiempo.value = ""
                metodo_pago.value = None
                historial.refresh()

            boton_registrar = ui.button("Registrar", on_click=registrar).classes("w-full")

        @ui.refreshable
        def historial():
            def cambiar_mes(e):
                global mes_visible
                mes_visible = e.value
                historial.refresh()

            def cambiar_criterio(e):
                ganancias.cambiar_criterio(e.value)
                historial.refresh()

            cuenta = ganancias.pendientes()  # por hacer y por cobrar
            aviso_fechas()  # Historia 26
            alerta_de = {c.folio: d for c, d in alertas.proximas()}
            guardados = clientes.contactos()  # Historia 21
            ui.label(f"Pendientes por hacer: {cuenta['por_hacer']}    " f"Pendientes por cobrar: {cuenta['por_cobrar']}")

            ui.label("Agrupar por:")
            ui.radio(ganancias.CRITERIOS, value=ganancias.criterio(), on_change=cambiar_criterio).props("inline")

            def mostrar_pestana(pestana, mostrar):
                ganancias.mostrar_pestana(pestana, mostrar)
                historial.refresh()

            pestanas = ganancias.pestanas()
            with ui.row():
                ui.checkbox("Mostrar comisiones Por cobrar", value=pestanas["por_cobrar"], on_change=lambda e: mostrar_pestana("por_cobrar", e.value))
                ui.checkbox("Mostrar comisiones Completadas", value=pestanas["completadas"], on_change=lambda e: mostrar_pestana("completadas", e.value))
                ui.checkbox("Mostrar comisiones Pendientes", value=pestanas["pendientes"], on_change=lambda e: mostrar_pestana("pendientes", e.value))

            global mes_visible
            criterio = ganancias.criterio()
            opciones = {}
            if ganancias.sin_mes():  # ej. sin fecha límite; con "pago" incluye canceladas sin pagar
                opciones[SIN_FECHA] = f"Sin {ganancias.CRITERIOS[criterio].lower()}"
            if pestanas["por_cobrar"]:
                opciones[POR_COBRAR] = "Por cobrar"
            if pestanas["completadas"]:
                opciones[COMPLETAS] = "Completadas"
            if pestanas["pendientes"]:
                opciones[PENDIENTES] = "Pendientes"
            opciones |= {m: titulo(m) for m in ganancias.meses()}
            if mes_visible not in opciones:  # la pestaña se ocultó o el mes se quedó vacío
                mes_visible = next(iter(opciones), None)
            if opciones:
                with ui.element("div").classes("w-full overflow-x-auto"):
                    ui.toggle(opciones, value=mes_visible, on_change=cambiar_mes).props("no-wrap")

            if mes_visible is None:
                ui.label("No hay comisiones registradas").classes("text-gray-500")
                comisiones = []
            elif mes_visible == COMPLETAS:
                comisiones = ganancias.completadas()
            elif mes_visible == PENDIENTES:
                comisiones = ganancias.por_hacer()
            elif mes_visible == POR_COBRAR:
                comisiones = ganancias.por_cobrar()
                adeudos = ganancias.adeudos_por_cliente()
                if adeudos:
                    with ui.card().classes("w-full bg-amber-50"):
                        ui.label("Clientes que te deben").classes("font-bold")
                        for cliente_deudor, deuda in adeudos.items():
                            with ui.row().classes("w-full justify-between"):
                                with ui.column().classes("gap-0"):
                                    ui.label(cliente_deudor)
                                    ui.label(clientes.contacto_de(cliente_deudor, guardados)).classes("text-xs text-gray-500")  # Historia 21
                                ui.label(montos(deuda))
            elif mes_visible == SIN_FECHA:
                comisiones = ganancias.sin_mes()
            else:
                comisiones = ganancias.del_mes(mes_visible)

            for c in comisiones:
                with ui.card().classes(f"w-full {COLOR_ESTADO[c.estado]}"):
                    with ui.row().classes("w-full items-center justify-between no-wrap"):
                        with ui.column().classes("gap-0 min-w-0 shrink"):
                            ui.label(f"#{c.folio}").classes("text-xs text-gray-400")
                            ui.label(c.nombre).classes("font-bold")
                            ui.label(c.cliente).classes("text-sm text-gray-500")
                            ui.label(clientes.contacto_de(c.cliente, guardados)).classes("text-xs text-gray-400")  # Historia 21
                            ui.label(f"{c.producto} · {c.variante}").classes("text-sm")
                            ui.select(ganancias.ESTADOS, value=c.estado, on_change=lambda e, c=c: cambiar_estado(c, e.value)).props("dense")
                        with ui.column().classes("gap-0 text-sm text-gray-500 shrink-0 whitespace-nowrap"):
                            if c.fecha_limite:
                                ui.label(f"Fecha límite: {c.fecha_limite}")
                            if c.folio in alerta_de:  # Historia 26
                                ui.label(f"⚠ {alertas.texto(alerta_de[c.folio])}").classes(f"font-semibold {COLOR_ALERTA[alertas.nivel(alerta_de[c.folio])]}")
                            if c.pagada():
                                ui.label(f"Fecha de pago: {c.fecha_pago}")
                                ui.label(f"Método: {c.metodo_pago or 'Sin especificar'}")
                            else:
                                ui.label("Sin pagar")
                            campo_tiempo = ui.input("Tiempo (HH:MM)", value=ganancias.formato_tiempo(c.tiempo)).props("dense").classes("w-28")
                            campo_tiempo.on("blur", lambda e, c=c, campo=campo_tiempo: guardar_tiempo(c, campo.value))
                        with ui.column().classes("gap-0 items-end"):
                            ui.label(ganancias.formato_dinero(c.precio, c.moneda)).classes("text-lg whitespace-nowrap")
                            if c.cantidad > 1 or c.extras:
                                singular, plural = ganancias.UNIDAD[c.producto]
                                lista = " + ".join(ganancias.formato_dinero(p, c.moneda) for p in c.precios)
                                detalle = f"{c.cantidad} {plural if c.cantidad > 1 else singular}: {lista}"
                                if c.extras:
                                    detalle += f" + {ganancias.formato_dinero(c.total_extras(), c.moneda)} extras"
                                ui.label(detalle).classes("text-xs text-gray-500")
                            if c.pagada() and c.moneda != "MXN":
                                ui.label(f"= {ganancias.formato_dinero(c.monto_mxn())} MXN").classes("text-sm")
                                ui.label(f"TC {c.tipo_cambio} (DOF {c.fecha_tipo_cambio})").classes("text-xs text-gray-400")
                            if c.pagada():
                                imp_est = gastos.calcular_impuesto(c.monto_mxn())
                                ui.label(f"Impuesto ({gastos.tasa_impuesto():g}%): {gastos.formato_dinero(imp_est)} · Neto: {gastos.formato_dinero(c.monto_mxn() - imp_est)}").classes("text-xs text-gray-500")
                                ui.button("Quitar pago", on_click=lambda c=c: quitar_pago(c)).props("flat dense size=sm")
                            else:
                                ui.button("Marcar pagada", on_click=lambda c=c: dialogo_pago(c)).props("dense size=sm")

                    # Costos extra
                    for i, extra in enumerate(c.extras):
                        with ui.row().classes("items-center gap-2"):
                            ui.label(describir_extra(extra, c)).classes("text-sm")
                            if not c.pagada():
                                ui.button("Editar", on_click=lambda c=c, i=i: dialogo_extra(c, i)).props("flat dense size=sm")  # Historia 18
                                ui.button("Quitar", on_click=lambda c=c, i=i: quitar_extra(c, i)).props("flat dense size=sm")
                    with ui.row().classes("gap-1"):
                        if not c.pagada():
                            ui.button("Agregar extra", on_click=lambda c=c: dialogo_extra(c)).props("flat dense size=sm")
                        ui.button("Editar", on_click=lambda c=c: dialogo_editar(c)).props("flat dense size=sm")
                        ui.button("Eliminar", on_click=lambda c=c: dialogo_eliminar(c)).props("flat dense size=sm color=negative")

            pendientes = [c for c in comisiones if c.por_cobrar()]
            resumen = f"Total: {len(comisiones)} comisiones"
            if pendientes:
                resumen += f", por cobrar {montos(ganancias.totales_por_moneda(pendientes))}"
            ui.label(resumen).classes("text-gray-600")

        def dialogo_editar(comision):
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"Editar #{comision.folio}")
                e_nombre = ui.input("Nombre de la comisión", value=comision.nombre)
                e_cliente = ui.input("Nombre del cliente", value=comision.cliente, autocomplete=clientes.nombres())
                e_contacto = CampoContacto(e_cliente, comision.cliente, limpiar=False)  # Historia 21
                e_producto = ui.select(list(ganancias.PRODUCTOS), label="Producto", value=comision.producto)
                e_variante = ui.select(ganancias.PRODUCTOS[comision.producto], label="Variante", value=comision.variante)
                e_moneda = ui.select(ganancias.MONEDAS, label="Moneda", value=comision.moneda)
                e_precios = EditorPrecios(comision.producto, comision.precios)

                def cambiar_producto(e):
                    e_variante.set_options(ganancias.PRODUCTOS[e.value], value=ganancias.PRODUCTOS[e.value][0])
                    e_precios.cambiar_producto(e.value)

                e_producto.on_value_change(cambiar_producto)
                e_limite = ui.date_input("Fecha límite (opcional)", value=comision.fecha_limite or "")
                if comision.pagada():  # el total en pesos quedó fijo al pagar
                    e_moneda.disable()
                    e_precios.desactivar()
                    ui.label("Ya está pagada: quita el pago para cambiar precios, cantidad o moneda").classes("text-xs text-gray-500")
                    e_fecha_pago = ui.date_input("Fecha de pago", value=comision.fecha_pago)  # Historia 18
                    e_metodo = ui.select(ganancias.METODO_PAGO, label="Método de pago", value=comision.metodo_pago).classes("w-full")
                    if comision.moneda != "MXN":
                        ui.label("Si cambias la fecha de pago se vuelve a consultar el tipo de cambio del DOF").classes("text-xs text-gray-500")

                async def guardar():
                    boton_guardar.disable()
                    try:
                        datos = (e_nombre.value, e_cliente.value, e_producto.value, e_variante.value, e_precios.precios(), e_moneda.value, e_limite.value)
                        pago = (e_fecha_pago.value, e_metodo.value) if comision.pagada() else (None, None)
                        clientes.validar_contacto(*e_contacto.valores())  # Historia 21
                        actualizada = await run.io_bound(ganancias.editar, comision.folio, *datos, *pago)
                        clientes.guardar_contacto(actualizada.cliente, *e_contacto.valores())
                    except ValueError as error:
                        ui.notify(str(error), type="warning")
                        return
                    finally:
                        boton_guardar.enable()
                    dialogo.close()
                    ui.notify(f"#{comision.folio} actualizada", type="positive")
                    historial.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    boton_guardar = ui.button("Guardar", on_click=guardar)
            dialogo.open()

        def dialogo_eliminar(comision):
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"¿Eliminar \"{comision.nombre}\" (#{comision.folio})?")
                aviso = "Se borra por completo y no se puede deshacer. Si la comisión sí existió pero no se hizo, mejor cámbiala a Cancelado."
                ui.label(aviso).classes("text-sm text-gray-500")
                impuesto = gastos.impuesto_registrado(comision.folio)  # Historia 18
                if impuesto:
                    ui.label(f"También se borrará su impuesto registrado en Gastos (#{impuesto.folio}).").classes("text-sm text-gray-500")

                def confirmar():
                    ganancias.eliminar(comision.folio)
                    dialogo.close()
                    ui.notify(f"#{comision.folio} eliminada")
                    historial.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    ui.button("Eliminar", on_click=confirmar).props("color=negative")
            dialogo.open()

        def dialogo_extra(comision, indice=None):
            actual = comision.extras[indice] if indice is not None else {"nombre": "", "tipo": "fijo", "valor": None, "veces": 1}  # Historia 18
            valor_actual = actual["valor"] / 100 if actual["tipo"] == "fijo" and actual["valor"] is not None else actual["valor"]
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"Costo extra para \"{comision.nombre}\" (se suma a cada {ganancias.UNIDAD[comision.producto][0]})")
                nombre_extra = ui.input("Nombre (ej. Personaje extra)", value=actual["nombre"])
                tipo_extra = ui.select(ganancias.TIPOS_EXTRA, label="Tipo", value=actual["tipo"])
                valor_extra = ui.number(f"Monto ({comision.moneda}) o porcentaje", value=valor_actual, min=0)
                veces_extra = ui.number("Veces (c/u)", value=actual["veces"], min=1, step=1, precision=0)

                def confirmar():
                    try:
                        valor = valor_extra.value or 0
                        if tipo_extra.value == "fijo":
                            valor = ganancias.a_centavos(valor)
                        elif float(valor).is_integer():
                            valor = int(valor)
                        else:
                            raise ValueError("El porcentaje debe ser un número entero")
                        datos = (nombre_extra.value, tipo_extra.value, valor, int(veces_extra.value or 0))
                        if indice is None:
                            ganancias.agregar_extra(comision.folio, *datos)
                        else:
                            ganancias.editar_extra(comision.folio, indice, *datos)
                    except ValueError as error:
                        ui.notify(str(error), type="warning")
                        return
                    dialogo.close()
                    historial.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    ui.button("Agregar" if indice is None else "Guardar", on_click=confirmar)
            dialogo.open()

        def quitar_extra(comision, indice):
            try:
                ganancias.quitar_extra(comision.folio, indice)
            except ValueError as error:
                ui.notify(str(error), type="warning")
                return
            historial.refresh()

        def dialogo_pago(comision):
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"¿Cuándo pagó {comision.cliente} \"{comision.nombre}\"?")
                fecha = ui.date_input("Fecha de pago", value=date.today().isoformat())
                metodo = ui.select(ganancias.METODO_PAGO, label="Método de pago").classes("w-full")
                if comision.moneda != "MXN":
                    ui.label("Se usará el tipo de cambio del DOF del día anterior al pago").classes("text-xs text-gray-500")

                async def confirmar():
                    boton_confirmar.disable()
                    try:
                        await run.io_bound(ganancias.marcar_pagada, comision.folio, fecha.value, metodo.value)
                    except ValueError as error:
                        ui.notify(str(error), type="warning")
                        return
                    finally:
                        boton_confirmar.enable()
                    dialogo.close()
                    ui.notify(f"#{comision.folio} marcada como pagada", type="positive")
                    historial.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    boton_confirmar = ui.button("Confirmar", on_click=confirmar)
            dialogo.open()

        def guardar_tiempo(comision, valor):
            if (valor or "").strip() == ganancias.formato_tiempo(comision.tiempo):
                return  # no cambió
            try:
                ganancias.registrar_tiempo(comision.folio, valor)
            except ValueError as error:
                ui.notify(str(error), type="warning")
                return
            ui.notify(f"Tiempo de #{comision.folio} guardado")
            historial.refresh()

        def cambiar_estado(comision, estado):
            ganancias.cambiar_estado(comision.folio, estado)
            historial.refresh()

        def quitar_pago(comision):
            impuesto = gastos.impuesto_registrado(comision.folio)  # Historia 18
            ganancias.quitar_pago(comision.folio)
            ui.notify(f"#{comision.folio} regresó a por cobrar" + (f" y se quitó su impuesto de Gastos (#{impuesto.folio})" if impuesto else ""))
            historial.refresh()

        historial()

    # ---------- Sección Gastos ----------
    with ui.column().classes("w-full") as seccion_gastos:

        ui.label("Gastos").classes("text-3xl")

        with ui.card().classes("w-full"):
            concepto_gasto = ui.input("Concepto del gasto").classes("w-full")
            monto_gasto = ui.number("Monto (MXN)", value=0, min=0, step=0.01).classes("w-full")
            fecha_gasto = ui.date_input("Fecha del gasto", value=date.today().isoformat()).classes("w-full")
            es_fijo = ui.checkbox("Gasto fijo mensual (se repite cada mes, ej. suscripción)", value=False)

            def registrar_gasto():
                try:
                    centavos = gastos.a_centavos(monto_gasto.value or 0)
                    gasto = gastos.registrar(concepto_gasto.value, centavos, fecha_gasto.value, fijo=es_fijo.value)
                except ValueError as error:
                    ui.notify(str(error), type="warning")
                    return
                global mes_gastos
                mes_gastos = gasto.mes()
                ui.notify(f"Gasto registrado con folio {gasto.folio}", type="positive")
                concepto_gasto.value = ""
                monto_gasto.value = 0
                fecha_gasto.value = date.today().isoformat()
                es_fijo.value = False
                historial_gastos.refresh()

            ui.button("Registrar gasto", on_click=registrar_gasto).classes("w-full")

        @ui.refreshable
        def historial_gastos():
            def cambiar_mes_gasto(e):
                global mes_gastos
                mes_gastos = e.value
                historial_gastos.refresh()

            global mes_gastos
            general = gastos.resumen()
            ui.label(f"Gastos registrados: {general['cantidad']}    Egresos acumulados: {gastos.formato_dinero(general['total'])} MXN")

            activos_fijos = gastos.fijos()
            if activos_fijos:
                with ui.card().classes("w-full bg-blue-50"):
                    ui.label("Gastos fijos mensuales activos").classes("font-bold")
                    for f in activos_fijos:
                        with ui.row().classes("w-full items-center justify-between"):
                            ui.label(f"{f.concepto} (día {f.dia} de cada mes, desde {titulo(f.mes_inicio)})")
                            with ui.row().classes("items-center gap-2"):
                                ui.label(gastos.formato_dinero(f.monto))
                                ui.button("Editar", on_click=lambda f=f: dialogo_editar_fijo(f)).props("flat dense size=sm")  # Historia 18
                                ui.button("Dejar de repetir", on_click=lambda f=f: desactivar_gasto_fijo(f)).props("flat dense size=sm color=negative")
                                ui.button("Eliminar", on_click=lambda f=f: dialogo_eliminar_fijo(f)).props("flat dense size=sm color=negative")

            meses_pagos = {c.mes_pago() for c in ganancias.todas() if c.pagada()}
            meses = sorted(set(gastos.meses()) | meses_pagos, reverse=True)
            if not meses:
                ui.label("No hay gastos ni pagos registrados").classes("text-gray-500")
                return
            if mes_gastos not in meses:
                mes_gastos = meses[0]
            with ui.element("div").classes("w-full overflow-x-auto"):
                ui.toggle({m: titulo(m) for m in meses}, value=mes_gastos, on_change=cambiar_mes_gasto).props("no-wrap")

            # Cálculo y registro de impuestos por comisión pagada en el mes
            tasa_actual = gastos.tasa_impuesto()
            desgloses_imp = gastos.impuestos_del_mes(mes_gastos)
            with ui.card().classes("w-full bg-amber-50"):
                with ui.row().classes("w-full items-center justify-between no-wrap"):
                    ui.label("Impuestos del pago de comisiones").classes("font-bold")
                    with ui.row().classes("items-center gap-2 no-wrap"):
                        campo_tasa = ui.number("Tasa (%)", value=tasa_actual, min=0.1, max=100, step=0.5).props("dense").classes("w-24")
                        ui.button("Aplicar %", on_click=lambda: guardar_tasa_impuesto(campo_tasa.value)).props("dense size=sm")

                if not desgloses_imp:
                    ui.label("No hay comisiones cobradas en este mes.").classes("text-sm text-gray-500")
                else:
                    res_imp = gastos.resumen_impuestos_mes(mes_gastos)
                    ui.label(
                        f"Bruto cobrado: {gastos.formato_dinero(res_imp['bruto'])} · "
                        f"Impuesto ({tasa_actual:g}%): {gastos.formato_dinero(res_imp['impuesto'])} · "
                        f"Neto: {gastos.formato_dinero(res_imp['neto'])}"
                    ).classes("text-sm font-semibold")
                    for d in desgloses_imp:
                        com = d["comision"]
                        g_reg = d["gasto_registrado"]
                        with ui.row().classes("w-full items-center justify-between no-wrap"):
                            with ui.column().classes("gap-0 min-w-0 shrink"):
                                ui.label(f"{com.nombre} ({com.cliente}) · Pago: {com.fecha_pago}").classes("text-sm font-medium")
                                ui.label(
                                    f"Bruto: {gastos.formato_dinero(d['bruto'])}  |  "
                                    f"Impuesto: {gastos.formato_dinero(d['impuesto'])}  |  "
                                    f"Neto: {gastos.formato_dinero(d['neto'])}"
                                ).classes("text-xs text-gray-600")
                            if g_reg and g_reg.monto == d["impuesto"]:
                                ui.label(f"Registrado (#{g_reg.folio})").classes("text-xs text-green-700 font-semibold whitespace-nowrap")
                            else:
                                texto_btn = "Actualizar gasto" if g_reg else "Registrar impuesto"
                                ui.button(texto_btn, on_click=lambda f=com.folio: registrar_impuesto(f)).props("dense size=sm")

            lista_gastos = gastos.del_mes(mes_gastos)
            for g in lista_gastos:
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-center justify-between no-wrap"):
                        with ui.column().classes("gap-0 min-w-0 shrink"):
                            ui.label(f"#{g.folio}").classes("text-xs text-gray-400")
                            ui.label(g.concepto).classes("font-bold")
                            etiqueta_fecha = f"Fecha: {g.fecha}"
                            if g.fijo:
                                etiqueta_fecha += " · Gasto fijo mensual"
                            elif g.folio_comision:
                                etiqueta_fecha += " · Impuesto de comisión"
                            ui.label(etiqueta_fecha).classes("text-sm text-gray-500")
                        with ui.column().classes("gap-0 items-end"):
                            ui.label(gastos.formato_dinero(g.monto)).classes("text-lg whitespace-nowrap")
                            with ui.row().classes("gap-1"):
                                ui.button("Editar", on_click=lambda g=g: dialogo_editar_gasto(g)).props("flat dense size=sm")
                                ui.button("Eliminar", on_click=lambda g=g: dialogo_eliminar_gasto(g)).props("flat dense size=sm color=negative")

            datos_mes = gastos.resumen(lista_gastos)
            ui.label(f"Total del mes: {datos_mes['cantidad']} gastos, {gastos.formato_dinero(datos_mes['total'])} MXN").classes("text-gray-600")

        def guardar_tasa_impuesto(valor):
            try:
                nueva = gastos.cambiar_tasa_impuesto(valor)
            except ValueError as error:
                ui.notify(str(error), type="warning")
                return
            ui.notify(f"Tasa de impuesto actualizada a {nueva:g}%", type="positive")
            historial_gastos.refresh()
            historial.refresh()

        def registrar_impuesto(folio_comision):
            try:
                gasto = gastos.registrar_impuesto_comision(folio_comision)
            except ValueError as error:
                ui.notify(str(error), type="warning")
                return
            ui.notify(f"Impuesto registrado en gastos (#{gasto.folio})", type="positive")
            historial_gastos.refresh()

        def desactivar_gasto_fijo(fijo):
            gastos.cancelar_fijo(fijo.folio)
            ui.notify(f"\"{fijo.concepto}\" ya no se repetirá en los próximos meses")
            historial_gastos.refresh()

        # Historia 18
        def dialogo_editar_fijo(fijo):
            cargos = gastos.cargos_de_fijo(fijo.folio)
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"Editar gasto fijo \"{fijo.concepto}\"")
                e_concepto = ui.input("Concepto del gasto", value=fijo.concepto)
                e_monto = ui.number("Monto mensual (MXN)", value=fijo.monto / 100, min=0, step=0.01)
                e_dia = ui.number("Día de cobro (1 a 31)", value=fijo.dia, min=1, max=31, step=1, precision=0)
                e_generados = ui.checkbox(f"Aplicar también a los {len(cargos)} cargos ya generados", value=False)
                ui.label("Si no la marcas, el cambio solo aplica a los meses que vienen").classes("text-xs text-gray-500")

                def guardar():
                    try:
                        centavos = gastos.a_centavos(e_monto.value or 0)
                        gastos.editar_fijo(fijo.folio, e_concepto.value, centavos, int(e_dia.value or 0), aplicar_generados=e_generados.value)
                    except ValueError as error:
                        ui.notify(str(error), type="warning")
                        return
                    dialogo.close()
                    ui.notify(f"Gasto fijo \"{e_concepto.value.strip()}\" actualizado", type="positive")
                    historial_gastos.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    ui.button("Guardar", on_click=guardar)
            dialogo.open()

        def dialogo_eliminar_fijo(fijo):
            cargos = gastos.cargos_de_fijo(fijo.folio)
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"¿Eliminar el gasto fijo \"{fijo.concepto}\"?")
                ui.label("Ya no se repetirá y no se puede deshacer.").classes("text-sm text-gray-500")
                e_generados = ui.checkbox(f"Borrar también sus {len(cargos)} cargos ya generados", value=False)

                def confirmar():
                    gastos.eliminar_fijo(fijo.folio, eliminar_generados=e_generados.value)
                    dialogo.close()
                    ui.notify(f"Gasto fijo \"{fijo.concepto}\" eliminado")
                    historial_gastos.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    ui.button("Eliminar", on_click=confirmar).props("color=negative")
            dialogo.open()

        def dialogo_editar_gasto(gasto):
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"Editar gasto #{gasto.folio}")
                e_concepto = ui.input("Concepto del gasto", value=gasto.concepto)
                e_monto = ui.number("Monto (MXN)", value=gasto.monto / 100, min=0, step=0.01)
                e_fecha = ui.date_input("Fecha del gasto", value=gasto.fecha)

                def guardar():
                    try:
                        centavos = gastos.a_centavos(e_monto.value or 0)
                        actualizado = gastos.editar(gasto.folio, e_concepto.value, centavos, e_fecha.value)
                    except ValueError as error:
                        ui.notify(str(error), type="warning")
                        return
                    global mes_gastos
                    mes_gastos = actualizado.mes()
                    dialogo.close()
                    ui.notify(f"Gasto #{gasto.folio} actualizado", type="positive")
                    historial_gastos.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    ui.button("Guardar", on_click=guardar)
            dialogo.open()

        def dialogo_eliminar_gasto(gasto):
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"¿Eliminar el gasto \"{gasto.concepto}\" (#{gasto.folio})?")
                ui.label("Se borra por completo y no se puede deshacer.").classes("text-sm text-gray-500")

                def confirmar():
                    gastos.eliminar(gasto.folio)
                    dialogo.close()
                    ui.notify(f"Gasto #{gasto.folio} eliminado")
                    historial_gastos.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    ui.button("Eliminar", on_click=confirmar).props("color=negative")
            dialogo.open()

        historial_gastos()

    # ---------- Sección Gestión mensual ----------
    with ui.column().classes("w-full") as seccion_gestion:

        ui.label("Gestión mensual").classes("text-3xl")

        def tarjeta_meta(mes):
            """Historia 11: definir la meta de ganancias mensual y ver cuánto falta en el mes."""
            meta = gestionmensual.meta_mensual()
            with ui.card().classes("w-full"):
                ui.label("Meta mensual").classes("font-bold")
                with ui.row().classes("w-full items-center gap-2 no-wrap"):
                    campo_meta = ui.number("Meta de ganancias (MXN)", value=meta / 100 if meta else None, min=0, step=0.01).props("dense").classes("grow")
                    ui.button("Guardar", on_click=lambda: guardar_meta(campo_meta.value)).props("dense size=sm")
                    if meta:
                        ui.button("Quitar", on_click=quitar_meta).props("flat dense size=sm color=negative")
                if meta is None:
                    ui.label("Aún no has definido una meta mensual").classes("text-sm text-gray-500")
                    return
                falta = gestionmensual.falta_para_meta(mes)
                if falta == 0:
                    ui.label(f"¡Meta de {titulo(mes)} alcanzada! ({ganancias.formato_dinero(meta)} MXN)").classes("font-bold text-green-700")
                else:
                    ui.label(f"Te faltan {ganancias.formato_dinero(falta)} MXN para tu meta de {ganancias.formato_dinero(meta)} MXN en {titulo(mes)}")

        def guardar_meta(valor):
            try:
                meta = gestionmensual.cambiar_meta_mensual(ganancias.a_centavos(valor or 0))
            except ValueError as error:
                ui.notify(str(error).replace("Precio", "Monto").replace("precio", "monto"), type="warning")
                return
            ui.notify(f"Meta mensual guardada: {ganancias.formato_dinero(meta)} MXN", type="positive")
            gestion.refresh()

        def quitar_meta():
            gestionmensual.quitar_meta_mensual()
            ui.notify("Meta mensual eliminada")
            gestion.refresh()

        def tarjeta_gasto_maximo(mes):
            """Historia 33: definir el gasto máximo mensual y ver cuánto queda por gastar en el mes."""
            maximo = gestionmensual.gasto_maximo_mensual()
            with ui.card().classes("w-full"):
                ui.label("Gasto máximo mensual").classes("font-bold")
                with ui.row().classes("w-full items-center gap-2 no-wrap"):
                    campo_maximo = ui.number("Gasto máximo (MXN)", value=maximo / 100 if maximo else None, min=0, step=0.01).props("dense").classes("grow")
                    ui.button("Guardar", on_click=lambda: guardar_gasto_maximo(campo_maximo.value)).props("dense size=sm")
                    if maximo:
                        ui.button("Quitar", on_click=quitar_gasto_maximo).props("flat dense size=sm color=negative")
                if maximo is None:
                    ui.label("Aún no has definido un gasto máximo mensual").classes("text-sm text-gray-500")
                    return
                margen = gestionmensual.margen_de_gasto(mes)
                if margen >= 0:
                    ui.label(f"Te quedan {ganancias.formato_dinero(margen)} MXN por gastar de tu máximo de {ganancias.formato_dinero(maximo)} MXN en {titulo(mes)}")
                else:
                    ui.label(f"Te pasaste por {ganancias.formato_dinero(-margen)} MXN de tu máximo de {ganancias.formato_dinero(maximo)} MXN en {titulo(mes)}").classes("font-bold text-red-600")

        def guardar_gasto_maximo(valor):
            try:
                maximo = gestionmensual.cambiar_gasto_maximo_mensual(ganancias.a_centavos(valor or 0))
            except ValueError as error:
                ui.notify(str(error).replace("Precio", "Monto").replace("precio", "monto"), type="warning")
                return
            ui.notify(f"Gasto máximo mensual guardado: {ganancias.formato_dinero(maximo)} MXN", type="positive")
            gestion.refresh()

        def quitar_gasto_maximo():
            gestionmensual.quitar_gasto_maximo_mensual()
            ui.notify("Gasto máximo mensual eliminado")
            gestion.refresh()

        def comparacion_mes_anterior(mes):
            """Historia 34: balance del mes contra el del mes anterior."""
            datos = gestionmensual.comparar_meses(mes)
            dinero = ganancias.formato_dinero
            ui.label(f"Comparación con {titulo(datos['Mes Anterior'])}").classes("font-bold")
            ui.label(f"{titulo(mes)}: ganancias {dinero(datos['Ganancias Actual'])}, gastos {dinero(datos['Gastos Actual'])}, balance {dinero(datos['Balance Actual'])}")
            ui.label(f"{titulo(datos['Mes Anterior'])}: ganancias {dinero(datos['Ganancias Anterior'])}, gastos {dinero(datos['Gastos Anterior'])}, balance {dinero(datos['Balance Anterior'])}")
            signo = "+" if datos["Diferencia"] > 0 else ""
            ui.label(f"Diferencia: {signo}{dinero(datos['Diferencia'])} MXN · {datos['Resultado']}")

        def desglose_de_gastos(mes):
            """Historia 35: cuánto se fue en gastos fijos, personales e impuestos."""
            datos = gestionmensual.desglose_gastos(mes)
            dinero = ganancias.formato_dinero
            ui.label("Desglose de gastos").classes("font-bold")
            if datos["Total de Gastos del Mes"] == 0:
                ui.label("No hay gastos registrados en este mes").classes("text-sm text-gray-500")
                return
            ui.label(f"Fijos: {dinero(datos['Mis Gastos Fijos del Mes'])} ({datos['% Fijos']:g} %)")
            ui.label(f"Personales: {dinero(datos['Mis Gastos Personales del Mes'])} ({datos['% Personales']:g} %)")
            ui.label(f"Impuestos: {dinero(datos['Impuestos del Mes'])} ({datos['% Impuestos']:g} %)")

        def grafica_mensual():
            """Historia 24: ganancias y gastos de cada mes en barras, y el balance como línea (en pesos)."""
            resumen = gestionmensual.resumen_por_mes()
            def serie(nombre, tipo, clave):
                return {"name": nombre, "type": tipo, "data": [round(r[clave] / 100, 2) for r in resumen.values()]}
            ui.label("Ganancias y gastos por mes (MXN)").classes("font-bold")
            ui.echart({"animation": False, "tooltip": {"trigger": "axis"}, "legend": {}, "xAxis": {"type": "category", "data": [titulo(m) for m in resumen]}, "yAxis": {"type": "value"},
                "series": [serie("Ganancias", "bar", "Ganancias del Mes"), serie("Gastos", "bar", "Gastos del Mes"), serie("Balance", "line", "Balance del Mes")]}).classes("w-full h-72")

        @ui.refreshable
        def gestion():
            def cambiar_mes(e):
                global mes_gestion
                mes_gestion = e.value
                gestion.refresh()

            global mes_gestion
            meses = gestionmensual.meses()
            if not meses:
                ui.label("Aún no hay pagos ni gastos registrados").classes("text-gray-500")
                tarjeta_meta(date.today().strftime("%Y-%m"))
                return
            if mes_gestion not in meses:
                mes_gestion = meses[0]

            grafica_mensual()  # Historia 24

            with ui.element("div").classes("w-full overflow-x-auto"):
                ui.toggle({m: titulo(m) for m in meses}, value=mes_gestion, on_change=cambiar_mes).props("no-wrap")

            # Total de ganancias del mes (por fecha de pago)
            ui.label(f"Ganancia del mes: " f"{ganancias.formato_dinero(gestionmensual.ganancia_del_mes(mes_gestion))} MXN")
            ui.label(f"Gastos del mes: {gastos.formato_dinero(gestionmensual.gasto_del_mes(mes_gestion))} MXN")
            balance = gestionmensual.balance_del_mes(mes_gestion)
            color = "text-green-700" if balance > 0 else "text-red-600" if balance < 0 else "text-gray-500"
            ui.label(f"Balance del mes: {ganancias.formato_dinero(balance)} MXN").classes(f"font-bold {color}")

            tarjeta_meta(mes_gestion)  # Historia 11
            tarjeta_gasto_maximo(mes_gestion)  # Historia 33

            comparacion_mes_anterior(mes_gestion)  # Historia 34
            desglose_de_gastos(mes_gestion)  # Historia 35

            ui.label("Por método de pago:")
            for metodo, centavos in gestionmensual.por_metodo_pago(mes_gestion).items():
                ui.label(f"{metodo}: {ganancias.formato_dinero(centavos)}")

            ui.label("Pagos recibidos:")
            for c in gestionmensual.cobradas_en_mes(mes_gestion):
                ui.label(f"{c.fecha_pago}  {c.nombre} ({c.cliente})  " f"{ganancias.formato_dinero(c.monto_mxn())}")

            with ui.card().classes("w-full"):  # Historia 32
                ui.label("Lo más vendido").classes("font-bold")
                bloques = [(titulo(mes_gestion), "mes", estadisticas.mas_vendidos_mes(mes_gestion)),
                           (f"Todo {mes_gestion[:4]}", "año", estadisticas.mas_vendidos_anio(mes_gestion[:4]))]
                with ui.row().classes("w-full no-wrap items-start"):
                    for encabezado, periodo, datos in bloques:
                        with ui.column().classes("gap-0 grow basis-0"):
                            ui.label(encabezado).classes("font-medium")
                            if not datos["variantes"]:
                                ui.label(f"Sin comisiones registradas en este {periodo}").classes("text-sm text-gray-500")
                                continue
                            for lugar, variante, cantidad in datos["variantes"]:
                                ui.label(f"{lugar}. {variante}: {cantidad}")
                            por_producto = " · ".join(f"{producto} {cantidad}" for _, producto, cantidad in datos["productos"])
                            ui.label(f"Por producto: {por_producto}").classes("text-sm text-gray-500")

        gestion()

    # Historia 27
    with ui.column().classes("w-full") as seccion_clientes:

        ui.label("Clientes").classes("text-3xl")

        with ui.card().classes("w-full"):
            buscar_cliente = ui.input("Buscar cliente", on_change=lambda: lista_clientes.refresh()).props("clearable").classes("w-full")
            with ui.row().classes("w-full items-center no-wrap"):
                ui.label("Tipo:")
                with ui.element("div").classes("overflow-x-auto"):
                    tipo_cliente = ui.toggle(clientes.TIPOS, value=clientes.TODOS, on_change=lambda: lista_clientes.refresh()).props("no-wrap")
            orden_clientes = ui.select(clientes.ORDENES, label="Ordenar por", value="mayor", on_change=lambda: lista_clientes.refresh()).classes("w-64")

        @ui.refreshable
        def lista_clientes():
            fichas = clientes.directorio(tipo_cliente.value, orden_clientes.value, buscar_cliente.value or "")
            if not fichas:
                ui.label("No hay clientes que coincidan").classes("text-gray-500")
                return
            recibido = sum(f.recibido for f in fichas)
            impuestos = sum(f.impuestos for f in fichas)
            tasa = gastos.tasa_impuesto()
            ui.label(f"{len(fichas)} {'cliente' if len(fichas) == 1 else 'clientes'} · Recibido: {ganancias.formato_dinero(recibido)} MXN · Impuestos: {ganancias.formato_dinero(impuestos)}").classes("text-gray-600")

            for f in fichas:
                with ui.card().classes("w-full"):
                    with ui.row().classes("w-full items-start justify-between no-wrap"):
                        with ui.column().classes("gap-0 min-w-0 shrink"):
                            ui.label(f.nombre).classes("text-lg font-bold")
                            ui.label(f.contacto).classes("text-sm text-gray-500")
                            ui.label(f"Pago: {', '.join(f.metodos) or 'Sin especificar'} · Moneda: {', '.join(f.monedas) or '—'}").classes("text-sm")
                        with ui.column().classes("gap-1 items-end shrink-0"):
                            ui.badge(f.tipo).props("outline")
                            ui.label(f"{len(f.comisiones)} {'comisión' if len(f.comisiones) == 1 else 'comisiones'}").classes("text-sm text-gray-500")
                            ui.button("Editar contacto", on_click=lambda f=f: dialogo_contacto(f.nombre)).props("flat dense size=sm")
                    ui.separator()
                    with ui.grid(columns="auto 1fr").classes("gap-x-6 gap-y-0 text-sm"):
                        ui.label("Pagado")
                        ui.label(montos(f.pagado))
                        ui.label("Recibido")
                        ui.label(f"{ganancias.formato_dinero(f.recibido)} MXN")
                        ui.label("Impuestos")
                        ui.label(f"−{ganancias.formato_dinero(f.impuestos)} ({tasa:g} %)")
                        ui.label("Neto").classes("font-bold")
                        ui.label(f"{ganancias.formato_dinero(f.neto)} MXN").classes("font-bold")
                        if f.debe:
                            ui.label("Te debe").classes("text-amber-700")
                            ui.label(montos(f.debe)).classes("text-amber-700")
                    if f.comisiones:
                        with ui.expansion("Ver comisiones").props("dense").classes("w-full text-sm"):
                            for c in f.comisiones:
                                with ui.row().classes(f"w-full items-center justify-between no-wrap px-2 rounded {COLOR_ESTADO[c.estado]}"):
                                    ui.label(f"#{c.folio}").classes("text-xs text-gray-500 whitespace-nowrap")
                                    ui.label(c.nombre).classes("grow truncate")
                                    ui.label(ganancias.ESTADOS[c.estado]).classes("text-gray-600 whitespace-nowrap")
                                    ui.label(ganancias.formato_dinero(c.precio, c.moneda) + (" ✓" if c.pagada() else "")).classes("whitespace-nowrap")
                    else:
                        ui.label("Sin comisiones registradas").classes("text-sm text-gray-500")

        def dialogo_contacto(nombre_cliente):
            with ui.dialog() as dialogo, ui.card():
                ui.label(f"Contacto de {nombre_cliente}")
                campo_nombre = ui.input("Cliente", value=nombre_cliente).props("readonly")
                campo_contacto = CampoContacto(campo_nombre, nombre_cliente, limpiar=False)

                def guardar():
                    try:
                        clientes.guardar_contacto(nombre_cliente, *campo_contacto.valores())
                    except ValueError as error:
                        ui.notify(str(error), type="warning")
                        return
                    dialogo.close()
                    ui.notify(f"Contacto de {nombre_cliente} guardado", type="positive")
                    lista_clientes.refresh()
                    historial.refresh()

                with ui.row():
                    ui.button("Cancelar", on_click=dialogo.close).props("flat")
                    ui.button("Guardar", on_click=guardar)
            dialogo.open()

        lista_clientes()

    def mostrar(seccion):
        """Cambia entre las secciones principales; el botón activo va relleno."""
        seccion_comisiones.set_visibility(seccion == "comisiones")
        seccion_gastos.set_visibility(seccion == "gastos")
        seccion_gestion.set_visibility(seccion == "gestion")
        seccion_clientes.set_visibility(seccion == "clientes")  # Historia 27
        for boton, nombre in [(boton_comisiones, "comisiones"), (boton_gastos, "gastos"), (boton_gestion, "gestion"), (boton_clientes, "clientes")]:
            boton.props(remove="outline") if nombre == seccion else boton.props("outline")
        if seccion == "gastos":
            historial_gastos.refresh()
        elif seccion == "gestion":
            gestion.refresh()  # por si hubo pagos nuevos en Comisiones
        elif seccion == "clientes":
            lista_clientes.refresh()  # Historia 27

    mostrar("comisiones")

    pendientes_fecha = len(alertas.proximas())  # Historia 26
    if pendientes_fecha:
        ui.timer(0.5, lambda: ui.notify(f"Tienes {pendientes_fecha} {'comisión' if pendientes_fecha == 1 else 'comisiones'} con fecha límite próxima o vencida", type="warning"), once=True)

ui.run(title="Comisiones", port=8081, reload=True)
