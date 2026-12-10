"""El worker ve las empresas que tienen un buzón de correo activo (RF-3.2).

empresa_worker_select solo dejaba ver empresas con facturas de venta, así que el correo de
una empresa sin facturas nunca se leía: la consulta de buzones, que une con empresa para
saber su RUC, no devolvía filas y no registraba ningún error.

Revision ID: a2c4e6f8b135
Revises: fd09a182da8d
Create Date: 2026-12-09
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a2c4e6f8b135"
down_revision: str | Sequence[str] | None = "fd09a182da8d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE POLICY empresa_worker_correo_select ON public.empresa FOR SELECT "
        "TO iondu_worker USING (current_user = 'iondu_worker' AND EXISTS ("
        "SELECT 1 FROM public.buzon_correo AS b "
        "WHERE b.id_empresa = empresa.id_empresa AND b.activo))"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS empresa_worker_correo_select ON public.empresa")
