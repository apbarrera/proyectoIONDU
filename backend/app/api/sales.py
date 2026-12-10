"""Endpoints de ventas (docs/API.md, sección 8).

Solo reciben la petición y llaman al servicio; las reglas viven en app/services.
"""

from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import AuditorActual, ContextoActual, DbSession, EmpresaId, SoloAdministrador
from app.core.errors import ForbiddenError
from app.schemas.common import Page, VoidRequest
from app.schemas.venta import (
    InvoiceStatusFilter,
    InvoiceType,
    PaymentMethod,
    Sale,
    SaleCorrection,
    SaleCounts,
    SaleCreate,
    SaleFilters,
)
from app.services.venta import VentaService

router = APIRouter(tags=["Ventas"])

SaleId = Annotated[int, Path(gt=0)]


@router.post("/sales", response_model=Sale, status_code=201)
def create_sale(datos: SaleCreate, contexto: ContextoActual, db: DbSession, auditor: AuditorActual):
    # La venta guarda qué usuario la hizo: el encabezado de desarrollo no tiene usuario.
    if contexto.usuario is None:
        raise ForbiddenError(
            "Para registrar ventas debes iniciar sesión con tu usuario.",
            code="USER_SESSION_REQUIRED",
        )
    venta = VentaService(db, contexto.empresa_id).crear(datos, contexto.usuario.id)
    auditor.registrar(
        "ventas",
        "Registró venta",
        f"Venta #{venta.number} por ${venta.total:.2f} "
        f"a {venta.customer_name or 'consumidor final'}.",
        entidad="venta",
        id_entidad=venta.id,
    )
    return venta


def sale_filters(
    desde: Annotated[date | None, Query(alias="from")] = None,  # "from" es palabra reservada
    hasta: Annotated[date | None, Query(alias="to")] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    client: Annotated[str | None, Query(max_length=100)] = None,
    product: Annotated[str | None, Query(max_length=100)] = None,
    min_total: Annotated[Decimal | None, Query(alias="minTotal", ge=0)] = None,
    max_total: Annotated[Decimal | None, Query(alias="maxTotal", ge=0)] = None,
    invoice_type: Annotated[InvoiceType | None, Query(alias="invoiceType")] = None,
) -> SaleFilters:
    """Filtros del historial (RF-2.6), compartidos por la lista y sus contadores."""
    return SaleFilters(
        desde=desde,
        hasta=hasta,
        search=search,
        client=client,
        product=product,
        min_total=min_total,
        max_total=max_total,
        invoice_type=invoice_type,
    )


Filtros = Annotated[SaleFilters, Depends(sale_filters)]


@router.get("/sales", response_model=Page[Sale])
def list_sales(
    empresa_id: EmpresaId,
    db: DbSession,
    filtros: Filtros,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
    invoice_status: Annotated[InvoiceStatusFilter | None, Query(alias="invoiceStatus")] = None,
    customer_id: Annotated[int | None, Query(alias="customerId", gt=0)] = None,
    payment_method: Annotated[PaymentMethod | None, Query(alias="paymentMethod")] = None,
):
    return VentaService(db, empresa_id).listar(
        page=page,
        page_size=page_size,
        filtros=filtros,
        invoice_status=invoice_status,
        customer_id=customer_id,
        payment_method=payment_method,
    )


# Antes de /sales/{id}: si no, "counts" se tomaría como un número de venta.
@router.get("/sales/counts", response_model=SaleCounts)
def count_sales(empresa_id: EmpresaId, db: DbSession, filtros: Filtros):
    return VentaService(db, empresa_id).contar(filtros)


@router.get("/sales/{id}", response_model=Sale)
def get_sale(id: SaleId, empresa_id: EmpresaId, db: DbSession):
    return VentaService(db, empresa_id).obtener(id)


# RF-2.7: solo el Administrador anula; la venta queda en el historial como "anulada".
@router.post("/sales/{id}/void", response_model=Sale)
def void_sale(
    id: SaleId,
    datos: VoidRequest,
    contexto: SoloAdministrador,
    db: DbSession,
    auditor: AuditorActual,
):
    if contexto.usuario is None:
        raise ForbiddenError(
            "Para anular ventas debes iniciar sesión con tu usuario.",
            code="USER_SESSION_REQUIRED",
        )
    venta = VentaService(db, contexto.empresa_id).anular(
        id, datos.reason, contexto.usuario.id, contexto.nombre
    )
    auditor.registrar(
        "ventas",
        "Anuló venta",
        f"Venta #{venta.number} por ${venta.total:.2f}. Motivo: {datos.reason}",
        entidad="venta",
        id_entidad=id,
    )
    return venta


# RF-2.7: solo el Administrador corrige una venta manual (sin factura o con una rechazada).
@router.post("/sales/{id}/correct", response_model=Sale, status_code=201)
def correct_sale(
    id: SaleId,
    datos: SaleCorrection,
    contexto: SoloAdministrador,
    db: DbSession,
    auditor: AuditorActual,
):
    if contexto.usuario is None:
        raise ForbiddenError(
            "Para corregir ventas debes iniciar sesión con tu usuario.",
            code="USER_SESSION_REQUIRED",
        )
    anulada, nueva = VentaService(db, contexto.empresa_id).corregir(
        id, datos, contexto.usuario.id, contexto.nombre
    )
    auditor.registrar(
        "ventas",
        "Corrigió venta",
        f"Venta #{anulada.number} (${anulada.total:.2f}) reemplazada por la "
        f"#{nueva.number} (${nueva.total:.2f}). Motivo: {datos.reason}",
        entidad="venta",
        id_entidad=nueva.id,
    )
    return nueva
