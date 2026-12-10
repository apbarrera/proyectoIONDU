"""Los enlaces de contraseña son de iondu_auth, también en bases que se migraron cuando
e7a9c1d3f526 daba esos permisos a iondu_app."""

from tests.postgres_auth.conftest import PREFIJO, admin, borrar_base, crear_base, migrar

PREVIA = "c7d9e1f3a246"
PERMISOS = """
    SELECT has_table_privilege(%(rol)s, 'restablecimiento_contrasena', 'SELECT'),
           has_table_privilege(%(rol)s, 'restablecimiento_contrasena', 'INSERT'),
           has_column_privilege(%(rol)s, 'restablecimiento_contrasena', 'usado_en', 'UPDATE')
"""


def test_la_migracion_corrige_una_base_con_los_permisos_antiguos(cluster):
    nombre = f"{PREFIJO}enlaces"
    crear_base(nombre)
    try:
        migrar(nombre, "upgrade", PREVIA)
        with admin(nombre) as conn:  # como la dejó la primera versión de e7a9c1d3f526
            conn.execute("REVOKE ALL ON restablecimiento_contrasena FROM iondu_auth")
            conn.execute("REVOKE UPDATE (usado_en) ON restablecimiento_contrasena FROM iondu_auth")
            conn.execute("GRANT SELECT, INSERT ON restablecimiento_contrasena TO iondu_app")
            conn.execute("GRANT UPDATE (usado_en) ON restablecimiento_contrasena TO iondu_app")

        migrar(nombre, "upgrade", "head")

        with admin(nombre) as conn:
            assert conn.execute(PERMISOS, {"rol": "iondu_auth"}).fetchone() == (True, True, True)
            assert conn.execute(PERMISOS, {"rol": "iondu_app"}).fetchone() == (False, False, False)
    finally:
        borrar_base(nombre)
