"""Agente de IA: interpreta mensajes, guarda la propuesta y la ejecuta al confirmarla.

- La propuesta queda guardada en `accion_ia` (estado PENDIENTE). Al confirmar se ejecuta
  esa misma propuesta, con las correcciones permitidas, por el servicio de gastos o de
  inventario: el navegador no puede pedirle al agente que haga otra cosa (RF-6.9).
- Cada llamada al modelo suma sus tokens en `consumo_tokens` (RF-6.14).
- Cualquier usuario de la empresa puede confirmar o cancelar (RF-6.11), salvo los
  ajustes por conteo, que son solo del Administrador (RF-4.8).
"""

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import TIMEZONE
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)
from app.ia.agente import (
    Interpretacion,
    ProductoDisponible,
    PropuestaGasto,
    PropuestaInventario,
    esquema,
    interpretar,
    interpretar_imagen,
    prompt_imagen,
    prompt_sistema,
)
from app.ia.agente_catalogo import (
    GUARDAR_PRODUCTO,
    MODIFICAR_GASTO,
    GastoRegistrado,
    ProductoExistente,
    PropuestaCambioGasto,
    PropuestaProducto,
    ampliar_esquema,
    interpretar_cambio_gasto,
    interpretar_producto,
    prompt_catalogo,
)
from app.ia.cliente import ModeloLenguaje, RespuestaModelo
from app.ia.voz import Transcriptor, detectar_formato
from app.models import (
    AccionIA,
    CategoriaGasto,
    CategoriaProducto,
    ConsumoTokens,
    Empresa,
    Gasto,
    Producto,
    Usuario,
    UsuarioEmpresa,
)
from app.schemas.agente_ia import (
    AiAction,
    AiChange,
    AiConfirm,
    AiExpenseChangeProposal,
    AiExpenseProposal,
    AiInventoryProposal,
    AiProductProposal,
    AiProposal,
    AiPurchase,
    AiReply,
)
from app.schemas.common import Page
from app.schemas.gasto import ExpenseCreate, ExpenseItem, ExpenseUpdate
from app.schemas.inventario import AdjustmentCreate, MovementCreate
from app.schemas.producto import ProductCreate, ProductUpdate
from app.services.consumo_ia import ConsumoIAService
from app.services.gasto import CategoriaGastoService, GastoService
from app.services.inventario import InventarioService
from app.services.producto import CategoriaProductoService, ProductoService

ZONA = ZoneInfo(TIMEZONE)
PENDIENTE = "PENDIENTE"
CONFIRMADO = "CONFIRMADO"
CORREGIDO = "CORREGIDO"
CANCELADO = "CANCELADO"
SIN_PROPUESTA = "SIN_PROPUESTA"
ESTADOS_API = {
    PENDIENTE: "pendiente",
    CONFIRMADO: "confirmado",
    CORREGIDO: "corregido",
    CANCELADO: "cancelado",
    SIN_PROPUESTA: "sin_propuesta",
}
# Productos que se le muestran al modelo (los activos de la empresa, por nombre).
MAX_PRODUCTOS = 300
# Gastos recientes que se le muestran para poder corregirlos (RF-6.5).
MAX_GASTOS = 20
TIPOS_DE_PROPUESTA = (
    ("propuesta", PropuestaGasto),
    ("propuesta_inventario", PropuestaInventario),
    ("propuesta_cambio_gasto", PropuestaCambioGasto),
    ("propuesta_producto", PropuestaProducto),
)
SOLO_ADMIN_AJUSTA = (
    "Los ajustes por conteo físico los confirma un Administrador. Si llegó o salió "
    "mercadería, dímelo como entrada o salida."
)


def _cambios_api(cambios) -> list[AiChange]:
    return [AiChange(field=c.campo, before=c.antes, after=c.despues) for c in cambios]


class ServicioAgente:
    def __init__(
        self,
        db: Session,
        empresa_id: int,
        usuario_id: uuid.UUID | None,
        modelo: ModeloLenguaje | None = None,
        *,
        es_administrador: bool = False,
    ):
        self.db = db
        self.empresa_id = empresa_id
        self.usuario_id = usuario_id
        self.modelo = modelo
        self.es_administrador = es_administrador

    # ---------- Interpretar ----------
    def interpretar(
        self, texto: str, *, instruccion: str | None = None, extra: dict | None = None
    ) -> AiReply:
        self._exigir_modelo()
        categorias = self._categorias()
        productos = self._productos()
        hoy = datetime.now(ZONA).date()
        gastos = self._gastos()
        categorias_producto = list(self._categorias_producto())
        sistema = prompt_sistema(list(categorias), productos, hoy) + prompt_catalogo(
            gastos, categorias_producto
        )
        respuesta = self.modelo.completar_json(
            [
                {"role": "system", "content": sistema},
                {"role": "user", "content": texto},
            ],
            ampliar_esquema(
                esquema(list(categorias), productos),
                list(categorias),
                gastos,
                productos,
                categorias_producto,
            ),
        )
        accion = respuesta.datos.get("accion")
        if accion == MODIFICAR_GASTO:
            interpretacion = interpretar_cambio_gasto(
                respuesta.datos.get("cambio_gasto"), gastos, list(categorias), hoy, texto
            )
        elif accion == GUARDAR_PRODUCTO:
            interpretacion = interpretar_producto(
                respuesta.datos.get("producto_datos"),
                self._productos_existentes(),
                categorias_producto,
                texto,
            )
        else:
            interpretacion = interpretar(respuesta.datos, list(categorias), hoy, productos, texto)
        return self._proponer(respuesta, interpretacion, categorias, instruccion or texto, extra)

    def interpretar_voz(self, audio: bytes, transcriptor: Transcriptor | None) -> AiReply:
        """Transcribe el audio y lo interpreta como si se hubiera escrito (RF-6.4)."""
        self._exigir_modelo()
        if transcriptor is None:
            raise ServiceUnavailableError(
                "La entrada por voz no está configurada en este servidor.",
                code="AI_VOICE_NOT_CONFIGURED",
            )
        transcripcion = transcriptor.transcribir(audio, detectar_formato(audio))
        if not transcripcion.texto:
            return AiReply(
                action_id=None,
                reply="No logré entender el audio. Intenta de nuevo, más cerca del micrófono.",
                proposal=None,
                transcript="",
            )
        respuesta = self.interpretar(
            transcripcion.texto,
            instruccion=f"[Voz] {transcripcion.texto}",
            extra={"entrada": "voz", "modelo_voz": transcripcion.modelo},
        )
        return respuesta.model_copy(update={"transcript": transcripcion.texto})

    def interpretar_imagen(self, imagen: str, texto: str | None = None) -> AiReply:
        """`imagen` es la foto ya validada y reducida, como data URL (app.ia.imagen)."""
        self._exigir_modelo(vision=True)
        categorias = self._categorias()
        productos = self._productos()
        hoy = datetime.now(ZONA).date()
        empresa = self.db.get(Empresa, self.empresa_id)
        categorias_producto = list(self._categorias_producto())
        # Con una foto no se modifican gastos: solo se registra o se crea un producto.
        sistema = (
            prompt_sistema(list(categorias), productos, hoy, con_imagen=True)
            + prompt_catalogo([], categorias_producto)
            + prompt_imagen(empresa.razon_social, empresa.ruc)
        )
        indicacion = texto or "Interpreta esta imagen."
        respuesta = self.modelo.completar_json(
            [
                {"role": "system", "content": sistema},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": indicacion},
                        {"type": "image_url", "image_url": {"url": imagen}},
                    ],
                },
            ],
            ampliar_esquema(
                esquema(list(categorias), productos, con_lectura=True),
                list(categorias),
                [],
                productos,
                categorias_producto,
            ),
        )
        interpretacion, lectura = interpretar_imagen(
            respuesta.datos, list(categorias), hoy, productos, texto
        )
        datos = respuesta.datos
        es_producto = datos.get("accion") == GUARDAR_PRODUCTO
        if es_producto and datos.get("tipo_imagen") != "otra_cosa":
            interpretacion = interpretar_producto(
                datos.get("producto_datos"),
                self._productos_existentes(),
                categorias_producto,
                f"{texto or ''} {lectura}",
            )
        return self._proponer(
            respuesta,
            interpretacion,
            categorias,
            f"[Imagen] {texto}" if texto else "[Imagen]",
            extra={"entrada": "imagen", "lectura": lectura},
        )

    def _exigir_modelo(self, *, vision: bool = False) -> None:
        if self.modelo is None:
            if vision:
                raise ServiceUnavailableError(
                    "La lectura de imágenes no está configurada en este servidor.",
                    code="AI_VISION_NOT_CONFIGURED",
                )
            raise ServiceUnavailableError(
                "El agente de IA no está configurado en este servidor.", code="AI_NOT_CONFIGURED"
            )
        # RNF-12: con el límite mensual alcanzado no se llama al modelo (ni al de voz).
        ConsumoIAService(self.db, self.empresa_id).exigir_cupo()

    def _proponer(
        self,
        respuesta: RespuestaModelo,
        interpretacion: Interpretacion,
        categorias: dict[str, int],
        instruccion: str,
        extra: dict | None = None,
    ) -> AiReply:
        self.db.add(
            ConsumoTokens(
                id_empresa=self.empresa_id,
                modelo_ia=respuesta.modelo,
                tokens_prompt=respuesta.tokens_prompt,
                tokens_completado=respuesta.tokens_completado,
            )
        )

        inventario = interpretacion.inventario
        if inventario and inventario.tipo == "ajuste" and not self.es_administrador:
            interpretacion = Interpretacion("aclaracion", SOLO_ADMIN_AJUSTA)

        por_clave = {
            "propuesta": interpretacion.gasto,
            "propuesta_inventario": interpretacion.inventario,
            "propuesta_cambio_gasto": interpretacion.cambio_gasto,
            "propuesta_producto": interpretacion.producto,
        }
        propuesta = next((p for p in por_clave.values() if p is not None), None)
        hay_propuesta = propuesta is not None
        tipos = {
            "propuesta": "registrar_gasto",
            "propuesta_inventario": "movimiento_inventario",
            "propuesta_cambio_gasto": MODIFICAR_GASTO,
            "propuesta_producto": GUARDAR_PRODUCTO,
        }
        accion = AccionIA(
            id_empresa=self.empresa_id,
            id_usuario=self.usuario_id,
            tipo_accion=next(
                (tipos[c] for c, p in por_clave.items() if p is not None), interpretacion.tipo
            ),
            instruccion_recibida=instruccion,
            payload_json={
                "respuesta": interpretacion.respuesta,
                **{c: p.como_json() if p else None for c, p in por_clave.items()},
                "modelo": respuesta.modelo,
                **(extra or {}),
            },
            estado=PENDIENTE if hay_propuesta else SIN_PROPUESTA,
        )
        self.db.add(accion)
        self.db.commit()

        return AiReply(
            action_id=accion.id_accion_ia if hay_propuesta else None,
            reply=interpretacion.respuesta,
            proposal=self._propuesta_api(propuesta, categorias) if hay_propuesta else None,
        )

    # ---------- Confirmar y cancelar ----------
    def confirmar(self, id_accion: int, correcciones: AiConfirm) -> tuple[AccionIA, dict[str, int]]:
        """Ejecuta la propuesta. Devuelve la acción y el id de lo que se guardó, con la
        clave `expense_id`, `movement_id` o `product_id`."""
        accion = self._pendiente(id_accion)
        cambios = correcciones.model_dump(exclude_unset=True, exclude_none=True)
        datos = accion.payload_json
        if datos.get("propuesta_inventario"):
            return accion, {"movement_id": self._confirmar_inventario(accion, datos, cambios)}
        if datos.get("propuesta_cambio_gasto"):
            return accion, {"expense_id": self._confirmar_cambio_gasto(accion, datos, cambios)}
        if datos.get("propuesta_producto"):
            return accion, {"product_id": self._confirmar_producto(accion, datos, cambios)}
        return accion, {"expense_id": self._confirmar_gasto(accion, datos, cambios)}

    def _confirmar_cambio_gasto(self, accion: AccionIA, datos: dict, cambios: dict) -> int:
        propuesta = PropuestaCambioGasto.desde_json(datos["propuesta_cambio_gasto"])
        categorias = self._categorias()
        # Solo se escribe lo que la propuesta cambia o lo que el usuario corrigió.
        valores: dict = {}
        if "categoria" in propuesta.campos:
            valores["category_id"] = categorias.get(propuesta.categoria)
        for campo, nombre in (
            ("total", "total"),
            ("descripcion", "description"),
            ("metodo_pago", "payment_method"),
            ("fecha", "date"),
        ):
            if campo in propuesta.campos:
                valores[nombre] = getattr(propuesta, campo)
        permitidos = ("category_id", "total", "iva_amount", "description", "payment_method", "date")
        valores.update({c: v for c, v in cambios.items() if c in permitidos})
        if "category_id" in valores and valores["category_id"] not in categorias.values():
            raise UnprocessableError("La categoría no existe.", code="CATEGORY_NOT_FOUND")
        if "date" in valores:
            valores["date"] = datetime.combine(valores["date"], time(12, 0), ZONA)

        accion.estado = CORREGIDO if cambios else CONFIRMADO
        GastoService(self.db, self.empresa_id).actualizar(
            propuesta.id_gasto, ExpenseUpdate(**valores)
        )
        accion.payload_json = {**datos, "id_gasto": propuesta.id_gasto}
        self.db.commit()
        return propuesta.id_gasto

    def _confirmar_producto(self, accion: AccionIA, datos: dict, cambios: dict) -> int:
        propuesta = PropuestaProducto.desde_json(datos["propuesta_producto"])
        servicio = ProductoService(self.db, self.empresa_id)
        categorias = self._categorias_producto()
        accion.estado = CORREGIDO if cambios else CONFIRMADO

        if propuesta.id_producto is None:
            minimo = cambios.get("min_stock", propuesta.stock_minimo)
            id_categoria = cambios.get("category_id") or categorias.get(propuesta.categoria, 0)
            producto = servicio.crear(
                ProductCreate(
                    sku=self._codigo_libre(),
                    name=cambios.get("name", propuesta.nombre),
                    category_id=id_categoria,
                    type=propuesta.tipo,
                    unit=propuesta.unidad,
                    sale_price=cambios.get("sale_price", propuesta.precio_venta),
                    cost=cambios.get("cost", propuesta.costo),
                    current_stock=cambios.get("quantity", propuesta.stock_inicial),
                    min_stock=minimo,
                )
            )
        else:
            valores = {
                nombre: getattr(propuesta, campo)
                for campo, nombre in (
                    ("nombre", "name"),
                    ("precio_venta", "sale_price"),
                    ("costo", "cost"),
                    ("stock_minimo", "min_stock"),
                )
                if campo in propuesta.campos
            }
            permitidos = ("name", "sale_price", "cost", "min_stock")
            valores.update({c: v for c, v in cambios.items() if c in permitidos})
            producto = servicio.actualizar(propuesta.id_producto, ProductUpdate(**valores))

        accion.payload_json = {**datos, "id_producto": producto.id}
        self.db.commit()
        return producto.id

    def _confirmar_gasto(self, accion: AccionIA, datos: dict, cambios: dict) -> int:
        propuesta = PropuestaGasto.desde_json(datos["propuesta"])
        categorias = self._categorias()

        id_categoria = cambios.get("category_id") or categorias.get(propuesta.categoria)
        if id_categoria not in categorias.values():
            raise UnprocessableError("La categoría no existe.", code="CATEGORY_NOT_FOUND")
        total = Decimal(cambios.get("total", propuesta.total))
        iva = Decimal(cambios.get("iva_amount", propuesta.iva))
        descripcion = cambios.get("description", propuesta.descripcion)
        if propuesta.proveedor and "description" not in cambios:
            descripcion = f"{descripcion} ({propuesta.proveedor})"
        fecha: date | None = cambios.get("date", propuesta.fecha)

        # Con compra, el gasto y el stock se guardan en la misma transacción (RF-4.4).
        items = []
        if propuesta.compra:
            cantidad = Decimal(cambios.get("quantity", propuesta.compra.cantidad))
            if cantidad <= 0:
                raise UnprocessableError(
                    "La cantidad debe ser mayor que 0.", code="INVALID_QUANTITY"
                )
            items = [ExpenseItem(product_id=propuesta.compra.id_producto, quantity=cantidad)]

        gasto_nuevo = ExpenseCreate(
            items=items,
            category_id=id_categoria,
            total=total,
            iva_amount=iva,
            description=descripcion,
            payment_method=cambios.get("payment_method", propuesta.metodo_pago),
            date=datetime.combine(fecha, time(12, 0), ZONA) if fecha else None,
        )

        # El estado cambia en la misma transacción que crea el gasto: no se puede
        # confirmar dos veces aunque lleguen dos peticiones a la vez (fila bloqueada).
        accion.estado = CORREGIDO if cambios else CONFIRMADO
        gasto = GastoService(self.db, self.empresa_id).crear(gasto_nuevo, self.usuario_id)
        accion.payload_json = {**datos, "id_gasto": gasto.id}
        self.db.commit()
        return gasto.id

    def _confirmar_inventario(self, accion: AccionIA, datos: dict, cambios: dict) -> int:
        propuesta = PropuestaInventario.desde_json(datos["propuesta_inventario"])
        if propuesta.tipo == "ajuste" and not self.es_administrador:
            raise ForbiddenError(
                "Los ajustes por conteo físico los confirma un Administrador.",
                code="ADMIN_REQUIRED",
            )
        cantidad = Decimal(cambios.get("quantity", propuesta.cantidad))
        if propuesta.tipo != "ajuste" and cantidad <= 0:
            raise UnprocessableError("La cantidad debe ser mayor que 0.", code="INVALID_QUANTITY")

        # Mismo patrón que el gasto: el estado y el movimiento se guardan juntos.
        accion.estado = CORREGIDO if cambios else CONFIRMADO
        servicio = InventarioService(self.db, self.empresa_id)
        if propuesta.tipo == "ajuste":
            resultado = servicio.ajustar(
                AdjustmentCreate(
                    product_id=propuesta.id_producto, new_stock=cantidad, reason=propuesta.motivo
                ),
                self.usuario_id,
            )
        else:
            resultado = servicio.registrar_movimiento(
                MovementCreate(
                    product_id=propuesta.id_producto,
                    type=propuesta.tipo,
                    quantity=cantidad,
                    reason=propuesta.motivo,
                ),
                self.usuario_id,
            )
        accion.payload_json = {**datos, "id_movimiento": resultado.id}
        self.db.commit()
        return resultado.id

    def cancelar(self, id_accion: int) -> AccionIA:
        accion = self._pendiente(id_accion)
        accion.estado = CANCELADO
        self.db.commit()
        return accion

    # ---------- Historial ----------
    def historial(self, *, page: int, page_size: int) -> Page[AiAction]:
        filtro = AccionIA.id_empresa == self.empresa_id
        total = self.db.scalar(select(func.count()).select_from(AccionIA).where(filtro))
        filas = self.db.execute(
            select(AccionIA, UsuarioEmpresa.nombre_visible, Usuario.email)
            .outerjoin(Usuario, Usuario.id == AccionIA.id_usuario)
            .outerjoin(
                UsuarioEmpresa,
                (UsuarioEmpresa.id_usuario == AccionIA.id_usuario)
                & (UsuarioEmpresa.id_empresa == AccionIA.id_empresa),
            )
            .where(filtro)
            .order_by(AccionIA.fecha.desc(), AccionIA.id_accion_ia.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        categorias = self._categorias()
        items = []
        for accion, nombre, email in filas:
            datos = accion.payload_json or {}
            propuesta = next(
                (tipo.desde_json(datos[c]) for c, tipo in TIPOS_DE_PROPUESTA if datos.get(c)),
                None,
            )
            items.append(
                AiAction(
                    id=accion.id_accion_ia,
                    timestamp=accion.fecha,
                    user_name=nombre or email or "Usuario",
                    instruction=accion.instruccion_recibida,
                    reply=datos.get("respuesta", ""),
                    proposal=(self._propuesta_api(propuesta, categorias) if propuesta else None),
                    status=ESTADOS_API.get(accion.estado, "sin_propuesta"),
                    expense_id=datos.get("id_gasto"),
                    movement_id=datos.get("id_movimiento"),
                    product_id=datos.get("id_producto"),
                    input_type=datos.get("entrada", "texto"),
                )
            )
        return Page(items=items, total=total, page=page, page_size=page_size)

    # ---------- Internos ----------
    def _categorias(self) -> dict[str, int]:
        return {c.name: c.id for c in CategoriaGastoService(self.db, self.empresa_id).listar()}

    def _productos(self) -> list[ProductoDisponible]:
        filas = self.db.execute(
            select(
                Producto.id_producto,
                Producto.nombre,
                Producto.codigo_principal,
                Producto.unidad_medida,
                Producto.stock_actual,
            )
            .where(Producto.id_empresa == self.empresa_id, Producto.activo.is_(True))
            .order_by(Producto.nombre)
            .limit(MAX_PRODUCTOS)
        ).all()
        return [ProductoDisponible(*fila) for fila in filas]

    def _productos_existentes(self) -> list[ProductoExistente]:
        filas = self.db.execute(
            select(
                Producto.id_producto,
                Producto.nombre,
                Producto.codigo_principal,
                CategoriaProducto.nombre,
                Producto.unidad_medida,
                Producto.precio_venta,
                Producto.precio_compra,
                Producto.stock_minimo,
            )
            .join(
                CategoriaProducto,
                CategoriaProducto.id_categoria_producto == Producto.id_categoria_producto,
            )
            .where(Producto.id_empresa == self.empresa_id, Producto.activo.is_(True))
            .order_by(Producto.nombre)
            .limit(MAX_PRODUCTOS)
        ).all()
        return [ProductoExistente(*fila) for fila in filas]

    def _categorias_producto(self) -> dict[str, int]:
        return {c.name: c.id for c in CategoriaProductoService(self.db, self.empresa_id).listar()}

    def _gastos(self) -> list[GastoRegistrado]:
        filas = self.db.execute(
            select(Gasto, CategoriaGasto.nombre)
            .join(CategoriaGasto, CategoriaGasto.id_categoria_gasto == Gasto.id_categoria_gasto)
            .where(Gasto.id_empresa == self.empresa_id, Gasto.estado != "ANULADO")
            .order_by(Gasto.fecha.desc(), Gasto.id_gasto.desc())
            .limit(MAX_GASTOS)
        ).all()
        return [
            GastoRegistrado(
                id=g.id_gasto,
                total=g.monto,
                categoria=categoria,
                descripcion=g.concepto,
                metodo_pago=g.metodo_pago.lower(),
                fecha=g.fecha.astimezone(ZONA).date(),
            )
            for g, categoria in filas
        ]

    def _codigo_libre(self) -> str:
        """Código interno para un producto creado por el agente: IA-0001, IA-0002..."""
        usados = set(
            self.db.scalars(
                select(Producto.codigo_principal).where(Producto.id_empresa == self.empresa_id)
            )
        )
        numero = 1
        while f"IA-{numero:04d}" in usados:
            numero += 1
        return f"IA-{numero:04d}"

    def _pendiente(self, id_accion: int) -> AccionIA:
        accion = self.db.scalar(
            select(AccionIA)
            .where(AccionIA.id_accion_ia == id_accion, AccionIA.id_empresa == self.empresa_id)
            .with_for_update()
        )
        if accion is None:
            raise NotFoundError("La propuesta no existe.", code="AI_ACTION_NOT_FOUND")
        if accion.estado != PENDIENTE:
            raise ConflictError(
                "Esta propuesta ya fue confirmada o cancelada.", code="AI_ACTION_RESOLVED"
            )
        return accion

    def _propuesta_api(self, propuesta, categorias: dict[str, int]) -> AiProposal:
        if isinstance(propuesta, PropuestaCambioGasto):
            return AiProposal(
                type="expense_change",
                summary=propuesta.resumen(),
                expense_change=AiExpenseChangeProposal(
                    expense_id=propuesta.id_gasto,
                    total=propuesta.total,
                    category_id=categorias.get(propuesta.categoria, 0),
                    category_name=propuesta.categoria,
                    description=propuesta.descripcion,
                    payment_method=propuesta.metodo_pago,
                    date=propuesta.fecha,
                    changes=_cambios_api(propuesta.cambios),
                ),
            )
        if isinstance(propuesta, PropuestaProducto):
            return AiProposal(
                type="product",
                summary=propuesta.resumen(),
                product=AiProductProposal(
                    product_id=propuesta.id_producto,
                    name=propuesta.nombre,
                    category_id=self._categorias_producto().get(propuesta.categoria, 0),
                    category_name=propuesta.categoria,
                    unit=propuesta.unidad,
                    sale_price=propuesta.precio_venta,
                    cost=propuesta.costo,
                    min_stock=propuesta.stock_minimo,
                    initial_stock=propuesta.stock_inicial,
                    changes=_cambios_api(propuesta.cambios),
                ),
            )
        if isinstance(propuesta, PropuestaInventario):
            inventario = propuesta
            return AiProposal(
                type="inventory",
                summary=inventario.resumen(),
                inventory=AiInventoryProposal(
                    product_id=inventario.id_producto,
                    product_name=inventario.producto,
                    type=inventario.tipo,
                    quantity=inventario.cantidad,
                    unit=inventario.unidad,
                    current_stock=inventario.stock_actual,
                    resulting_stock=inventario.stock_resultante,
                    reason=inventario.motivo,
                ),
            )
        gasto = propuesta
        compra = gasto.compra
        return AiProposal(
            type="expense",
            summary=gasto.resumen(),
            expense=AiExpenseProposal(
                total=gasto.total,
                iva_amount=gasto.iva,
                category_id=categorias.get(gasto.categoria, 0),
                category_name=gasto.categoria,
                description=gasto.descripcion,
                supplier_name=gasto.proveedor,
                payment_method=gasto.metodo_pago,
                date=gasto.fecha,
                purchase=AiPurchase(
                    product_id=compra.id_producto,
                    product_name=compra.producto,
                    quantity=compra.cantidad,
                    unit=compra.unidad,
                    current_stock=compra.stock_actual,
                    resulting_stock=compra.stock_resultante,
                )
                if compra
                else None,
            ),
        )
