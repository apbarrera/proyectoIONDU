"""Acciones del agente sobre datos ya registrados: modificar un gasto (RF-6.5) y crear o
actualizar un producto (RF-4.5 y RF-6.6).

Igual que en `app.ia.agente`, el modelo solo propone. Además, un modelo pequeño tiende a
rellenar los campos que el usuario no mencionó, así que aquí un cambio solo se acepta si el
mensaje lo respalda (el número está escrito, se nombra la categoría, el pago, etc.).
"""

import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from app.ia.agente import (
    CANTIDAD_MAXIMA,
    DESCRIPCION_MAXIMA,
    DIEZMILESIMA,
    FECHA_MAXIMA,
    MENSAJE_NO_ENTENDI,
    METODOS_PAGO,
    MONTO_MAXIMO,
    Interpretacion,
    ProductoDisponible,
    _monto,
    _numero,
    _texto,
    _texto_corto,
    menciona_producto,
    metodo_pago_leido,
)

MODIFICAR_GASTO = "modificar_gasto"
GUARDAR_PRODUCTO = "guardar_producto"
NINGUN_GASTO = "(ninguno)"
PRODUCTO_NUEVO = "(producto nuevo)"
TIPOS_PRODUCTO = ("venta", "insumo", "ambos")
NOMBRE_MAXIMO = 100
UNIDAD_MAXIMA = 20
# Palabras que indican que el mensaje habla de la fecha del gasto.
PALABRAS_DE_FECHA = (
    "fecha",
    "ayer",
    "hoy",
    "lunes",
    "martes",
    "miercoles",
    "jueves",
    "viernes",
    "sabado",
    "domingo",
)


@dataclass(frozen=True)
class GastoRegistrado:
    id: int
    total: Decimal
    categoria: str
    descripcion: str
    metodo_pago: str
    fecha: date

    @property
    def etiqueta(self) -> str:
        return (
            f"#{self.id} ${self.total:.2f} {self.categoria}: {self.descripcion[:40]} "
            f"({self.fecha.isoformat()})"
        )


@dataclass(frozen=True)
class ProductoExistente:
    id: int
    nombre: str
    codigo: str
    categoria: str
    unidad: str
    precio_venta: Decimal
    costo: Decimal
    stock_minimo: Decimal | None


@dataclass(frozen=True)
class Cambio:
    campo: str
    antes: str
    despues: str


@dataclass(frozen=True)
class PropuestaCambioGasto:
    """El gasto como quedaría; `cambios` dice qué campos son distintos de los actuales."""

    id_gasto: int
    total: Decimal
    categoria: str
    descripcion: str
    metodo_pago: str
    fecha: date
    cambios: list[Cambio]
    campos: list[str]  # nombres internos de lo que cambia

    def resumen(self) -> str:
        detalle = "; ".join(f"{c.campo}: {c.antes} → {c.despues}" for c in self.cambios)
        return f"Modificar el gasto #{self.id_gasto}. {detalle}."

    def como_json(self) -> dict[str, Any]:
        datos = asdict(self)
        return {**datos, "total": str(self.total), "fecha": self.fecha.isoformat()}

    @classmethod
    def desde_json(cls, datos: dict[str, Any]) -> "PropuestaCambioGasto":
        return cls(
            **{
                **datos,
                "total": Decimal(datos["total"]),
                "fecha": date.fromisoformat(datos["fecha"]),
                "cambios": [Cambio(**c) for c in datos["cambios"]],
            }
        )


@dataclass(frozen=True)
class PropuestaProducto:
    id_producto: int | None  # None: producto nuevo
    nombre: str
    categoria: str
    tipo: str
    unidad: str
    precio_venta: Decimal
    costo: Decimal
    stock_minimo: Decimal | None
    stock_inicial: Decimal
    cambios: list[Cambio]
    campos: list[str]

    def resumen(self) -> str:
        if self.id_producto is None:
            partes = [
                f"Producto nuevo «{self.nombre}» en «{self.categoria}»",
                f"precio de venta: ${self.precio_venta:.2f}",
                f"costo: ${self.costo:.2f}",
                f"stock inicial: {_numero(self.stock_inicial)} {self.unidad}",
            ]
            if self.stock_minimo is not None:
                partes.append(f"stock mínimo: {_numero(self.stock_minimo)}")
            return "; ".join(partes) + "."
        detalle = "; ".join(f"{c.campo}: {c.antes} → {c.despues}" for c in self.cambios)
        return f"Actualizar el producto {self.nombre}. {detalle}."

    def como_json(self) -> dict[str, Any]:
        datos = asdict(self)
        for campo in ("precio_venta", "costo", "stock_inicial"):
            datos[campo] = str(datos[campo])
        datos["stock_minimo"] = None if self.stock_minimo is None else str(self.stock_minimo)
        return datos

    @classmethod
    def desde_json(cls, datos: dict[str, Any]) -> "PropuestaProducto":
        minimo = datos["stock_minimo"]
        return cls(
            **{
                **datos,
                "precio_venta": Decimal(datos["precio_venta"]),
                "costo": Decimal(datos["costo"]),
                "stock_inicial": Decimal(datos["stock_inicial"]),
                "stock_minimo": None if minimo is None else Decimal(minimo),
                "cambios": [Cambio(**c) for c in datos["cambios"]],
            }
        )


# ---------- Lo que ve el modelo ----------
def ampliar_esquema(
    base: dict[str, Any],
    categorias_gasto: list[str],
    gastos: list[GastoRegistrado],
    productos: list[ProductoDisponible],
    categorias_producto: list[str],
) -> dict[str, Any]:
    """Añade las dos acciones al formato de `app.ia.agente.esquema`."""
    propiedades = dict(base["properties"])
    acciones = [*propiedades["accion"]["enum"], MODIFICAR_GASTO, GUARDAR_PRODUCTO]
    propiedades["accion"] = {"type": "string", "enum": acciones}
    numero = {"type": "number"}
    propiedades["cambio_gasto"] = _objeto(
        {
            "gasto": _opciones([g.etiqueta for g in gastos] + [NINGUN_GASTO]),
            "total": numero,
            "categoria": _opciones(["", *categorias_gasto]),
            "metodo_pago": _opciones(["", *METODOS_PAGO]),
            "descripcion": _texto_corto(DESCRIPCION_MAXIMA),
            "fecha": _texto_corto(FECHA_MAXIMA),
        }
    )
    propiedades["producto_datos"] = _objeto(
        {
            "producto": _opciones([p.etiqueta for p in productos] + [PRODUCTO_NUEVO]),
            "nombre": _texto_corto(NOMBRE_MAXIMO),
            "categoria": _opciones(categorias_producto or [""]),
            "tipo": _opciones(list(TIPOS_PRODUCTO)),
            "unidad": _texto_corto(UNIDAD_MAXIMA),
            "precio_venta": numero,
            "costo": numero,
            "stock_minimo": numero,
            "cantidad": numero,
        }
    )
    requeridos = [*base["required"], "cambio_gasto", "producto_datos"]
    return {**base, "required": requeridos, "properties": propiedades}


def _objeto(propiedades: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(propiedades),
        "properties": propiedades,
    }


def _opciones(valores: list[str]) -> dict[str, Any]:
    return {"type": "string", "enum": valores}


def prompt_catalogo(gastos: list[GastoRegistrado], categorias_producto: list[str]) -> str:
    lista_gastos = "\n".join(f"- {g.etiqueta}" for g in gastos) or "- (no hay gastos)"
    categorias = ", ".join(categorias_producto) or "(ninguna)"
    return f"""

Además tienes otras dos acciones:

5. "modificar_gasto": el usuario quiere CORREGIR o CAMBIAR un gasto ya registrado
   ("cambia", "corrige", "el gasto X en realidad fue..."). No es un gasto nuevo.
   En "cambio_gasto":
   - gasto: uno de estos, el que describe el usuario ("el último" es el primero):
{lista_gastos}
   - Llena SOLO lo que cambia, con el valor NUEVO. Lo demás: total 0 y textos "".

6. "guardar_producto": el usuario pide CREAR o registrar un producto nuevo, o cambiar los
   datos de uno (precio, costo, stock mínimo, nombre). Para sumar o restar existencias de
   un producto que ya existe usa la acción 2, no esta.
   En "producto_datos":
   - producto: el producto a cambiar, o "(producto nuevo)" si hay que crearlo.
   - nombre: el nombre del producto nuevo (o el nuevo nombre, si lo renombran); si no, "".
   - categoria: la que mejor encaje entre: {categorias}.
   - tipo: "venta", "insumo" (se usa para producir) o "ambos".
   - unidad: UNIDAD, KG, LITRO, CAJA...
   - precio_venta, costo, stock_minimo, cantidad (existencias iniciales): solo los que
     diga el usuario; los demás 0.

En las acciones 1 a 4 llena "cambio_gasto" y "producto_datos" con "(ninguno)",
"(producto nuevo)", textos vacíos y ceros."""


# ---------- Validación ----------
def _sin_tildes(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()


def numeros_de(texto: str) -> set[Decimal]:
    return {Decimal(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", texto)}


def _sin_genericas(texto: str) -> str:
    """Sin las palabras que están en casi cualquier mensaje sobre gastos: "el último gasto"
    no habla de la categoría «Otros gastos operativos"."""
    return " ".join(
        p for p in _sin_tildes(texto).split() if p not in {"gasto", "gastos", "otro", "otros"}
    )


def _monto_con_moneda(texto: str, actual: Decimal) -> Decimal | None:
    """El monto escrito como dinero ("30 dólares", "$30") que no sea el actual, si es uno solo."""
    escritos = re.findall(
        r"\$\s*(\d+(?:[.,]\d+)?)|(\d+(?:[.,]\d+)?)\s*(?:dolares|usd|\$)", _sin_tildes(texto)
    )
    montos = {Decimal((a or b).replace(",", ".")) for a, b in escritos} - {actual}
    monto = montos.pop() if len(montos) == 1 else None
    return monto if monto and monto <= MONTO_MAXIMO else None


def es_correccion_del_ultimo(texto: str) -> bool:
    """ "El último gasto fue de $30": el modelo pequeño no lo reconoce como corrección.

    Exige la frase entera y la moneda, para no confundirla con un gasto nuevo.
    """
    return bool(
        re.fullmatch(
            r"\s*(?:no,?\s+)?(?:el\s+)?ultimo gasto (?:en realidad )?(?:fue|era) (?:de )?"
            r"(?:\$\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*(?:dolares|usd|\$))\s*\.?\s*",
            _sin_tildes(texto),
        )
    )


def _numero_dicho(
    valor: Any, dichos: set[Decimal], *, maximo: Decimal, paso: Decimal = Decimal("0.01")
) -> Decimal | None:
    """El valor, solo si es positivo, razonable y el usuario lo escribió."""
    monto = _monto(valor, paso)
    if monto is None or not (Decimal("0") < monto <= maximo) or monto not in dichos:
        return None
    return monto


def _gasto_referido(
    elegido: Any, gastos: list[GastoRegistrado], texto: str
) -> GastoRegistrado | None:
    mensaje = _sin_tildes(texto)
    if re.search(r"\bultimo gasto\b|\bel ultimo\b", mensaje):
        return max(gastos, key=lambda g: g.id, default=None)
    numero = re.search(r"#\s*(\d+)|gasto (?:numero |n[ro]\.? )?(\d+)\b", mensaje)
    if numero:
        buscado = int(numero.group(1) or numero.group(2))
        return next((g for g in gastos if g.id == buscado), None)
    gasto = {g.etiqueta: g for g in gastos}.get(elegido)
    if gasto is None:
        return None
    respaldado = gasto.total in numeros_de(texto) or menciona_producto(
        _sin_genericas(texto), _sin_genericas(f"{gasto.descripcion} {gasto.categoria}")
    )
    return gasto if respaldado else None


def interpretar_cambio_gasto(
    datos: Any,
    gastos: list[GastoRegistrado],
    categorias: list[str],
    hoy: date,
    texto: str,
) -> Interpretacion:
    if not isinstance(datos, dict):
        return Interpretacion("no_entendido", MENSAJE_NO_ENTENDI)
    gasto = _gasto_referido(datos.get("gasto"), gastos, texto)
    if gasto is None:
        return Interpretacion(
            "aclaracion",
            "¿Qué gasto quieres cambiar? Dime su número (por ejemplo, #12), su monto o "
            "qué se compró.",
        )

    mensaje = _sin_tildes(texto)
    nuevo: dict[str, Any] = {}
    cambios: list[Cambio] = []

    def cambiar(campo: str, etiqueta: str, valor: Any, antes: str, despues: str) -> None:
        nuevo[campo] = valor
        cambios.append(Cambio(etiqueta, antes, despues))

    # Un monto escrito como dinero manda: el modelo pequeño a veces no lo llena.
    total = _monto_con_moneda(texto, gasto.total) or _numero_dicho(
        datos.get("total"), numeros_de(texto), maximo=MONTO_MAXIMO
    )
    if total is not None and total != gasto.total:
        cambiar("total", "Monto", total, f"${gasto.total:.2f}", f"${total:.2f}")
    categoria = datos.get("categoria")
    distinta = categoria in categorias and categoria != gasto.categoria
    if distinta and menciona_producto(_sin_genericas(texto), _sin_genericas(categoria)):
        cambiar("categoria", "Categoría", categoria, gasto.categoria, categoria)
    # Lo que el usuario escribe manda sobre lo que elija el modelo.
    metodo = metodo_pago_leido(texto)
    if metodo and metodo != gasto.metodo_pago:
        antes, despues = gasto.metodo_pago.replace("_", " "), metodo.replace("_", " ")
        cambiar("metodo_pago", "Método de pago", metodo, antes, despues)
    descripcion = _texto(datos.get("descripcion"), 300)
    pide_texto = "descripcion" in mensaje or "concepto" in mensaje
    if pide_texto and descripcion and descripcion != gasto.descripcion:
        cambiar("descripcion", "Descripción", descripcion, gasto.descripcion, descripcion)
    if any(p in mensaje for p in PALABRAS_DE_FECHA):
        try:
            fecha = date.fromisoformat(str(datos.get("fecha")))
        except ValueError:
            fecha = None
        if fecha and fecha != gasto.fecha and hoy - timedelta(days=366) <= fecha <= hoy:
            cambiar("fecha", "Fecha", fecha, gasto.fecha.isoformat(), fecha.isoformat())

    if not cambios:
        return Interpretacion(
            "aclaracion",
            f"¿Qué quieres cambiar del gasto #{gasto.id} (${gasto.total:.2f}, "
            f"{gasto.categoria})? Puedo cambiar monto, categoría, pago, fecha o descripción.",
        )
    final = {
        "total": gasto.total,
        "categoria": gasto.categoria,
        "descripcion": gasto.descripcion,
        "metodo_pago": gasto.metodo_pago,
        "fecha": gasto.fecha,
        **nuevo,
    }
    propuesta = PropuestaCambioGasto(
        id_gasto=gasto.id, cambios=cambios, campos=list(nuevo), **final
    )
    return Interpretacion(
        "propuesta", f"Te propongo esto: {propuesta.resumen()}", cambio_gasto=propuesta
    )


def interpretar_producto(
    datos: Any,
    productos: list[ProductoExistente],
    categorias: list[str],
    texto: str,
) -> Interpretacion:
    if not isinstance(datos, dict):
        return Interpretacion("no_entendido", MENSAJE_NO_ENTENDI)
    dichos = numeros_de(texto)
    nombre = _texto(datos.get("nombre"), NOMBRE_MAXIMO)
    precio = _numero_dicho(datos.get("precio_venta"), dichos, maximo=MONTO_MAXIMO)
    costo = _numero_dicho(datos.get("costo"), dichos, maximo=MONTO_MAXIMO)
    minimo = _numero_dicho(
        datos.get("stock_minimo"), dichos, maximo=CANTIDAD_MAXIMA, paso=DIEZMILESIMA
    )

    existente = {f"{p.nombre} [{p.codigo}]": p for p in productos}.get(datos.get("producto"))
    if existente is not None and not menciona_producto(texto, existente.nombre):
        existente = None
    # Si piden "crear" algo que ya existe con ese nombre, no se duplica.
    mismo = next((p for p in productos if _sin_tildes(p.nombre) == _sin_tildes(nombre)), None)
    existente = existente or mismo

    if existente is not None:
        return _actualizacion(existente, nombre, precio, costo, minimo, texto)

    if not nombre or not menciona_producto(texto, nombre):
        return Interpretacion("aclaracion", "¿Cómo se llama el producto que quieres crear?")
    if not categorias:
        return Interpretacion(
            "aclaracion",
            "Primero crea una categoría de producto en Productos y vuelve a pedírmelo.",
        )
    categoria = datos.get("categoria")
    cantidad = _numero_dicho(
        datos.get("cantidad"), dichos, maximo=CANTIDAD_MAXIMA, paso=DIEZMILESIMA
    )
    tipo = datos.get("tipo")
    propuesta = PropuestaProducto(
        id_producto=None,
        nombre=nombre[:1].upper() + nombre[1:],
        categoria=categoria if categoria in categorias else categorias[0],
        tipo=tipo if tipo in TIPOS_PRODUCTO else "venta",
        unidad=_texto(datos.get("unidad"), UNIDAD_MAXIMA).upper() or "UNIDAD",
        precio_venta=precio or Decimal("0"),
        costo=costo or Decimal("0"),
        stock_minimo=minimo,
        stock_inicial=cantidad or Decimal("0"),
        cambios=[],
        campos=[],
    )
    return Interpretacion(
        "propuesta", f"Te propongo crear: {propuesta.resumen()}", producto=propuesta
    )


def _actualizacion(
    producto: ProductoExistente,
    nombre: str,
    precio: Decimal | None,
    costo: Decimal | None,
    minimo: Decimal | None,
    texto: str,
) -> Interpretacion:
    nuevo: dict[str, Any] = {}
    cambios: list[Cambio] = []
    if precio is not None and precio != producto.precio_venta:
        nuevo["precio_venta"] = precio
        cambios.append(Cambio("Precio de venta", f"${producto.precio_venta:.2f}", f"${precio:.2f}"))
    if costo is not None and costo != producto.costo:
        nuevo["costo"] = costo
        cambios.append(Cambio("Costo", f"${producto.costo:.2f}", f"${costo:.2f}"))
    if minimo is not None and minimo != producto.stock_minimo:
        antes = "—" if producto.stock_minimo is None else _numero(producto.stock_minimo)
        nuevo["stock_minimo"] = minimo
        cambios.append(Cambio("Stock mínimo", antes, _numero(minimo)))
    renombran = re.search(r"renombr|nombre|ll[aá]ma", texto.lower())
    if renombran and nombre and nombre != producto.nombre:
        nuevo["nombre"] = nombre
        cambios.append(Cambio("Nombre", producto.nombre, nombre))

    if not cambios:
        return Interpretacion(
            "aclaracion",
            f"¿Qué quieres cambiar de {producto.nombre}? Puedo cambiar precio de venta, costo, "
            "stock mínimo o nombre. Para existencias, dime cuántas llegaron o salieron.",
        )
    final = {
        "nombre": producto.nombre,
        "precio_venta": producto.precio_venta,
        "costo": producto.costo,
        "stock_minimo": producto.stock_minimo,
        **nuevo,
    }
    propuesta = PropuestaProducto(
        id_producto=producto.id,
        categoria=producto.categoria,
        tipo="venta",
        unidad=producto.unidad,
        stock_inicial=Decimal("0"),
        cambios=cambios,
        campos=list(nuevo),
        **final,
    )
    return Interpretacion(
        "propuesta", f"Te propongo esto: {propuesta.resumen()}", producto=propuesta
    )
