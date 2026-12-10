#!/bin/sh
# Copia de seguridad de la base de IONDU (RNF-07). Ver docs/DESPLIEGUE.md, "Copias de seguridad".
#
#   MIGRATION_DATABASE_URL='postgresql+psycopg://...' ./scripts/respaldar_base.sh
#
# Opcionales: CARPETA (./backups), DIAS_A_CONSERVAR (14), RED_DOCKER (solo si la base está en una
# red de Docker), IMAGEN (postgres:17-alpine; su versión no puede ser menor que la del servidor).
set -eu

: "${MIGRATION_DATABASE_URL:?Define MIGRATION_DATABASE_URL (usuario administrador de la base)}"
CARPETA=${CARPETA:-backups}
DIAS=${DIAS_A_CONSERVAR:-14}
IMAGEN=${IMAGEN:-postgres:17-alpine}

umask 077
mkdir -p "$CARPETA"
archivo="$CARPETA/iondu_$(date +%Y-%m-%d_%H%M%S).dump"

# pg_dump no entiende el "+psycopg" de SQLAlchemy.
URL=$(printf '%s' "$MIGRATION_DATABASE_URL" | sed 's/^postgresql+psycopg:/postgresql:/')
export URL

trap 'rm -f "$archivo.parcial"' EXIT
docker run --rm -e URL ${RED_DOCKER:+--network "$RED_DOCKER"} "$IMAGEN" \
  sh -c 'pg_dump "$URL" --format=custom --schema=public' > "$archivo.parcial"
mv "$archivo.parcial" "$archivo"

# Solo se borran respaldos viejos cuando el de hoy ya está guardado.
find "$CARPETA" -name 'iondu_*.dump' -mtime +"$DIAS" -exec rm -f {} +

echo "Respaldo guardado: $archivo ($(wc -c < "$archivo") bytes)"
