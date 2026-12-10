"""Deja los permisos de los enlaces de contraseña en iondu_auth.

La migración e7a9c1d3f526 se publicó dando los permisos a iondu_app y después se editó para
dárselos a iondu_auth. Las bases que aplicaron la primera versión quedaron sin permiso para
iondu_auth: crear usuarios y recuperar la contraseña respondían 500. En una base nueva esta
revisión no cambia nada.

Revision ID: a8d1f4b6c902
Revises: c7d9e1f3a246
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

revision: str = "a8d1f4b6c902"
down_revision: str | Sequence[str] | None = "c7d9e1f3a246"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("REVOKE ALL ON public.restablecimiento_contrasena FROM iondu_app")
    # El permiso por columna no se quita con el REVOKE de la tabla en todos los casos.
    op.execute("REVOKE UPDATE (usado_en) ON public.restablecimiento_contrasena FROM iondu_app")
    op.execute("GRANT SELECT, INSERT ON public.restablecimiento_contrasena TO iondu_auth")
    op.execute("GRANT UPDATE (usado_en) ON public.restablecimiento_contrasena TO iondu_auth")


def downgrade() -> None:
    # La revisión anterior, tal como está escrita hoy, ya define estos permisos.
    pass
