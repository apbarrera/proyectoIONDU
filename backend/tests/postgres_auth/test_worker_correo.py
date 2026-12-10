"""El worker debe ver las empresas con buzón activo aunque no tengan facturas (RF-3.2)."""

from tests.postgres_auth.conftest import admin, como

CONSULTA = (
    "SELECT e.id_empresa FROM buzon_correo AS b JOIN empresa AS e ON e.id_empresa = b.id_empresa"
)


def test_el_worker_lee_el_buzon_de_una_empresa_sin_facturas(base):
    nombre, empresa = base["nombre"], base["empresas"]["A"]
    with admin(nombre) as conn:
        conn.execute(
            "INSERT INTO buzon_correo (id_empresa, servidor, puerto, usuario, clave_cifrada) "
            "VALUES (%s, 'imap.test', 993, 'facturas@iondu.test', 'cifrada')",
            (empresa,),
        )
    try:
        with como(nombre, "iondu_worker") as conn:
            assert conn.execute(CONSULTA).fetchall() == [(empresa,)]

        with admin(nombre) as conn:
            conn.execute("UPDATE buzon_correo SET activo = false")
        with como(nombre, "iondu_worker") as conn:
            assert conn.execute(CONSULTA).fetchall() == []
            assert conn.execute("SELECT count(*) FROM empresa").fetchone()[0] == 0
    finally:
        with admin(nombre) as conn:
            conn.execute("DELETE FROM buzon_correo")
