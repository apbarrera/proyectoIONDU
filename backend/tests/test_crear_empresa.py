import pytest

from scripts.crear_empresa import crear_empresa

RUC = "1790016919001"


def test_crea_la_empresa_con_los_datos_limpios(db):
    empresa = crear_empresa(db, f" {RUC} ", " Mi Empresa S.A. ", " Info@Empresa.ec ")

    assert empresa.id_empresa is not None
    assert (empresa.ruc, empresa.razon_social) == (RUC, "Mi Empresa S.A.")
    assert empresa.correo_electronico == "info@empresa.ec"


def test_no_repite_el_ruc(db):
    crear_empresa(db, RUC, "Primera", "a@empresa.ec")
    with pytest.raises(ValueError, match="Ya existe"):
        crear_empresa(db, RUC, "Segunda", "b@empresa.ec")


@pytest.mark.parametrize(
    ("ruc", "razon_social", "correo"),
    [("123", "Empresa", "a@b.ec"), (RUC, "  ", "a@b.ec"), (RUC, "Empresa", "sin-arroba")],
)
def test_rechaza_datos_invalidos(db, ruc, razon_social, correo):
    with pytest.raises(ValueError):
        crear_empresa(db, ruc, razon_social, correo)
