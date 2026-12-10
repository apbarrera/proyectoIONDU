"""Ventas contra PostgreSQL (necesitan TEST_DATABASE_URL, ver conftest.py).

Totales calculados a mano: café 2 x 4.50 = 9.00 (IVA 15 % = 1.35) y azúcar
3 x 1.10 = 3.30 (IVA 0 %) -> subtotal 12.30, IVA 1.35, total 13.65.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import DetalleVenta, MovimientoInventario, Producto, UsuarioEmpresa, Venta
from tests.tokens import crear_token


@pytest.fixture(autouse=True)
def _sesion(supabase_falso):
    """Las ventas exigen un usuario con sesión: se usa el "Supabase falso"."""


def _h(usuario, empresa_id: int | None = None) -> dict[str, str]:
    """Genera encabezados autenticados para el usuario indicado."""
    headers = {"Authorization": f"Bearer {crear_token(usuario)}"}
    if empresa_id is not None:
        headers["X-Empresa-Id"] = str(empresa_id)
    return headers


def _h_sin_sesion(empresa_id: int) -> dict[str, str]:
    """Encabezados de desarrollo sin JWT, para probar el rechazo de sesión."""
    return {"X-Empresa-Id": str(empresa_id)}


@pytest.fixture
def vendedor(empresas, nuevo_usuario):
    """Usuario de la empresa A."""
    a, _ = empresas
    return nuevo_usuario(a)


@pytest.fixture
def catalogo(client, empresas, vendedor) -> dict[str, int]:
    """Categoría, productos y un cliente en la empresa A (creados por la API)."""
    a, _ = empresas
    cat = client.post(
        "/api/product-categories",
        json={"name": "Abarrotes"},
        headers=_h(vendedor, a),
    ).json()

    def producto(
        sku: str,
        nombre: str,
        precio: float,
        iva: bool,
        stock: float,
        tipo: str = "venta",
    ) -> int:
        cuerpo = {
            "sku": sku,
            "name": nombre,
            "categoryId": cat["id"],
            "salePrice": precio,
            "vatPercentageCode": "4" if iva else "0",
            "currentStock": stock,
            "type": tipo,
        }
        respuesta = client.post(
            "/api/products",
            json=cuerpo,
            headers=_h(vendedor, a),
        )
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()["id"]

    cliente_response = client.post(
        "/api/customers",
        json={"identification": "1710000009", "name": "Juan Pérez"},
        headers=_h(vendedor, a),
    )
    assert cliente_response.status_code == 201, cliente_response.text
    cliente = cliente_response.json()

    return {
        "cafe": producto("CAF-250", "Café molido 250 g", 4.5, True, 10),
        "azucar": producto("AZU-1K", "Azúcar 1 kg", 1.1, False, 5),
        "harina": producto("HAR-INS", "Harina (insumo)", 0.8, False, 50, tipo="insumo"),
        "cliente": cliente["id"],
    }


def _vender(client, usuario, items, **extra):
    cuerpo = {"items": items, "paymentMethod": "efectivo"} | extra
    return client.post("/api/sales", json=cuerpo, headers=_h(usuario))


def _stock(db, id_producto) -> float:
    db.expire_all()
    return float(db.get(Producto, id_producto).stock_actual)


# ---------- Registrar ----------
def test_venta_completa_calcula_totales_y_descuenta_stock(client, db, catalogo, vendedor):
    response = _vender(
        client,
        vendedor,
        [
            {"productId": catalogo["cafe"], "quantity": 2},
            {"productId": catalogo["azucar"], "quantity": 3},
        ],
        customerId=catalogo["cliente"],
        observation="Entrega a domicilio",
    )
    assert response.status_code == 201
    venta = response.json()
    assert (venta["subtotal"], venta["ivaAmount"], venta["total"]) == (12.3, 1.35, 13.65)
    assert (venta["customerName"], venta["customerIdentification"]) == ("Juan Pérez", "1710000009")
    assert (venta["paymentMethod"], venta["status"]) == ("efectivo", "completada")
    assert venta["date"].endswith("-05:00")  # hora de Ecuador
    assert [(i["sku"], i["quantity"], i["unitPrice"], i["subtotal"]) for i in venta["items"]] == [
        ("CAF-250", 2.0, 4.5, 9.0),
        ("AZU-1K", 3.0, 1.1, 3.3),
    ]

    assert (_stock(db, catalogo["cafe"]), _stock(db, catalogo["azucar"])) == (8.0, 2.0)
    movimientos = db.scalars(
        select(MovimientoInventario).order_by(MovimientoInventario.id_movimiento)
    ).all()
    assert [(m.tipo_movimiento, float(m.cantidad), m.id_usuario) for m in movimientos] == [
        ("VENTA", 2.0, vendedor),
        ("VENTA", 3.0, vendedor),
    ]
    assert movimientos[0].motivo == f"Venta #{venta['number']}"


def test_sin_cliente_es_consumidor_final(client, catalogo, vendedor):
    venta = _vender(
        client,
        vendedor,
        [{"productId": catalogo["cafe"], "quantity": 1}],
    ).json()
    assert (venta["customerId"], venta["customerName"]) == (None, "CONSUMIDOR FINAL")


def test_el_descuento_se_resta_de_la_linea(client, catalogo, vendedor):
    venta = _vender(
        client,
        vendedor,
        [{"productId": catalogo["cafe"], "quantity": 2, "discount": 1}],
    ).json()
    # 2 x 4.50 - 1.00 = 8.00; IVA 15 % = 1.20
    assert (venta["subtotal"], venta["ivaAmount"], venta["total"]) == (8.0, 1.2, 9.2)


def test_sin_sesion_de_usuario_no_se_puede_registrar(client, db, empresas, catalogo, monkeypatch):
    """En desarrollo, sin token ni usuario de desarrollo (DEV_USER_ID / X-Usuario-Id) no hay
    a quién atribuir la venta: se rechaza y no se guarda nada."""
    from app.core.config import get_settings

    a, _ = empresas
    cuerpo = {
        "items": [{"productId": catalogo["cafe"], "quantity": 1}],
        "paymentMethod": "efectivo",
    }
    # Vacía y no borrada: así tampoco la toma del archivo .env local.
    monkeypatch.setenv("DEV_USER_ID", "")
    get_settings.cache_clear()
    try:
        response = client.post("/api/sales", json=cuerpo, headers=_h_sin_sesion(a))
    finally:
        get_settings.cache_clear()
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"
    assert db.scalar(select(Venta).where(Venta.id_empresa == a)) is None


def test_sin_sesion_en_produccion_responde_no_autenticado(client, empresas, catalogo, monkeypatch):
    from app.core.config import get_settings

    a, _ = empresas
    cuerpo = {
        "items": [{"productId": catalogo["cafe"], "quantity": 1}],
        "paymentMethod": "efectivo",
    }

    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    try:
        response = client.post(
            "/api/sales",
            json=cuerpo,
            headers=_h_sin_sesion(a),
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


# ---------- Stock ----------
def test_sin_stock_suficiente_no_se_guarda_nada(client, db, catalogo, vendedor):
    response = _vender(
        client,
        vendedor,
        [
            {"productId": catalogo["cafe"], "quantity": 1},
            {"productId": catalogo["azucar"], "quantity": 6},
        ],
    )
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "INSUFFICIENT_STOCK"
    assert error["details"] == [
        {
            "field": "items[1].quantity",
            "message": "Stock disponible de Azúcar 1 kg: 5.",
        }
    ]
    assert (_stock(db, catalogo["cafe"]), _stock(db, catalogo["azucar"])) == (10.0, 5.0)
    assert db.scalar(select(Venta.id_venta).limit(1)) is None


def test_se_puede_vender_exactamente_todo_el_stock(client, db, catalogo, vendedor):
    assert (
        _vender(
            client,
            vendedor,
            [{"productId": catalogo["azucar"], "quantity": 5}],
        ).status_code
        == 201
    )
    assert _stock(db, catalogo["azucar"]) == 0.0
    otra = _vender(
        client,
        vendedor,
        [{"productId": catalogo["azucar"], "quantity": 1}],
    )
    assert otra.status_code == 409


# ---------- Validaciones ----------
@pytest.mark.parametrize(
    ("items", "code"),
    [
        ([{"productId": 999999, "quantity": 1}], "PRODUCT_NOT_FOUND"),
        ([{"productId": "harina", "quantity": 1}], "PRODUCT_NOT_SELLABLE"),
        (
            [
                {"productId": "cafe", "quantity": 1},
                {"productId": "cafe", "quantity": 2},
            ],
            "DUPLICATE_PRODUCT",
        ),
        ([{"productId": "cafe", "quantity": 1, "discount": 5}], "VALIDATION_ERROR"),
    ],
)
def test_productos_invalidos(client, catalogo, vendedor, items, code):
    items = [i | {"productId": catalogo.get(i["productId"], i["productId"])} for i in items]
    response = _vender(client, vendedor, items)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code


def test_producto_desactivado_no_se_vende(client, db, catalogo, vendedor):
    db.get(Producto, catalogo["cafe"]).activo = False
    db.flush()
    response = _vender(
        client,
        vendedor,
        [{"productId": catalogo["cafe"], "quantity": 1}],
    )
    assert response.json()["error"]["code"] == "PRODUCT_INACTIVE"


def test_lista_vacia_y_metodo_de_pago_desconocido(client, catalogo, vendedor):
    assert _vender(client, vendedor, []).status_code == 422
    item = [{"productId": catalogo["cafe"], "quantity": 1}]
    assert _vender(client, vendedor, item, paymentMethod="bitcoin").status_code == 422


# ---------- Consultar ----------
def test_historial_con_filtros(client, empresas, catalogo, vendedor):
    a, _ = empresas
    primera = _vender(
        client,
        vendedor,
        [{"productId": catalogo["cafe"], "quantity": 1}],
    ).json()
    segunda = _vender(
        client,
        vendedor,
        [{"productId": catalogo["azucar"], "quantity": 1}],
        customerId=catalogo["cliente"],
        paymentMethod="transferencia",
    ).json()

    def ids(query: str = "") -> list[int]:
        return [
            v["id"]
            for v in client.get(f"/api/sales?{query}", headers=_h(vendedor, a)).json()["items"]
        ]

    assert ids() == [segunda["id"], primera["id"]]  # la más reciente primero
    assert ids("paymentMethod=transferencia") == [segunda["id"]]
    assert ids(f"customerId={catalogo['cliente']}") == [segunda["id"]]
    hoy = datetime.now(ZoneInfo("America/Guayaquil")).date()
    assert len(ids(f"from={hoy}&to={hoy}")) == 2
    assert ids(f"from={hoy + timedelta(days=1)}") == []
    detalle = client.get(f"/api/sales/{segunda['id']}", headers=_h(vendedor, a)).json()
    assert detalle == segunda

    # Búsqueda y filtros que el historial resuelve en el servidor (RF-2.6).
    assert ids("client=consumidor") == [primera["id"]]
    assert ids("product=zúcar") == [segunda["id"]]
    assert ids(f"search={primera['number']}") == [primera["id"]]
    assert ids("invoiceType=manual") == [segunda["id"], primera["id"]]
    assert ids("invoiceStatus=authorized") == []
    assert ids(f"minTotal={segunda['total']}&maxTotal={segunda['total']}") == [segunda["id"]]
    cuentas = client.get("/api/sales/counts?client=consumidor", headers=_h(vendedor, a)).json()
    assert cuentas == {"all": 1, "authorized": 0, "pending": 0, "rejected": 0, "none": 1}


# ---------- Aislamiento entre empresas ----------
def test_una_empresa_no_ve_las_ventas_ni_usa_productos_o_clientes_de_otra(
    client, empresas, catalogo, vendedor, nuevo_usuario
):
    a, b = empresas
    vendedor_b = nuevo_usuario(b)

    venta = _vender(
        client,
        vendedor,
        [{"productId": catalogo["cafe"], "quantity": 1}],
    ).json()

    assert client.get("/api/sales", headers=_h(vendedor_b, b)).json()["total"] == 0
    assert client.get(f"/api/sales/{venta['id']}", headers=_h(vendedor_b, b)).status_code == 404

    con_producto_de_a = _vender(
        client,
        vendedor_b,
        [{"productId": catalogo["cafe"], "quantity": 1}],
    )
    assert con_producto_de_a.json()["error"]["code"] == "PRODUCT_NOT_FOUND"

    con_cliente_de_a = _vender(
        client,
        vendedor_b,
        [{"productId": catalogo["cafe"], "quantity": 1}],
        customerId=catalogo["cliente"],
    )
    assert con_cliente_de_a.json()["error"]["code"] == "CUSTOMER_NOT_FOUND"


def test_detalle_rechaza_producto_de_otra_empresa(
    client, db, empresas, catalogo, vendedor, nuevo_usuario
):
    a, b = empresas
    vendedor_b = nuevo_usuario(b)

    venta = _vender(
        client,
        vendedor,
        [{"productId": catalogo["cafe"], "quantity": 1}],
    ).json()

    categoria_b = client.post(
        "/api/product-categories",
        json={"name": "Categoría B"},
        headers=_h(vendedor_b, b),
    )
    assert categoria_b.status_code == 201, categoria_b.text

    producto_b = client.post(
        "/api/products",
        json={
            "sku": "PROD-B",
            "name": "Producto empresa B",
            "categoryId": categoria_b.json()["id"],
            "salePrice": 1,
            "vatPercentageCode": "0",
            "currentStock": 5,
            "type": "venta",
        },
        headers=_h(vendedor_b, b),
    )
    assert producto_b.status_code == 201, producto_b.text

    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            DetalleVenta(
                id_empresa=a,
                id_venta=venta["id"],
                id_producto=producto_b.json()["id"],
                descripcion_libre="Producto empresa B",
                cantidad=1,
                precio_unitario=1,
                descuento=0,
                codigo_porcentaje_iva="0",
                subtotal=1,
                porcentaje_iva=0,
                valor_iva=0,
            )
        )
        db.flush()


def test_eliminar_producto_conserva_nombre_en_detalle_historico(
    client, db, empresas, catalogo, vendedor
):
    a, _ = empresas
    producto = db.get(Producto, catalogo["cafe"])
    nombre_historico = producto.nombre

    venta = Venta(
        id_empresa=a,
        id_usuario=vendedor,
        subtotal=4.50,
        iva=0.68,
        monto_total=5.18,
        tipo_origen="MANUAL",
        metodo_pago="EFECTIVO",
        estado="COMPLETADA",
    )
    db.add(venta)
    db.flush()

    detalle = DetalleVenta(
        id_empresa=a,
        id_venta=venta.id_venta,
        id_producto=producto.id_producto,
        descripcion_libre=nombre_historico,
        cantidad=1,
        precio_unitario=4.50,
        descuento=0,
        codigo_porcentaje_iva="4",
        subtotal=4.50,
        porcentaje_iva=15,
        valor_iva=0.68,
    )
    db.add(detalle)
    db.flush()
    id_venta = venta.id_venta
    id_detalle = detalle.id_detalle_venta

    db.delete(producto)
    db.flush()
    db.expire_all()

    detalle_guardado = db.get(DetalleVenta, id_detalle)
    assert detalle_guardado.id_producto is None
    assert detalle_guardado.descripcion_libre == nombre_historico

    respuesta = client.get(
        f"/api/sales/{id_venta}",
        headers=_h(vendedor, a),
    )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["items"][0]["productId"] is None
    assert respuesta.json()["items"][0]["productName"] == nombre_historico


# ---------- Quién registró la venta y estado de su factura ----------
def _factura(db, empresa_id: int, id_venta: int, estado: str, mensajes=None):
    from decimal import Decimal

    from app.models import Factura

    factura = Factura(
        id_empresa=empresa_id,
        id_venta=id_venta,
        numero_comprobante=f"001-001-{id_venta:09d}",
        clave_acceso=f"{id_venta:049d}",
        estado_autorizacion=estado,
        mensajes_sri=mensajes or [],
        subtotal=Decimal("4.50"),
        impuestos=Decimal("0.68"),
        total=Decimal("5.18"),
        fecha_emision=datetime.now(ZoneInfo("America/Guayaquil")),
    )
    db.add(factura)
    db.flush()
    return factura


def test_la_venta_dice_quien_la_registro_y_su_factura(client, db, empresas, catalogo, vendedor):
    a, _ = empresas
    venta = _vender(client, vendedor, [{"productId": catalogo["cafe"], "quantity": 1}]).json()
    assert (venta["createdById"], venta["createdBy"]) == (str(vendedor), "Ana Torres")
    assert venta["invoice"] is None
    sin_factura = client.get(f"/api/sales/{venta['id']}/invoice", headers=_h(vendedor))
    assert (sin_factura.status_code, sin_factura.json()["error"]["code"]) == (
        404,
        "INVOICE_NOT_FOUND",
    )

    rechazo = {
        "identificador": "45",
        "mensaje": "ERROR SECUENCIAL REGISTRADO",
        "informacion_adicional": None,
        "tipo": "ERROR",
    }
    _factura(db, a, venta["id"], "rechazada", [rechazo])

    detalle = client.get(f"/api/sales/{venta['id']}", headers=_h(vendedor)).json()
    factura = detalle["invoice"]
    assert (factura["invoiceNumber"], factura["authorizationStatus"]) == (
        f"001-001-{venta['id']:09d}",
        "rechazada",
    )
    assert factura["messages"][0]["message"] == "ERROR SECUENCIAL REGISTRADO"
    # El historial también la trae, sin una petición por venta.
    historial = client.get("/api/sales", headers=_h(vendedor)).json()["items"]
    assert historial[0]["invoice"]["authorizationStatus"] == "rechazada"
    assert client.get(f"/api/sales/{venta['id']}/invoice", headers=_h(vendedor)).json() == factura


# ---------- Anular (RF-2.7) ----------
def test_anular_una_venta_devuelve_el_stock(client, db, empresas, catalogo, vendedor):
    a, _ = empresas
    venta = _vender(
        client,
        vendedor,
        [
            {"productId": catalogo["cafe"], "quantity": 2},
            {"productId": catalogo["azucar"], "quantity": 3},
        ],
    ).json()
    assert (_stock(db, catalogo["cafe"]), _stock(db, catalogo["azucar"])) == (8, 2)

    url = f"/api/sales/{venta['id']}/void"
    response = client.post(url, json={"reason": "Cliente devolvió"}, headers=_h(vendedor))
    assert response.status_code == 200, response.text
    anulada = response.json()
    assert anulada["status"] == "anulada"
    assert "Cliente devolvió" in anulada["observation"]
    assert (_stock(db, catalogo["cafe"]), _stock(db, catalogo["azucar"])) == (10, 5)

    movimientos = client.get(
        "/api/inventory/movements", params={"type": "anulacion"}, headers=_h(vendedor)
    ).json()["items"]
    assert sorted(m["quantity"] for m in movimientos) == [2, 3]  # entran de vuelta
    otra_vez = client.post(url, json={"reason": "X"}, headers=_h(vendedor))
    assert (otra_vez.status_code, otra_vez.json()["error"]["code"]) == (409, "SALE_ALREADY_VOIDED")
    # Sigue en el historial, pero ya no cuenta como ingreso.
    assert client.get("/api/dashboard", headers=_h(vendedor)).json()["salesCount"] == 0


def test_no_se_anula_una_venta_con_factura_en_el_sri(client, db, empresas, catalogo, vendedor):
    a, _ = empresas
    for estado, esperado in (("autorizada", 409), ("por_autorizar", 409), ("rechazada", 200)):
        venta = _vender(client, vendedor, [{"productId": catalogo["cafe"], "quantity": 1}]).json()
        _factura(db, a, venta["id"], estado)
        response = client.post(
            f"/api/sales/{venta['id']}/void", json={"reason": "Prueba"}, headers=_h(vendedor)
        )
        assert response.status_code == esperado, (estado, response.text)
        if esperado == 409:
            assert response.json()["error"]["code"] == "SALE_HAS_INVOICE"


def test_solo_el_administrador_anula_ventas(client, empresas, catalogo, vendedor, nuevo_usuario):
    from app.models.rol import OPERATIVO

    a, _ = empresas
    venta = _vender(client, vendedor, [{"productId": catalogo["cafe"], "quantity": 1}]).json()
    operador = nuevo_usuario(a, rol=OPERATIVO)
    response = client.post(
        f"/api/sales/{venta['id']}/void", json={"reason": "X"}, headers=_h(operador)
    )
    assert (response.status_code, response.json()["error"]["code"]) == (403, "FORBIDDEN")


def test_numero_de_venta_es_correlativo_por_empresa(db, empresas, vendedor):
    a, b = empresas

    def registrar(empresa: int) -> int:
        venta = Venta(
            id_empresa=empresa,
            id_usuario=vendedor,
            subtotal=1,
            iva=0,
            monto_total=1,
            tipo_origen="MANUAL",
            metodo_pago="EFECTIVO",
        )
        db.add(venta)
        db.flush()
        return venta.numero_venta

    db.add(
        UsuarioEmpresa(
            id_usuario=vendedor,
            id_empresa=b,
            id_rol=db.scalar(select(UsuarioEmpresa.id_rol).where(UsuarioEmpresa.id_empresa == a)),
            nombre_visible="Vendedor B",
            estado="ACTIVO",
        )
    )
    db.flush()

    assert [registrar(a), registrar(a), registrar(b), registrar(a)] == [1, 2, 1, 3]


# ---------- Fecha elegida (RF-2.4) ----------
def _venta_con_fecha(client, vendedor, empresa, catalogo, fecha: str):
    return client.post(
        "/api/sales",
        json={
            "items": [{"productId": catalogo["cafe"], "quantity": 1}],
            "paymentMethod": "efectivo",
            "date": fecha,
        },
        headers=_h(vendedor, empresa),
    )


def _hoy():
    return datetime.now(ZoneInfo("America/Guayaquil")).date()


def test_una_venta_puede_registrarse_con_fecha_pasada(client, empresas, catalogo, vendedor):
    ayer = _hoy() - timedelta(days=1)

    respuesta = _venta_con_fecha(client, vendedor, empresas[0], catalogo, ayer.isoformat())

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["date"].startswith(f"{ayer.isoformat()}T12:00:00")


@pytest.mark.parametrize("dias", [1, -400])
def test_no_se_aceptan_fechas_futuras_ni_de_mas_de_un_anio(
    client, db, empresas, catalogo, vendedor, dias
):
    fecha = _hoy() + timedelta(days=dias)

    respuesta = _venta_con_fecha(client, vendedor, empresas[0], catalogo, fecha.isoformat())

    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "INVALID_SALE_DATE"
    assert db.scalar(select(Venta.id_venta)) is None


# ---------- Corregir (RF-2.7) ----------
def _corregir(client, usuario, id_venta, items, **extra):
    cuerpo = {"items": items, "paymentMethod": "transferencia", "reason": "Cantidad mal"} | extra
    return client.post(f"/api/sales/{id_venta}/correct", json=cuerpo, headers=_h(usuario))


def test_corregir_anula_la_original_y_registra_la_correcta(client, db, catalogo, vendedor):
    original = _vender(client, vendedor, [{"productId": catalogo["cafe"], "quantity": 3}]).json()

    respuesta = _corregir(
        client, vendedor, original["id"], [{"productId": catalogo["cafe"], "quantity": 1}]
    )

    assert respuesta.status_code == 201, respuesta.text
    nueva = respuesta.json()
    assert nueva["number"] == original["number"] + 1
    assert nueva["paymentMethod"] == "transferencia"
    assert nueva["observation"] == f"Corrige la venta #{original['number']}"
    assert _stock(db, catalogo["cafe"]) == 9.0
    anterior = client.get(f"/api/sales/{original['id']}", headers=_h(vendedor)).json()
    assert anterior["status"] == "anulada"
    assert "corrección: Cantidad mal" in anterior["observation"]


def test_si_la_correccion_falla_la_venta_original_queda_igual(client, db, catalogo, vendedor):
    original = _vender(client, vendedor, [{"productId": catalogo["cafe"], "quantity": 3}]).json()

    respuesta = _corregir(
        client, vendedor, original["id"], [{"productId": catalogo["cafe"], "quantity": 99}]
    )

    assert respuesta.status_code == 409
    anterior = client.get(f"/api/sales/{original['id']}", headers=_h(vendedor)).json()
    assert anterior["status"] == "completada"
    assert _stock(db, catalogo["cafe"]) == 7.0


def test_un_operativo_no_puede_corregir(client, empresas, nuevo_usuario, catalogo, vendedor):
    from app.models.rol import OPERATIVO

    operador = nuevo_usuario(empresas[0], rol=OPERATIVO)
    original = _vender(client, vendedor, [{"productId": catalogo["cafe"], "quantity": 1}]).json()

    respuesta = _corregir(
        client, operador, original["id"], [{"productId": catalogo["cafe"], "quantity": 1}]
    )

    assert respuesta.status_code == 403
