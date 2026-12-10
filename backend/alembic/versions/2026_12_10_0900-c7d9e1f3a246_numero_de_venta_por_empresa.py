"""Número de venta correlativo por empresa.

El `id_venta` es global: dejaba ver cuántas ventas hacen las demás empresas.
Las ventas existentes se numeran en orden de registro.

Revision ID: c7d9e1f3a246
Revises: a2c4e6f8b135
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7d9e1f3a246"
down_revision: str | Sequence[str] | None = "a2c4e6f8b135"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# El motivo de los movimientos cita la venta: se reescribe con el número nuevo
# (y al bajar, al revés).
_RENOMBRAR_MOTIVOS = """
    UPDATE movimiento_inventario AS m
    SET motivo = prefijo.texto || v.{nuevo}
    FROM venta AS v,
         (VALUES ('Venta #'), ('Anulación de venta #')) AS prefijo(texto)
    WHERE m.id_empresa = v.id_empresa
      AND m.motivo = prefijo.texto || v.{anterior}
"""


def upgrade() -> None:
    op.add_column("venta", sa.Column("numero_venta", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE venta AS v
        SET numero_venta = n.numero
        FROM (
            SELECT id_venta,
                   row_number() OVER (PARTITION BY id_empresa ORDER BY id_venta) AS numero
            FROM venta
        ) AS n
        WHERE v.id_venta = n.id_venta
        """
    )
    op.execute(_RENOMBRAR_MOTIVOS.format(anterior="id_venta", nuevo="numero_venta"))
    op.alter_column("venta", "numero_venta", nullable=False)
    op.create_unique_constraint("venta_empresa_numero_uq", "venta", ["id_empresa", "numero_venta"])

    # El candado por empresa dura hasta el fin de la transacción: dos ventas simultáneas
    # no reciben el mismo número y una venta deshecha no deja hueco.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION public.asignar_numero_venta()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            PERFORM pg_advisory_xact_lock(hashtext('venta.numero_venta'), NEW.id_empresa);
            SELECT COALESCE(MAX(numero_venta), 0) + 1
              INTO NEW.numero_venta
              FROM public.venta
             WHERE id_empresa = NEW.id_empresa;
            RETURN NEW;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_venta_numero
        BEFORE INSERT ON public.venta
        FOR EACH ROW
        EXECUTE FUNCTION public.asignar_numero_venta()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_venta_numero ON public.venta")
    op.execute("DROP FUNCTION IF EXISTS public.asignar_numero_venta()")
    op.execute(_RENOMBRAR_MOTIVOS.format(anterior="numero_venta", nuevo="id_venta"))
    op.drop_constraint("venta_empresa_numero_uq", "venta", type_="unique")
    op.drop_column("venta", "numero_venta")
