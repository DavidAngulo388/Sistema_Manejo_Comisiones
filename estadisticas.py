# Historia 32
import ganancias


def _ranking(comisiones, clave):
    conteo = {}
    for c in comisiones:
        conteo[clave(c)] = conteo.get(clave(c), 0) + 1
    ordenado = sorted(conteo.items(), key=lambda par: (-par[1], par[0].casefold()))
    return [(1 + sum(1 for n in conteo.values() if n > cantidad), nombre, cantidad) for nombre, cantidad in ordenado]


def _mas_vendidos(comisiones):
    vendidas = [c for c in comisiones if not c.cancelada()]
    return {"variantes": _ranking(vendidas, lambda c: f"{c.producto} · {c.variante}"), "productos": _ranking(vendidas, lambda c: c.producto)}


def mas_vendidos_mes(mes):
    return _mas_vendidos([c for c in ganancias.todas() if c.mes("registro") == mes])


def mas_vendidos_anio(anio):
    return _mas_vendidos([c for c in ganancias.todas() if (c.mes("registro") or "")[:4] == anio])
