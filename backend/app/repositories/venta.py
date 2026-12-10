"""Consultas de ventas (patrón Repositorio): todas filtran por la empresa."""

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Cliente,
    DetalleVenta,
    Factura,
    MovimientoInventario,
    Producto,
    UsuarioEmpresa,
    Venta,
)
from app.repositories.comun import contiene_texto

# Venta, su cliente, su factura y el nombre de quien la registró.
FilaVenta = tuple[Venta, Cliente | None, Factura | None, str | None]


# Estado de la factura tal como lo filtra el historial.
_ESTADO_FACTURA = {
    "authorized": Factura.estado_autorizacion == "autorizada",
    "pending": Factura.estado_autorizacion.in_(("por_enviar", "por_autorizar")),
    "rejected": Factura.estado_autorizacion == "rechazada",
    "none": Factura.id_factura.is_(None),
}


class VentaRepository:
    def __init__(self, db: Session, empresa_id: int):
        self._db = db
        self._empresa_id = empresa_id

    # ---------- escritura ----------
    def bloquear_productos(self, ids: Sequence[int]) -> dict[int, Producto]:
        """Productos de la empresa, BLOQUEADOS hasta el commit (SELECT ... FOR UPDATE).

        Así dos ventas simultáneas del mismo producto no pueden descontar el mismo
        stock. Se bloquean en orden de id para que dos ventas no se esperen entre sí
        (deadlock).
        """
        stmt = (
            select(Producto)
            .where(Producto.id_empresa == self._empresa_id, Producto.id_producto.in_(ids))
            .order_by(Producto.id_producto)
            .with_for_update()
        )
        return {p.id_producto: p for p in self._db.scalars(stmt)}

    def agregar(self, objeto: Venta | DetalleVenta | MovimientoInventario) -> None:
        if isinstance(objeto, (Venta, DetalleVenta, MovimientoInventario)):
            objeto.id_empresa = self._empresa_id
        self._db.add(objeto)

    def guardar_pendientes(self) -> None:
        self._db.flush()

    # ---------- lectura ----------
    def _con_cliente(self):
        return (
            select(Venta, Cliente, Factura, UsuarioEmpresa.nombre_visible)
            .outerjoin(
                Cliente,
                (Cliente.id_cliente == Venta.id_cliente) & (Cliente.id_empresa == Venta.id_empresa),
            )
            .outerjoin(
                Factura,
                (Factura.id_venta == Venta.id_venta) & (Factura.id_empresa == Venta.id_empresa),
            )
            .outerjoin(
                UsuarioEmpresa,
                (UsuarioEmpresa.id_usuario == Venta.id_usuario)
                & (UsuarioEmpresa.id_empresa == Venta.id_empresa),
            )
            .where(Venta.id_empresa == self._empresa_id)
        )

    def _filtrar(
        self,
        stmt,
        *,
        desde: datetime | None = None,
        hasta: datetime | None = None,
        buscar: str | None = None,
        cliente: str | None = None,
        producto: str | None = None,
        monto_minimo: Decimal | None = None,
        monto_maximo: Decimal | None = None,
        tipo_factura: str | None = None,
    ):
        """Filtros del historial sobre una consulta que ya une cliente, factura y usuario."""
        nombre_cliente = func.coalesce(Cliente.nombre_razon_social, "CONSUMIDOR FINAL")
        if desde is not None:
            stmt = stmt.where(Venta.fecha >= desde)
        if hasta is not None:
            stmt = stmt.where(Venta.fecha < hasta)
        if buscar:
            condicion = contiene_texto(buscar, nombre_cliente, UsuarioEmpresa.nombre_visible)
            if buscar.lstrip("#").isdigit():
                condicion = or_(condicion, Venta.numero_venta == int(buscar.lstrip("#")))
            stmt = stmt.where(condicion)
        if cliente:
            stmt = stmt.where(contiene_texto(cliente, nombre_cliente))
        if producto:
            con_el_producto = (
                select(DetalleVenta.id_venta)
                .outerjoin(
                    Producto,
                    (Producto.id_producto == DetalleVenta.id_producto)
                    & (Producto.id_empresa == DetalleVenta.id_empresa),
                )
                .where(
                    DetalleVenta.id_empresa == self._empresa_id,
                    contiene_texto(producto, Producto.nombre, DetalleVenta.descripcion_libre),
                )
            )
            stmt = stmt.where(Venta.id_venta.in_(con_el_producto))
        if monto_minimo is not None:
            stmt = stmt.where(Venta.monto_total >= monto_minimo)
        if monto_maximo is not None:
            stmt = stmt.where(Venta.monto_total <= monto_maximo)
        if tipo_factura == "manual":
            stmt = stmt.where(Factura.id_factura.is_(None))
        elif tipo_factura == "electronic":
            stmt = stmt.where(Factura.id_factura.is_not(None))
        return stmt

    def listar(
        self,
        *,
        estado_factura: str | None = None,
        id_cliente: int | None = None,
        metodo_pago: str | None = None,
        offset: int = 0,
        limit: int = 20,
        **filtros,
    ) -> tuple[list[FilaVenta], int]:
        stmt = self._filtrar(self._con_cliente(), **filtros)
        if estado_factura is not None:
            stmt = stmt.where(_ESTADO_FACTURA[estado_factura])
        if id_cliente is not None:
            stmt = stmt.where(Venta.id_cliente == id_cliente)
        if metodo_pago is not None:
            stmt = stmt.where(Venta.metodo_pago == metodo_pago)
        total = self._db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        filas = self._db.execute(
            stmt.order_by(Venta.fecha.desc(), Venta.id_venta.desc()).offset(offset).limit(limit)
        ).all()
        return [tuple(fila) for fila in filas], total

    def contar_por_factura(self, **filtros) -> dict[str, int]:
        columnas = [func.count().label("all")] + [
            func.count().filter(condicion).label(estado)
            for estado, condicion in _ESTADO_FACTURA.items()
        ]
        stmt = self._filtrar(
            self._con_cliente().with_only_columns(*columnas, maintain_column_froms=True), **filtros
        )
        return dict(self._db.execute(stmt).one()._mapping)

    def obtener(self, id_venta: int) -> FilaVenta | None:
        fila = self._db.execute(self._con_cliente().where(Venta.id_venta == id_venta)).first()
        return tuple(fila) if fila else None

    def detalles(
        self, ids_venta: Sequence[int]
    ) -> dict[int, list[tuple[DetalleVenta, Producto | None]]]:
        """Líneas de varias ventas (de esta empresa), con su producto."""
        if not ids_venta:
            return {}
        stmt = (
            select(DetalleVenta, Producto)
            .join(
                Venta,
                (Venta.id_venta == DetalleVenta.id_venta)
                & (Venta.id_empresa == DetalleVenta.id_empresa),
            )
            .outerjoin(
                Producto,
                (Producto.id_producto == DetalleVenta.id_producto)
                & (Producto.id_empresa == DetalleVenta.id_empresa),
            )
            .where(
                DetalleVenta.id_empresa == self._empresa_id,
                DetalleVenta.id_venta.in_(ids_venta),
            )
            .order_by(DetalleVenta.id_detalle_venta)
        )
        resultado: dict[int, list[tuple[DetalleVenta, Producto | None]]] = {}
        for detalle, producto in self._db.execute(stmt).all():
            resultado.setdefault(detalle.id_venta, []).append((detalle, producto))
        return resultado
