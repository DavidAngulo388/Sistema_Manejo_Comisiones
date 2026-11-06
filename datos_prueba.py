"""Datos de prueba que cubren los casos posibles de una comisión.

Uso:  python datos_prueba.py
      Respalda datos_tinydb/ganancias.json en ganancias.respaldo-AAAAMMDD-HHMMSS.json y lo
      reemplaza por estos casos (la configuración del usuario se conserva).

propuestaInicial.py los carga solos si la base está vacía.

Los registros se escriben directo en la base (no con registrar()) para poder
fijar la fecha de registro y el tipo de cambio sin depender del DOF. Los tipos
de cambio son los reales publicados en el DOF el día anterior a cada pago.
"""
import shutil
from datetime import datetime
import ganancias

# Tipos de cambio reales del DOF: fecha de pago -> (fecha de publicación, valor)
# (2026-10-26 y 2026-09-21 son lunes: usan el del viernes)
TC_DOF = {"2026-10-26": ("2026-10-23", "18.700500"), "2026-10-28": ("2026-10-27", "18.579800"), "2026-01-23": ("2026-01-22", "17.452000"), "2026-09-21": ("2026-09-18", "17.187200")}

# (nombre, cliente, producto, variante, precio de cada unidad o página en centavos,
#  moneda, registro, fecha límite, fecha de pago, estado, tiempo "HH:MM"[, extras])
CASOS = [
    # --- Combinaciones básicas: fecha límite (sí/no) x fecha de pago (sí/no) ---
    ("1 Con límite, pagada", "Ivana", "Ilustración", "Full color", [150000], "MXN", "2026-09-02T10:00:00", "2026-09-20", "2026-09-18", "entregado", "04:30"),
    ("2 Sin límite, pagada", "David", "Ilustración", "Sketch", [40000], "MXN", "2026-09-05T12:30:00", None, "2026-09-10", "terminado", None),
    ("3 Con límite, sin pagar", "Jovanna", "Ilustración", "Flat color", [85000], "MXN", "2026-10-01T09:15:00", "2026-11-10", None, "en_proceso", None),
    ("4 Sin límite, sin pagar", "Axel", "Ilustración", "Semi full", [110000], "MXN", "2026-10-05T18:45:00", None, None, "sin_iniciar", None),

    # --- Fechas en meses distintos ---
    ("5 Registro, límite y pago en meses distintos", "Ana Paulina", "Ilustración", "Full color", [160000], "MXN", "2026-08-03T11:00:00", "2026-09-15", "2026-10-02", "entregado", "12:00"),
    ("6 Pago adelantado (pagó antes de empezar)", "Angel", "Ilustración", "Sketch", [35000], "MXN", "2026-10-10T16:20:00", "2026-11-30", "2026-10-10", "sin_iniciar", None),
    ("7 Captura tardía (registrada después de pagar y del límite)", "Isaac", "Ilustración", "Flat color", [95000], "MXN", "2026-10-15T20:00:00", "2026-10-01", "2026-10-14", "entregado", "06:15"),
    ("8 Límite vencida, sin entregar ni pagar", "Mia", "Ilustración", "Semi full", [120000], "MXN", "2026-08-20T13:10:00", "2026-09-01", None, "en_proceso", None),

    # --- Cambio de año (diciembre 2025 -> enero 2026) ---
    ("9 Registrada en diciembre, pagada en enero", "Leo", "Ilustración", "Full color", [200000], "MXN", "2025-12-15T10:30:00", "2026-01-10", "2026-01-08", "entregado", "20:00"),

    # --- Dólares ---
    ("10 USD sin pagar", "Jake", "Ilustración", "Full color", [12000], "USD", "2026-10-12T22:00:00", "2026-11-20", None, "en_proceso", None),
    ("11 USD pagada en lunes (TC del viernes)", "Sam", "Ilustración", "Semi full", [8000], "USD", "2026-10-20T15:00:00", "2026-10-30", "2026-10-26", "terminado", "35:30"),
    ("12 USD pagada entre semana", "Sam", "Ilustración", "Sketch", [4550], "USD", "2026-10-21T08:00:00", None, "2026-10-28", "entregado", "00:45"),
    ("13 USD sin límite, pagada en enero", "Kim", "Ilustración", "Flat color", [6000], "USD", "2026-01-20T19:00:00", None, "2026-01-23", "entregado", None),
    ("14 USD pagada en lunes de septiembre", "Kim", "Ilustración", "Full color", [15000], "USD", "2026-09-14T09:00:00", "2026-09-25", "2026-09-21", "entregado", "08:00"),

    # --- Cancelaciones ---
    ("15 Cancelada sin pagar", "Ruth", "Ilustración", "Sketch", [30000], "MXN", "2026-09-12T10:00:00", "2026-10-01", None, "cancelado", None),
    ("16 Cancelada ya pagada", "Ruth", "Ilustración", "Full color", [140000], "MXN", "2026-09-14T11:00:00", "2026-10-05", "2026-09-15", "cancelado", "02:00"),

    # --- Otros detalles ---
    ("17 Mismo cliente debe en dos monedas (MXN)", "Jake", "Ilustración", "Sketch", [25000], "MXN", "2026-10-12T22:05:00", "2026-11-25", None, "sin_iniciar", None),
    ("18 Precio con centavos", "Nora", "Ilustración", "Sketch", [9999], "MXN", "2026-10-22T14:00:00", "2026-11-01", "2026-10-23", "terminado", "01:05"),
    ("19 Registrada en el mismo segundo que la 20", "Nora", "Ilustración", "Flat color", [50000], "MXN", "2026-10-25T10:00:00", None, None, "en_proceso", None),
    ("20 Registrada en el mismo segundo que la 19", "Nora", "Ilustración", "Flat color", [50000], "MXN", "2026-10-25T10:00:00", None, None, "sin_iniciar", None),

    # --- Producto y cantidad ---
    ("21 Cómic de 5 páginas con precios distintos, pagado", "Bruno", "Cómic", "Semi full", [30000, 30000, 35000, 28000, 30000], "MXN", "2026-10-08T12:00:00", "2026-10-25", "2026-10-20", "entregado", "40:00"),
    ("22 Cómic sketch en USD, 3 páginas, sin pagar", "Jake", "Cómic", "Sketch", [2500, 3000, 2500], "USD", "2026-10-18T17:30:00", "2026-11-15", None, "en_proceso", None),
    ("23 Ilustración de 2 unidades con precios distintos", "Bruno", "Ilustración", "Flat color", [50000, 42000], "MXN", "2026-09-25T09:45:00", None, "2026-09-28", "terminado", "05:30"),

    # --- Costos extra ---
    ("24 Extras: fijo c-u y 10 %", "Lu", "Ilustración", "Full color", [100000], "MXN", "2026-10-27T11:00:00", "2026-11-12", None, "en_proceso", None, [{"nombre": "Personaje extra", "tipo": "fijo", "valor": 30000, "veces": 2}, {"nombre": "Secundario 1", "tipo": "porcentaje", "valor": 10, "veces": 1}]),
    ("25 Cómic USD con elemento narrativo y secundario nivel 2", "Jake", "Cómic", "Semi full", [4000, 4000, 4500, 5000], "USD", "2026-10-28T15:00:00", "2026-11-28", None, "sin_iniciar", None, [{"nombre": "Elemento narrativo", "tipo": "fijo", "valor": 1000, "veces": 1}, {"nombre": "Secundario 1 nivel 2", "tipo": "porcentaje", "valor": 30, "veces": 1}]),
    ("26 Versión alternativa nivel 2 (el doble), pagada", "Lu", "Ilustración", "Sketch", [40000], "MXN", "2026-10-26T10:00:00", None, "2026-10-27", "entregado", "03:00", [{"nombre": "Versión alternativa nivel 2", "tipo": "fijo", "valor": 15000, "veces": 2}]),
    ("27 Porcentaje con redondeo", "Nora", "Ilustración", "Sketch", [9999], "MXN", "2026-10-29T09:00:00", None, None, "sin_iniciar", None, [{"nombre": "Secundario 1", "tipo": "porcentaje", "valor": 10, "veces": 1}]),
]


def cargar():
    """Agrega los casos de prueba a la base."""
    db = ganancias.base()
    for (nombre, cliente, producto, variante, precios, moneda, registro,
         fecha_limite, fecha_pago, estado, tiempo, *resto) in CASOS:
        extras = [ganancias.nuevo_extra(**e) for e in (resto[0] if resto else [])]
        precio = ganancias.calcular_total(precios, extras)
        pago = {}
        if fecha_pago:
            if moneda == "USD":
                fecha_tc, valor = TC_DOF[fecha_pago]
                pago = {"tipo_cambio": valor, "fecha_tipo_cambio": fecha_tc, "precio_mxn": ganancias.a_pesos(precio, valor)}
            else:
                pago = {"precio_mxn": precio}
        momento = datetime.fromisoformat(registro)
        folio = ganancias.nuevo_folio(db, momento)
        comision = ganancias.Comision(nombre, cliente, producto, variante, precio, precios=precios, extras=extras, moneda=moneda, registro=registro, folio=folio,
            fecha_limite=fecha_limite, fecha_pago=fecha_pago, estado=estado, tiempo=ganancias.a_minutos(tiempo), **pago)
        db.insert(comision.__dict__)


def reiniciar():
    """Respalda la base actual y la reemplaza por los casos de prueba."""
    if ganancias.ARCHIVO.exists():
        sello = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy(ganancias.ARCHIVO, ganancias.ARCHIVO.with_name(f"ganancias.respaldo-{sello}.json"))
    ganancias.base().truncate()  # solo las comisiones; la configuración se queda
    cargar()


if __name__ == "__main__":
    reiniciar()
    print(f"{len(CASOS)} comisiones de prueba cargadas en {ganancias.ARCHIVO}")
