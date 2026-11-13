"""
Módulo Ganancias

Notas:
- El dinero se guarda en centavos (int) de la moneda de la comisión (MXN o USD).

- El mes al que se asocia una comisión lo decide el usuario (configuración "criterio_mes"):
    fecha de creación (por defecto), fecha límite o fecha de pago (El cliente, osea mi tio, lo quiere en fecha de pago).
    Sin fecha de pago (y sin cancelar) está además "por cobrar".
- La fecha límite (entrega) es opcional.

- Cada comisión tiene un estado de progreso:
    "Completada" significa Terminado o Entregado. Una cancelada no se borra: queda en el historial como dijo Ana.

- El tiempo que tomó hacer la comisión es opcional y se captura como "HH:MM". Se guarda en minutos (int).

- La ganancia de cada mes (por fecha de pago) se calcula en gestionmensual.py.

- El folio es la fecha y hora de registro: "AAAAMMDD-HHMMSS" (con "-2", "-3"... si se repite).

- Al pagarse en USD se fija el tipo de cambio del DOF publicado el día anterior al pago (o el último publicado antes) y se guarda el equivalente en pesos (precio_mxn).

- Producto y variante: ver PRODUCTOS.
    La ilustración se cobra por unidades y el cómic por páginas.
    Cada unidad o página tiene su PROPIO precio, que escribe el usuario (Esto fue un acuerdo entre el cliente):
    se guardan en la lista `precios` y la cantidad es len(precios).

- Costos extra: lista sin límite por comisión.
    El documento del cliente dice que se agregan "al precio total de cada unidad", así que a cada unidad se le suman todos los extras (los de porcentaje, sobre el precio de esa unidad):
    total = sumatoria de (precio de la unidad + extras de esa unidad)
    la variable `precio` guarda ese total.
    Una comisión pagada ya no permite cambiar sus extras (su equivalente en pesos quedó fijo al pagar).
"""

import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from tinydb import TinyDB, Query

ARCHIVO = Path(__file__).parent / "datos_tinydb" / "ganancias.json"

"""
HU08: Poder asignarle un “Tipo de producto” a la comisión
Modulo: [Ganancias]
Autor: Ivana
Asignación: Ivana y Axel
"""
# Productos: {producto: variantes}
PRODUCTOS = {"Ilustración": ["Sketch", "Flat color", "Semi full", "Full color"], "Cómic": ["Sketch", "Semi full"]}
"""
HU29: Poder registrar la cantidad de unidades o páginas que incluye un pedido (el producto tipo cómic se cobra por página)
Modulo: [Ganancias]
Autor: Angel
Asignación: Ivana y Axel
"""
# Cómo se cuenta la cantidad de cada producto: {producto: (singular, plural)}
UNIDAD = {"Ilustración": ("unidad", "unidades"), "Cómic": ("página", "páginas")}

"""
HU30: Poder agregar tantos costos extra como necesite a una misma comisión, sin límite fijo
Modulo: [Ganancias]
Autor: Angel
Asignación: Ivana y Axel
"""
# Tipos de costo extra, según el documento del cliente:
# - "fijo": monto en centavos por unidad (Costo extra 1/2/3, elemento narrativo de 10 USD,
#   "mismo costo de la versión alternativa"; su nivel 2, "el doble", es veces = 2).
# - "porcentaje": % del precio de cada unidad (secundario 1: 10 %, nivel 2: 30 %).
# `veces` cubre los extras "c/u" (ej. 3 personajes extra por página).
TIPOS_EXTRA = {"fijo": "Monto fijo", "porcentaje": "% del precio de cada unidad"}
MONEDAS = ["MXN", "USD"]
SIMBOLO = {"MXN": "$", "USD": "US$"}

# Criterios para asociar una comisión a un mes: {clave: nombre para mostrar}
CRITERIOS = {"registro": "Fecha de creación", "limite": "Fecha límite", "pago": "Fecha de pago"}
CRITERIO_INICIO = "registro"

# Pestañas opcionales de la vista de comisiones y si se muestran de inicio
PESTANAS_INICIO = {"por_cobrar": True, "completadas": False, "pendientes": False}

METODO_PAGO = ["Payoneer", "PayPal", "Buy Me a Coffee", "Otro"] # Historia 20


"""
HU25: Poder clasificar las comisiones como completadas
Modulo: [Ganancias]
Autor: Ana Paulina
Asignación: Ivana y Axel
"""
"""
HU31: Registrar en qué fase va cada pedido (boceto, línea, color, revisión, entregado)
Modulo: [Calidad de vida]
Autor: Angel
Asignación: Isaac y Ana Paulina
"""
# Estados de progreso: {clave: nombre para mostrar}, en orden
ESTADOS = {"sin_iniciar": "Sin iniciar", "en_proceso": "En proceso", "terminado": "Terminado", "entregado": "Entregado", "cancelado": "Cancelado"}
ESTADO_INICIO = "sin_iniciar"
COMPLETADOS = {"terminado", "entregado"}

"""
HU02: Que en el sistema se pueda registrar la cantidad de comisiones que tengo pendientes por hacer y las que están pendientes por cobrar
Modulo: [Ganancias]
Autor: Ivana
Asignación: Ivana y Axel
"""
POR_HACER = {"sin_iniciar", "en_proceso"}  # trabajo que falta hacer

DOF_URL = "https://dof.gob.mx/indicadores_detalle.php"
DOF_DOLAR = 158  # cod_tipo_indicador del dólar en el DOF


"""
HU06: Poder ingresar mis ganancias generadas por comisión
Modulo: [Ganancias]
Autor: Ivana
Asignación: Ivana y Axel
"""
"""
HU10: Poder asignarle a cada comisión el nombre del cliente
Modulo: [Ganancias]
Autor: Axel
Asignación: Ivana y Axel
"""
"""
HU23: Poder ingresar las fechas límites de cada comisión
Modulo: [Ganancias]
Autor: Ana Paulina
Asignación: Ivana y Axel
"""
class Comision:
    def __init__(self, nombre, cliente, producto=None, variante=None, precio=None, fecha_limite=None, fecha_pago=None, folio=None, registro=None, moneda="MXN", tipo_cambio=None, fecha_tipo_cambio=None, precio_mxn=None, estado=ESTADO_INICIO, tiempo=None, precios=None, extras=None, tipo=None, precio_unitario=None, cantidad=1, metodo_pago=None):

        if variante is None and tipo is not None:  # registros que solo tenían `tipo`
            producto, variante = "Ilustración", tipo

        if precios is None:  # registros con un solo precio por unidad (antes del 2026-11-04)
            precios = [precio_unitario if precio_unitario is not None else precio] * cantidad

        self.folio = folio # "20261028-153045", lo asigna registrar()
        self.registro = registro # fecha y hora de registro
        self.nombre = nombre
        self.cliente = cliente
        self.producto = producto # clave de PRODUCTOS
        self.variante = variante # una de PRODUCTOS[producto]
        self.moneda = moneda # "MXN" o "USD"
        self.precios = list(precios) # centavos de cada unidad o página
        self.extras = extras or [] # [{nombre, tipo, valor, veces}]
        self.precio = precio # total en centavos de `moneda`
        self.fecha_limite = fecha_limite # "AAAA-MM-DD" o None; solo recordatorio
        self.fecha_pago = fecha_pago # "AAAA-MM-DD" o None si no ha pagado
        self.tipo_cambio = tipo_cambio # texto decimal ("18.652500"), solo USD pagadas
        self.fecha_tipo_cambio = fecha_tipo_cambio # fecha de publicación en el DOF
        self.precio_mxn = precio_mxn # centavos en pesos, solo pagadas
        self.estado = estado # clave de ESTADOS
        self.tiempo = tiempo # minutos que tomó hacerla, o None
        self.metodo_pago = metodo_pago # uno de METODO_PAGO, o None si no ha pagado

    def pagada(self):
        return self.fecha_pago is not None

    @property
    def cantidad(self):
        """Número de unidades o páginas."""
        return len(self.precios)

    def total_extras(self):
        """Lo que suman los costos extra en toda la comisión, en centavos."""
        return self.precio - sum(self.precios)

    def completada(self):
        return self.estado in COMPLETADOS

    def cancelada(self):
        return self.estado == "cancelado"

    def por_cobrar(self):
        """Falta que el cliente pague (las canceladas ya no se cobran)."""
        return not self.pagada() and not self.cancelada()

    def por_hacer(self):
        """Falta hacer el trabajo: sin iniciar o en proceso."""
        return self.estado in POR_HACER

    def mes(self, criterio):
        """Mes de la comisión como "AAAA-MM" según `criterio` (ver CRITERIOS).
        Regresa None si la comisión no tiene esa fecha (sin fecha límite o sin pagar).
        """
        fecha = {"registro": self.registro, "limite": self.fecha_limite, "pago": self.fecha_pago}[criterio]
        return fecha[:7] if fecha else None

    def mes_pago(self):
        """Mes en que se cobró como "AAAA-MM", o None si aún no se paga."""
        return self.fecha_pago[:7] if self.pagada() else None

    def monto_mxn(self):
        """Lo que realmente entró en pesos, o None si aún no se paga."""
        if not self.pagada():
            return None
        if self.precio_mxn is None and self.moneda == "MXN":  # registros anteriores a la conversión de moneda
            return self.precio
        return self.precio_mxn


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

def formato_dinero(centavos, moneda="MXN"):
    """15050 -> "$150.50";  15050, "USD" -> "US$150.50" """
    signo = "-" if centavos < 0 else ""
    pesos, cent = divmod(abs(centavos), 100)
    return f"{signo}{SIMBOLO[moneda]}{pesos:,}.{cent:02d}"

def a_minutos(texto):
    """Convierte "HH:MM" a minutos ("03:30" -> 210). Vacío -> None.
    Las horas no tienen tope (un cómic puede tomar "35:30"); los minutos van de 00 a 59.
    """
    texto = (texto or "").strip()
    if not texto:
        return None
    
    coincide = re.fullmatch(r"(\d+):(\d{2})", texto)
    if not coincide:
        raise ValueError("El tiempo debe tener el formato HH:MM (ej. 03:30)")
    
    horas, minutos = int(coincide[1]), int(coincide[2])
    if minutos > 59:
        raise ValueError("Los minutos del tiempo van de 00 a 59")
    
    if horas == 0 and minutos == 0:
        raise ValueError("El tiempo debe ser mayor a 00:00")
    return horas * 60 + minutos


def formato_tiempo(minutos):
    """210 -> "03:30"; None -> "" """
    if minutos is None:
        return ""
    
    horas, resto = divmod(minutos, 60)
    return f"{horas:02d}:{resto:02d}"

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

def validar_metodo_pago(metodo):
    if metodo not in METODO_PAGO:
        raise ValueError("Elige el método de pago")
    return metodo


# ---------- Tipo de cambio ----------

"""
HU03: Poder ingresar el tipo de moneda con el que me pagaron y que dentro del sistema se haga la conversión automática a pesos
Modulo: [Ganancias]
Autor: Ivana
Asignación: Ivana
"""
def tipo_cambio_dof(fecha_pago):
    """Tipo de cambio del dólar para un pago hecho en `fecha_pago` ("AAAA-MM-DD").
    Es el publicado en el DOF el día anterior al pago o, si ese día no hubo
    publicación (fin de semana, día festivo), el último publicado antes.
    Regresa (fecha_publicacion "AAAA-MM-DD", valor como texto decimal).
    """
    hasta = date.fromisoformat(fecha_pago) - timedelta(days=1)
    desde = hasta - timedelta(days=15)
    params = urlencode({"cod_tipo_indicador": DOF_DOLAR, "dfecha": desde.strftime("%d/%m/%Y"), "hfecha": hasta.strftime("%d/%m/%Y")})
    
    try:
        peticion = Request(f"{DOF_URL}?{params}", headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(peticion, timeout=10) as respuesta:
            html = respuesta.read().decode("utf-8", errors="replace")
    except OSError:
        raise ValueError("No se pudo consultar el tipo de cambio en el DOF; revisa tu conexión e intenta de nuevo")

    # Filas de la tabla: <td ...>27-10-2026</td> <td ...>18.579800</td>
    filas = re.findall(r">(\d{2})-(\d{2})-(\d{4})</td>\s*<td[^>]*>\s*([\d.]+)\s*</td>", html)

    if not filas:
        raise ValueError(f"El DOF no tiene tipo de cambio publicado antes del {fecha_pago}")

    dia, mes, anio, valor = max(filas, key=lambda f: (f[2], f[1], f[0]))
    
    return f"{anio}-{mes}-{dia}", valor

def a_pesos(centavos_usd, tipo_cambio):
    """Convierte centavos de dólar a centavos de peso, redondeando al centavo."""
    pesos = Decimal(centavos_usd) * Decimal(tipo_cambio)

    return int(pesos.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

def datos_de_pago(precio, moneda, fecha_pago, metodo_pago):
    """Campos que se guardan al pagar. Para USD consulta el DOF (puede lanzar ValueError)."""
    metodo_pago = validar_metodo_pago(metodo_pago)

    if moneda == "MXN":
        return {"fecha_pago": fecha_pago, "metodo_pago": metodo_pago, "tipo_cambio": None, "fecha_tipo_cambio": None, "precio_mxn": precio}

    fecha_tc, valor = tipo_cambio_dof(fecha_pago)

    return {"fecha_pago": fecha_pago, "metodo_pago": metodo_pago, "tipo_cambio": valor, "fecha_tipo_cambio": fecha_tc, "precio_mxn": a_pesos(precio, valor)}

# ---------- Precio ----------

def calcular_total(precios, extras=()):
    """Total en centavos: cada unidad con su precio más todos los extras sobre ese precio."""
    return sum(p + sum(monto_extra(e, p) for e in extras) for p in precios)

# ---------- Costos extra ----------

def monto_extra(extra, precio_unidad):
    """Lo que un extra agrega a una unidad que cuesta `precio_unidad`, en centavos."""

    if extra["tipo"] == "porcentaje":
        por_vez = (Decimal(precio_unidad) * extra["valor"] / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    else:
        por_vez = extra["valor"]

    return int(por_vez) * extra["veces"]

def nuevo_extra(nombre, tipo, valor, veces=1):
    """Valida y arma un costo extra.
    `valor` son centavos si `tipo` es "fijo", o el porcentaje entero (ej. 10) si es
    "porcentaje". Lanza ValueError con un mensaje para el usuario si algo es inválido.
    """
    
    nombre = (nombre or "").strip()
    
    if not nombre:
        raise ValueError("Falta el nombre del costo extra")
    if tipo not in TIPOS_EXTRA:
        raise ValueError(f"Tipo de costo extra inválido: {tipo}")
    if not isinstance(valor, int) or valor <= 0:
        raise ValueError("El porcentaje del extra debe ser un entero mayor a 0" if tipo == "porcentaje" else "El monto del extra debe ser mayor a 0")
    if not isinstance(veces, int) or veces < 1:
        raise ValueError("Las veces que se aplica el extra deben ser un entero mayor a 0")
    
    return {"nombre": nombre, "tipo": tipo, "valor": valor, "veces": veces}

def _cambiar_extras(folio, cambiar):
    """Aplica `cambiar(lista)` a los extras y recalcula el total."""
    
    comision = buscar(folio)
    
    if comision.pagada():
        raise ValueError("La comisión ya está pagada; quita el pago para cambiar sus extras")
    
    extras = list(comision.extras)
    cambiar(extras)
    _guardar(folio, {"extras": extras, "precios": comision.precios, "precio": calcular_total(comision.precios, extras)})
    
    return buscar(folio)

def _guardar(folio, cambios):
    """Actualiza la comisión y borra los campos viejos de precio único si los tenía."""

    def aplicar(documento):
        documento.update(cambios)
    
        if "precios" in cambios:
            documento.pop("precio_unitario", None)
            documento.pop("cantidad", None)

    base().update(aplicar, Query().folio == folio)

def agregar_extra(folio, nombre, tipo, valor, veces=1):
    """Agrega un costo extra a la comisión y recalcula su total."""
    
    extra = nuevo_extra(nombre, tipo, valor, veces)
    
    return _cambiar_extras(folio, lambda extras: extras.append(extra))

def quitar_extra(folio, indice):
    """Quita el extra número `indice` (posición en la lista) y recalcula el total."""

    def quitar(extras):

        if not 0 <= indice < len(extras):
            raise ValueError("Ese costo extra no existe")
        extras.pop(indice)

    return _cambiar_extras(folio, quitar)

def editar_extra(folio, indice, nombre, tipo, valor, veces=1):  # Historia 18
    extra = nuevo_extra(nombre, tipo, valor, veces)

    def reemplazar(extras):
        if not 0 <= indice < len(extras):
            raise ValueError("Ese costo extra no existe")
        extras[indice] = extra

    return _cambiar_extras(folio, reemplazar)

# ---------- Registro ----------

"""
HU28: Que al registrar un pedido el sistema le asigne automáticamente un folio con fecha y hora
Modulo: [Ganancias]
Autor: Angel
Asignación: Ivana y Axel
"""
def nuevo_folio(db, momento):
    """Folio con la fecha y hora de registro; si ya existe se le agrega "-2", "-3"..."""
   
    base_folio = momento.strftime("%Y%m%d-%H%M%S")
    existentes = {d.get("folio") for d in db.all()}
    folio, n = base_folio, 1
   
    while folio in existentes:
        n += 1
        folio = f"{base_folio}-{n}"
   
    return folio


def validar_datos(nombre, cliente, producto, variante, moneda, precios):
    """Valida los datos principales de una comisión (al registrar o editar).

    Regresa (nombre, cliente) sin espacios sobrantes. Lanza ValueError si algo es inválido.
    """
   
    nombre = (nombre or "").strip()
    cliente = (cliente or "").strip()
   
    if not nombre:
        raise ValueError("Falta el nombre de la comisión")
    if not cliente:
        raise ValueError("Falta el nombre del cliente")
    if producto not in PRODUCTOS:
        raise ValueError(f"Producto inválido: {producto}")
    if variante not in PRODUCTOS[producto]:
        raise ValueError(f"{producto} no tiene la variante {variante}")
    if moneda not in MONEDAS:
        raise ValueError(f"Moneda inválida: {moneda}")
   
    singular = UNIDAD[producto][0]
   
    if not precios:
        raise ValueError(f"Debe haber al menos una {singular} con su precio")
   
    for numero, p in enumerate(precios, 1):
        if not isinstance(p, int) or p <= 0:
            raise ValueError(f"El precio de la {singular} {numero} debe ser mayor a 0")
   
    return nombre, cliente


def registrar(nombre, cliente, producto, variante, precios, fecha_limite=None, fecha_pago=None, moneda="MXN", tiempo=None, metodo_pago=None, extras=()):
    """Registra una comisión nueva.

    `precios` es la lista con el precio de cada unidad o página, en centavos de `moneda`
    (ej. [30000, 35000] = 2 páginas); el total se calcula solo.
    `extras` es una lista de dicts {nombre, tipo, valor, veces} (ver nuevo_extra()).
    `tiempo` es opcional, como texto "HH:MM".

    Lanza ValueError con un mensaje para el usuario si algún dato es inválido o si no se pudo obtener el tipo de cambio.
    """

    nombre, cliente = validar_datos(nombre, cliente, producto, variante, moneda, precios)
    extras = [nuevo_extra(**e) for e in extras]
    precio = calcular_total(precios, extras)
    fecha_limite = validar_fecha(fecha_limite, "fecha límite")
    fecha_pago = validar_fecha_pago(fecha_pago)
    minutos = a_minutos(tiempo)
    pago = datos_de_pago(precio, moneda, fecha_pago, metodo_pago) if fecha_pago else {}

    db = base()
    
    momento = datetime.now()
    comision = Comision(nombre, cliente, producto, variante, precio, moneda=moneda, precios=precios, extras=extras, fecha_limite=fecha_limite, tiempo=minutos, folio=nuevo_folio(db, momento), registro=momento.isoformat(timespec="seconds"), **pago)
    db.insert(comision.__dict__)
    
    return comision

# ---------- Editar y eliminar ----------

"""
HU18: Poder editar y eliminar comisiones y gastos
Modulo: [Calidad de vida]
Autor: Axel
Asignación: Isaac y Ana Paulina
"""
def editar(folio, nombre, cliente, producto, variante, precios, moneda, fecha_limite=None, fecha_pago=None, metodo_pago=None):
    """Reemplaza los datos principales de la comisión y recalcula su total.
    `precios` es la lista con el precio de cada unidad o página (ver registrar()).
    Si ya está pagada no se pueden cambiar precios, cantidad ni moneda (su equivalente en pesos quedó fijo al pagar)
    hay que quitar el pago primero. Regresa la comisión actualizada.
    """

    comision = buscar(folio)
    nombre, cliente = validar_datos(nombre, cliente, producto, variante, moneda, precios)
    fecha_limite = validar_fecha(fecha_limite, "fecha límite")
    cambia_total = (list(precios), moneda) != (comision.precios, comision.moneda)
    
    if comision.pagada() and cambia_total:
        raise ValueError("La comisión ya está pagada; quita el pago para cambiar precios, cantidad o moneda")
    
    cambios = {"nombre": nombre, "cliente": cliente, "producto": producto, "variante": variante, "precios": list(precios), "moneda": moneda,
        "fecha_limite": fecha_limite, "precio": calcular_total(precios, comision.extras)}

    if comision.pagada() and fecha_pago is not None:  # Historia 18
        fecha = validar_fecha_pago(fecha_pago)
        if not fecha:
            raise ValueError("Falta la fecha de pago")
        if fecha != comision.fecha_pago:
            cambios |= datos_de_pago(comision.precio, comision.moneda, fecha, metodo_pago)
        elif metodo_pago != comision.metodo_pago:
            cambios["metodo_pago"] = validar_metodo_pago(metodo_pago)

    _guardar(folio, cambios)

    actualizada = buscar(folio)
    if actualizada.pagada():  # Historia 18
        import gastos
        gastos.actualizar_impuesto_comision(actualizada)
    return actualizada

def eliminar(folio):
    """Borra la comisión por completo (para las registradas por error).
    Para una comisión que sí existió pero no se hizo, usar el estado "cancelado", así queda en el historial.
    """
    buscar(folio)
    base().remove(Query().folio == folio)
    import gastos  # Historia 18
    gastos.eliminar_impuesto_comision(folio)

# ---------- Estado de progreso ----------

def cambiar_estado(folio, estado):
    """Cambia el estado de progreso; se permite cualquier cambio para corregir errores."""
    
    if estado not in ESTADOS:
        raise ValueError(f"Estado inválido: {estado}")
    
    buscar(folio)
    base().update({"estado": estado}, Query().folio == folio)

# ---------- Tiempo de trabajo ----------

"""
HU01: Poder poner cuánto tiempo me tomó hacer la comisión (que sea un dato opcional por añadir)
Modulo: [Ganancias]
Autor: Ivana
Asignación: Ivana y Axel
"""
def registrar_tiempo(folio, tiempo):
    """Guarda cuánto tomó hacer la comisión ("HH:MM"); vacío lo borra."""
    
    minutos = a_minutos(tiempo)
    buscar(folio)
    base().update({"tiempo": minutos}, Query().folio == folio)

# ---------- Pago ----------

"""
HU07: Poder etiquetar si mi comisión ya fue pagada
Modulo: [Ganancias]
Autor: Ivana
Asignación: Ivana y Axel
"""
"""
HU09: Poder asignarle a cada comisión la fecha donde el cliente pagó
Modulo: [Ganancias]
Autor: Ivana
Asignación: Ivana y Axel
"""
def buscar(folio):
    datos = base().get(Query().folio == folio)
    
    if datos is None:
        raise ValueError(f"No existe la comisión con folio {folio}")
    
    return Comision(**datos)

def marcar_pagada(folio, fecha_pago, metodo_pago):
    """Etiqueta la comisión como pagada en `fecha_pago` ("AAAA-MM-DD").
    Si es en USD fija el tipo de cambio del DOF. Regresa la comisión actualizada.
    """
    
    fecha = validar_fecha_pago(fecha_pago)
    if not fecha:
        raise ValueError("Falta la fecha de pago")
    
    comision = buscar(folio)
    pago = datos_de_pago(comision.precio, comision.moneda, fecha, metodo_pago)
    base().update(pago, Query().folio == folio)
    
    return buscar(folio)

def quitar_pago(folio):
    """Regresa la comisión a "por cobrar" (para corregir un pago marcado por error)."""
    
    buscar(folio)
    base().update({"fecha_pago": None, "metodo_pago": None, "tipo_cambio": None, "fecha_tipo_cambio": None, "precio_mxn": None}, Query().folio == folio)
    import gastos  # Historia 18
    gastos.eliminar_impuesto_comision(folio)

# ---------- Configuración ----------

def criterio():
    """Criterio elegido por el usuario para asociar comisiones a un mes."""

    guardado = base().table("configuracion").get(Query().clave == "criterio_mes")
    return guardado["valor"] if guardado else CRITERIO_INICIO


def cambiar_criterio(nuevo):
    if nuevo not in CRITERIOS:
        raise ValueError(f"Criterio inválido: {nuevo}")

    base().table("configuracion").upsert({"clave": "criterio_mes", "valor": nuevo}, Query().clave == "criterio_mes")


def pestanas():
    """Qué pestañas opcionales quiere ver el usuario: {"por_cobrar": bool, "completadas": bool, "pendientes": bool}."""
    
    guardado = base().table("configuracion").get(Query().clave == "pestanas") or {}
    return PESTANAS_INICIO | guardado.get("valor", {})

def mostrar_pestana(pestana, mostrar):
    """Activa o desactiva una pestaña opcional ("por_cobrar", "completadas" o "pendientes")."""
    
    if pestana not in PESTANAS_INICIO:
        raise ValueError(f"Pestaña inválida: {pestana}")
    
    valor = pestanas() | {pestana: bool(mostrar)}
    base().table("configuracion").upsert({"clave": "pestanas", "valor": valor}, Query().clave == "pestanas")

# ---------- Consultas ----------

def todas():
    return [Comision(**d) for d in base().all()]

"""
HU17: Consultar información de un mes en específico
Modulo: [Calidad de vida]
Autor: Axel
Asignación: Isaac y Ana Paulina
"""
def del_mes(mes):
    """Todas las comisiones (pagadas o no) asociadas al mes "AAAA-MM" según el criterio."""

    actual = criterio()
    return [c for c in todas() if c.mes(actual) == mes]

def sin_mes():
    """Comisiones que no tienen la fecha del criterio actual (ej. sin fecha límite)."""

    actual = criterio()
    return [c for c in todas() if c.mes(actual) is None]

def por_cobrar():
    return [c for c in todas() if c.por_cobrar()]

"""
HU19: Que el sistema guarde un historial de comisiones completadas
Modulo: [Calidad de vida]
Autor: Ana Paulina
Asignación: Isaac y Ana Paulina
"""
def completadas():
    """Registro de las comisiones ya terminadas o entregadas."""
    return [c for c in todas() if c.completada()]

def por_hacer():
    """Comisiones sin iniciar o en proceso."""
    return [c for c in todas() if c.por_hacer()]

def pendientes():
    """Cantidad de comisiones pendientes por hacer y por cobrar."""
    comisiones = todas()

    return {"por_hacer": sum(c.por_hacer() for c in comisiones), "por_cobrar": sum(c.por_cobrar() for c in comisiones)}

def meses():
    """Meses con al menos una comisión según el criterio, del más reciente al más antiguo."""
    actual = criterio()

    return sorted({c.mes(actual) for c in todas()} - {None}, reverse=True)

def total(comisiones):
    """Total en centavos de peso de las comisiones pagadas."""
    return sum(c.monto_mxn() for c in comisiones if c.pagada())

def totales_por_moneda(comisiones):
    """{moneda: centavos} con el precio original; útil para lo que falta por cobrar."""

    totales = {}

    for c in comisiones:
        totales[c.moneda] = totales.get(c.moneda, 0) + c.precio

    return totales

def adeudos_por_cliente():
    """{cliente: {moneda: centavos que debe}}, en orden alfabético."""

    adeudos = {}

    for c in por_cobrar():
        deuda = adeudos.setdefault(c.cliente, {})
        deuda[c.moneda] = deuda.get(c.moneda, 0) + c.precio

    return dict(sorted(adeudos.items(), key=lambda par: par[0].lower()))
