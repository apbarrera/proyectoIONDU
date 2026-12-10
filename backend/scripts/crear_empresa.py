"""Da de alta una empresa. Después, su primer Administrador se crea con scripts.crear_usuario.

Usa MIGRATION_DATABASE_URL (credencial administrativa): la API no puede crear empresas.

Uso, con Docker encendido:
    docker compose exec api python -m scripts.crear_empresa `
        --ruc 1790016919001 --razon-social "Mi Empresa S.A." --correo info@empresa.ec
"""

import argparse
import sys

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Empresa
from app.sri.identificacion import validar_ruc


def crear_empresa(db: Session, ruc: str, razon_social: str, correo: str) -> Empresa:
    """Valida los datos y agrega la empresa (sin commit). ValueError con el motivo si no sirven."""
    ruc, razon_social, correo = ruc.strip(), razon_social.strip(), correo.strip().lower()
    resultado = validar_ruc(ruc)
    if not resultado.valida:
        raise ValueError(resultado.error)
    if not razon_social or len(razon_social) > 255:
        raise ValueError("La razón social es obligatoria (máximo 255 caracteres).")
    if "@" not in correo or len(correo) > 150:
        raise ValueError("El correo no es válido.")
    existente = db.scalar(select(Empresa.id_empresa).where(Empresa.ruc == ruc))
    if existente is not None:
        raise ValueError(f"Ya existe una empresa con ese RUC (id {existente}).")
    empresa = Empresa(ruc=ruc, razon_social=razon_social, correo_electronico=correo)
    db.add(empresa)
    db.flush()
    return empresa


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ruc", required=True)
    parser.add_argument("--razon-social", required=True)
    parser.add_argument("--correo", required=True)
    args = parser.parse_args()

    url = get_settings().migration_database_url
    if not url:
        sys.exit("Define MIGRATION_DATABASE_URL (credencial administrativa de la base).")

    engine = create_engine(url)
    try:
        with Session(engine) as db:
            try:
                empresa = crear_empresa(db, args.ruc, args.razon_social, args.correo)
            except ValueError as exc:
                sys.exit(str(exc))
            id_empresa, nombre = empresa.id_empresa, empresa.razon_social
            db.commit()
    finally:
        engine.dispose()

    print(f"Empresa creada: {nombre} (id {id_empresa}).")
    print(f"Ahora crea su Administrador con scripts.crear_usuario --empresa {id_empresa}.")


if __name__ == "__main__":
    main()
