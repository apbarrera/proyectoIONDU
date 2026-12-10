#!/bin/sh
# Restaura un respaldo en un PostgreSQL desechable y cuenta filas: prueba que el archivo sirve.
# No toca ninguna base existente.
#
#   ./scripts/probar_restauracion.sh backups/iondu_AAAA-MM-DD_HHMMSS.dump
set -eu

archivo=${1:?Uso: $0 <respaldo.dump>}
[ -s "$archivo" ] || { echo "No existe o está vacío: $archivo" >&2; exit 1; }
IMAGEN=${IMAGEN:-postgres:17-alpine}
contenedor="iondu-restauracion-$$"

# Las tablas conservan su dueño: el PostgreSQL de prueba se crea con ese mismo usuario.
dueno=$(docker run --rm -i "$IMAGEN" pg_restore --list < "$archivo" |
  awk '$4 == "TABLE" && $5 == "public" { print $NF; exit }')
[ -n "$dueno" ] || { echo "El respaldo no contiene tablas." >&2; exit 1; }

trap 'docker rm -f "$contenedor" > /dev/null 2>&1 || true' EXIT
docker run -d --name "$contenedor" -e POSTGRES_USER="$dueno" -e POSTGRES_DB=restauracion \
  -e POSTGRES_HOST_AUTH_METHOD=trust "$IMAGEN" > /dev/null
intentos=0
until docker exec "$contenedor" pg_isready -q -h 127.0.0.1 -U "$dueno"; do
  intentos=$((intentos + 1))
  [ "$intentos" -lt 60 ] || { echo "PostgreSQL de prueba no arrancó." >&2; exit 1; }
  sleep 1
done

ejecutar_sql() {
  docker exec "$contenedor" psql -q -At -v ON_ERROR_STOP=1 -U "$dueno" -d restauracion -c "$1"
}

# Los roles son del servidor, no de la base: no vienen en el respaldo.
for rol in iondu_app iondu_auth iondu_worker iondu_funciones; do
  ejecutar_sql "CREATE ROLE $rol NOLOGIN NOSUPERUSER NOBYPASSRLS"
done
ejecutar_sql "DROP SCHEMA public"

docker exec -i "$contenedor" pg_restore --exit-on-error --single-transaction \
  -U "$dueno" -d restauracion < "$archivo"

for tabla in empresa usuario producto venta gasto factura; do
  echo "$tabla: $(ejecutar_sql "SELECT count(*) FROM public.$tabla") filas"
done
echo "Restauración de prueba correcta."
