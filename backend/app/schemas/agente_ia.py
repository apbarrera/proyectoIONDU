"""Schemas del agente de IA (docs/API.md, sección 15)."""

import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas.common import Amount, ApiInput, ApiModel
from app.schemas.gasto import ExpensePaymentMethod
from app.schemas.inventario import SignedQuantity

AiActionStatus = Literal["pendiente", "confirmado", "corregido", "cancelado", "sin_propuesta"]


class AiMessageInput(ApiInput):
    text: str = Field(min_length=1, max_length=2000)


# ---------- Consumo de tokens (RF-6.14) ----------
class AiUsageMonth(ApiModel):
    month: str  # AAAA-MM
    used: int


class AiUsage(ApiModel):
    monthly_limit: int | None  # None: sin límite
    used: int  # tokens del mes actual (Ecuador)
    remaining: int | None
    percent_used: float | None
    near_limit: bool  # 80 % o más del límite
    limit_reached: bool
    history: list[AiUsageMonth]  # últimos 6 meses, del más antiguo al actual


class AiUsageLimitUpdate(ApiInput):
    monthly_limit: int | None = Field(ge=0, le=1_000_000_000)


class AiPurchase(ApiModel):
    """Entrada al inventario que se guarda junto con el gasto (RF-6.8)."""

    product_id: int
    product_name: str
    quantity: SignedQuantity
    unit: str
    current_stock: SignedQuantity
    resulting_stock: SignedQuantity


class AiExpenseProposal(ApiModel):
    total: Amount
    iva_amount: Amount
    category_id: int
    category_name: str
    description: str
    supplier_name: str | None
    payment_method: ExpensePaymentMethod
    date: dt.date | None
    purchase: AiPurchase | None = None


class AiInventoryProposal(ApiModel):
    product_id: int
    product_name: str
    type: Literal["entrada", "salida", "ajuste"]
    # Entrada y salida: cuánto entra o sale. Ajuste: el stock contado.
    quantity: SignedQuantity
    unit: str
    current_stock: SignedQuantity
    resulting_stock: SignedQuantity
    reason: str


class AiChange(ApiModel):
    field: str  # nombre para mostrar: "Monto", "Precio de venta"...
    before: str
    after: str


class AiExpenseChangeProposal(ApiModel):
    """El gasto ya registrado, tal como quedaría (RF-6.5)."""

    expense_id: int
    total: Amount
    category_id: int
    category_name: str
    description: str
    payment_method: ExpensePaymentMethod
    date: dt.date
    changes: list[AiChange]


class AiProductProposal(ApiModel):
    """Producto nuevo, o los datos que cambian de uno existente (RF-4.5 y RF-6.6)."""

    product_id: int | None  # None: se creará
    name: str
    category_id: int
    category_name: str
    unit: str
    sale_price: Amount
    cost: Amount
    min_stock: SignedQuantity | None
    initial_stock: SignedQuantity
    changes: list[AiChange]


class AiProposal(ApiModel):
    type: Literal["expense", "inventory", "expense_change", "product"]
    summary: str
    expense: AiExpenseProposal | None = None
    inventory: AiInventoryProposal | None = None
    expense_change: AiExpenseChangeProposal | None = None
    product: AiProductProposal | None = None


class AiReply(ApiModel):
    """Respuesta a un mensaje. `actionId` solo si hay una propuesta por confirmar."""

    action_id: int | None
    reply: str
    proposal: AiProposal | None
    # Solo en mensajes de voz: lo que se entendió del audio.
    transcript: str | None = None


class AiConfirm(ApiInput):
    """Correcciones opcionales antes de confirmar (RF-6.5 y RF-6.10, "Corregir")."""

    total: Amount | None = Field(default=None, gt=0)
    iva_amount: Amount | None = None
    category_id: int | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, min_length=1, max_length=300)
    payment_method: ExpensePaymentMethod | None = None
    date: dt.date | None = None
    # Movimientos de inventario o compra: cantidad (o stock contado en un ajuste).
    quantity: Decimal | None = Field(default=None, ge=0, le=1000000, decimal_places=4)
    # Productos.
    name: str | None = Field(default=None, min_length=1, max_length=150)
    sale_price: Amount | None = None
    cost: Amount | None = None
    min_stock: Amount | None = None


class AiConfirmResult(ApiModel):
    action_id: int
    status: AiActionStatus
    expense_id: int | None = None
    movement_id: int | None = None
    product_id: int | None = None


class AiAction(ApiModel):
    """Historial del agente (RF-6.13)."""

    id: int
    timestamp: dt.datetime
    user_name: str
    instruction: str
    reply: str
    proposal: AiProposal | None
    status: AiActionStatus
    expense_id: int | None
    movement_id: int | None
    product_id: int | None = None
    input_type: Literal["texto", "imagen", "voz"] = "texto"
