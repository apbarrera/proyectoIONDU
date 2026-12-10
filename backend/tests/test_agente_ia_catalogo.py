"""Agente de IA: modificar un gasto (RF-6.5) y crear o actualizar productos (RF-4.5, 6.6)."""

# Las fixtures importadas se usan como parámetros, y ruff no lo sabe.
# ruff: noqa: F401, F811
from decimal import Decimal

import pytest

from app.models import Gasto, Producto
from tests.conftest import con_token
from tests.test_agente_ia import _gasto
from tests.test_agente_ia_inventario import (
    CAFE,
    _confirmar,
    _enviar,
    admin,
    cafe,
    modelo,
)

pytestmark = pytest.mark.usefixtures("supabase_falso")


def _respuesta(accion, cambio=None, producto=None):
    return {
        "accion": accion,
        "respuesta": "",
        "gasto": _gasto(total=0),
        "inventario": {"producto": CAFE, "tipo": "entrada", "cantidad": 0, "motivo": ""},
        "cambio_gasto": {
            "gasto": "(ninguno)",
            "total": 0,
            "categoria": "",
            "metodo_pago": "",
            "descripcion": "",
            "fecha": "",
        }
        | (cambio or {}),
        "producto_datos": {
            "producto": "(producto nuevo)",
            "nombre": "",
            "categoria": "Cafés",
            "tipo": "venta",
            "unidad": "UNIDAD",
            "precio_venta": 0,
            "costo": 0,
            "stock_minimo": 0,
            "cantidad": 0,
        }
        | (producto or {}),
    }


@pytest.fixture
def gasto(client, admin) -> int:
    cabeceras = con_token(admin)
    categoria = client.get("/api/expense-categories", headers=cabeceras).json()[0]["id"]
    return client.post(
        "/api/expenses",
        json={
            "categoryId": categoria,
            "total": 25,
            "description": "Fundas",
            "paymentMethod": "efectivo",
        },
        headers=cabeceras,
    ).json()["id"]


# ---------- Modificar un gasto ----------
def test_cambiar_el_monto_se_propone_y_se_aplica_al_confirmar(
    client,
    db,
    modelo,
    admin,
    cafe,
    gasto,
):
    modelo.datos = _respuesta("modificar_gasto", {"total": 30, "metodo_pago": "cheque"})

    cuerpo = _enviar(client, admin, "El último gasto en realidad fue de 30 dólares")

    propuesta = cuerpo["proposal"]
    assert propuesta["type"] == "expense_change"
    # El pago que eligió el modelo no está en el mensaje: no se cambia.
    assert [c["field"] for c in propuesta["expenseChange"]["changes"]] == ["Monto"]
    assert db.get(Gasto, gasto).monto == Decimal("25")

    confirmado = _confirmar(client, admin, cuerpo["actionId"])

    assert confirmado.json()["expenseId"] == gasto
    db.expire_all()
    assert db.get(Gasto, gasto).monto == Decimal("30")
    assert db.get(Gasto, gasto).metodo_pago == "EFECTIVO"


def test_sin_un_gasto_reconocible_pregunta(client, modelo, admin, cafe, gasto):
    modelo.datos = _respuesta("modificar_gasto", {"total": 30})

    cuerpo = _enviar(client, admin, "Cambia el arriendo a 30")

    assert cuerpo["proposal"] is None
    assert "¿Qué gasto" in cuerpo["reply"]


def test_el_monto_en_dolares_manda_y_la_palabra_gasto_no_cambia_la_categoria(
    client, modelo, admin, cafe, gasto
):
    modelo.datos = _respuesta("modificar_gasto", {"categoria": "Otros gastos operativos"})

    cuerpo = _enviar(client, admin, "El último gasto en realidad fue de 30 dólares")

    cambios = cuerpo["proposal"]["expenseChange"]["changes"]
    assert [(c["field"], c["after"]) for c in cambios] == [("Monto", "$30.00")]


@pytest.mark.parametrize(
    "frase", ["El último gasto fue de $30", "No, el ultimo gasto era de 30 dólares."]
)
def test_decir_cuanto_fue_el_ultimo_gasto_lo_corrige_aunque_el_modelo_no_lo_entienda(
    client, modelo, admin, cafe, gasto, frase
):
    modelo.datos = _respuesta("ninguna")

    cuerpo = _enviar(client, admin, frase)

    assert cuerpo["proposal"]["type"] == "expense_change"
    cambios = cuerpo["proposal"]["expenseChange"]["changes"]
    assert [(c["field"], c["after"]) for c in cambios] == [("Monto", "$30.00")]


def test_contar_un_gasto_nuevo_no_se_toma_como_correccion(client, modelo, admin, cafe, gasto):
    modelo.datos = _respuesta("ninguna")

    cuerpo = _enviar(client, admin, "El último gasto fue de $30 y hoy pagué $5 de taxi")

    assert cuerpo["proposal"] is None


# ---------- Productos ----------
def test_crear_un_producto_con_correccion(client, db, modelo, admin, cafe):
    modelo.datos = _respuesta(
        "guardar_producto",
        producto={"nombre": "té verde", "precio_venta": 2, "cantidad": 12, "costo": 9},
    )

    cuerpo = _enviar(client, admin, "Crea el producto té verde a 2 dólares, tengo 12")

    producto = cuerpo["proposal"]["product"]
    assert producto["productId"] is None
    assert (producto["name"], producto["salePrice"], producto["initialStock"]) == (
        "Té verde",
        2,
        12,
    )
    assert producto["cost"] == 0  # el 9 no estaba en el mensaje

    confirmado = _confirmar(client, admin, cuerpo["actionId"], {"salePrice": 2.5})

    assert confirmado.json()["status"] == "corregido"
    nuevo = db.get(Producto, confirmado.json()["productId"])
    assert (nuevo.codigo_principal, nuevo.precio_venta, nuevo.stock_actual) == (
        "IA-0001",
        Decimal("2.5"),
        Decimal("12"),
    )


def test_actualizar_el_precio_de_un_producto(client, db, modelo, admin, cafe):
    modelo.datos = _respuesta("guardar_producto", producto={"producto": CAFE, "precio_venta": 9})

    cuerpo = _enviar(client, admin, "El café en grano ahora se vende a 9")

    assert cuerpo["proposal"]["product"]["changes"] == [
        {"field": "Precio de venta", "before": "$8.50", "after": "$9.00"}
    ]
    assert _confirmar(client, admin, cuerpo["actionId"]).json()["productId"] == cafe
    db.expire_all()
    assert db.get(Producto, cafe).precio_venta == Decimal("9")
    assert db.get(Producto, cafe).stock_actual == Decimal("5")

    historial = client.get("/api/ai/actions", headers=con_token(admin)).json()["items"]
    assert historial[0]["productId"] == cafe
    assert historial[0]["proposal"]["type"] == "product"
