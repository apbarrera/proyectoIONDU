# IONDU · Guía de despliegue con Docker

> Tutorial completo, paso a paso, con Coolify y Supabase y cómo cambiar la IA, el correo y el almacenamiento: [`entregables/MANUAL_DESPLIEGUE.md`](../entregables/MANUAL_DESPLIEGUE.md). Esta guía queda como referencia de las variables y las copias de seguridad.

Para quien administra el servidor (el cliente). La idea es simple: **el sistema completo se levanta con un solo comando** en cualquier servidor con Docker, o desde Coolify si lo usan.

## Qué se levanta

| Servicio | Qué es | Público |
|---|---|---|
| `web` | Angular PWA servida por Nginx. Reenvía `/api/*` a `api`. | Sí (único con dominio) |
| `api` | FastAPI con la lógica del negocio. Salud en `/api/health`. | No |
| `worker` | Envía las facturas al SRI y lee el correo de facturas de proveedores. | No |

Fuera del servidor se necesita un **PostgreSQL** (Supabase) y un **almacenamiento S3** privado para los PDF
(Supabase Storage u otro compatible).

> El despliegue contra Supabase todavía no se ha probado de punta a punta: las migraciones y los roles se
> han verificado con PostgreSQL 17 local y en el CI.

## Requisitos del servidor

- Ubuntu 24.04 (u otro Linux), **2 vCPU y 4 GB de RAM** como mínimo (la compilación de Angular consume memoria; con 2 GB falla).
- Docker Engine 24+ y el plugin Docker Compose.
- Un dominio apuntando a la IP del servidor.
- Puertos abiertos: 22, 80 y 443. Nada más.

## Opción A · Docker Compose directo (con tu propio proxy HTTPS)

```bash
git clone https://github.com/apbarrera/proyectoIONDU.git
cd proyectoIONDU
cp .env.example .env          # completar: ver "Variables de entorno"
```

Preparar la base (ver "Primera instalación") y después:

```bash
docker compose -f docker-compose.yml up -d --build
```

**En producción usa siempre `-f docker-compose.yml`.** Sin esa opción, Compose carga también
`docker-compose.override.yml`, que es solo para desarrollo: publica puertos y levanta una base y un correo de
prueba. Delante va un proxy inverso con HTTPS (Traefik, Caddy, Nginx Proxy Manager…) que apunte al
contenedor `web`, puerto 80. Docker se salta el firewall (UFW), por eso no se publican puertos del host.

## Opción B · Coolify (recomendada)

Coolify es un panel que se instala en el VPS y se encarga del proxy HTTPS (Traefik + Let's Encrypt), los despliegues desde GitHub y las variables de entorno.

1. Instalar Coolify: `curl -fsSL https://cdn.coollabs.io/coolify/install.sh | sudo bash`.
2. Asignar un dominio al panel y cerrar el puerto 8000 del firewall.
3. **Sources → GitHub App**: dar acceso solo al repositorio de IONDU.
4. **Projects → IONDU**: crear los entornos `production` (y `staging` si se quiere).
5. **New Resource → Docker Compose**: repositorio, rama `main`, ruta `/docker-compose.yml`.
6. Asignar el dominio **solo al servicio `web`**, por ejemplo `https://app.iondu.org`. Coolify emite el certificado.
7. Cargar las variables en **Environment Variables** y desplegar.
8. Activar notificaciones de despliegues fallidos y snapshots del VPS.

Si el dominio está en Cloudflare con el proxy activado (nube naranja), usar el modo SSL **Full (strict)**; "Flexible" provoca bucles de redirección.

## Variables de entorno

Plantilla en [`.env.example`](../.env.example). **Nunca** se suben al repositorio el archivo `.env`, ni
certificados `.p12`/`.pfx`; el `.gitignore` ya los excluye.

### Obligatorias

Sin las cuatro conexiones, Docker Compose se detiene con un error.

| Variable | Usuario de la base | Para qué |
|---|---|---|
| `DATABASE_URL` | `iondu_app` | Datos del negocio, con RLS |
| `AUTH_DATABASE_URL` | `iondu_auth` | Inicio de sesión y contraseñas. Solo la recibe la API |
| `WORKER_DATABASE_URL` | `iondu_worker` | Worker |
| `MIGRATION_DATABASE_URL` | administrador | Migraciones y creación del primer usuario |
| `AUTH_JWT_PRIVATE_KEY` | — | Firma de las sesiones: `docker compose -f docker-compose.yml run --rm --no-deps api python -m scripts.generar_llave_jwt` |
| `MASTER_ENCRYPTION_KEY` | — | Cifrado de certificados y claves de correo (ver abajo) |

En Supabase se usa el **Session Pooler** (puerto 5432; la conexión directa es solo IPv6), con
`?sslmode=require`. En el pooler el usuario lleva la referencia del proyecto, por ejemplo
`iondu_app.<ref>`:

```
postgresql+psycopg://iondu_app.<ref>:<clave>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
```

`APP_ENV` se deja en `production`.

### Según lo que se use

| Función | Variables | Si faltan |
|---|---|---|
| PDF de las facturas (RIDE) | `STORAGE_ENDPOINT_URL`, `STORAGE_REGION`, `STORAGE_ACCESS_KEY_ID`, `STORAGE_SECRET_ACCESS_KEY`, `STORAGE_BUCKET` (bucket privado) | No hay RIDE |
| Recuperar contraseña e invitaciones | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS`, `SMTP_FROM`, y `APP_PUBLIC_URL` con el dominio real | No se envían correos; los usuarios nuevos reciben una contraseña temporal |
| Agente de IA | `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_VISION_MODEL` (fotos), `LLM_TIMEOUT_SECONDS` | El agente responde que no está configurado |
| Mensajes de voz | `STT_BASE_URL`, `STT_MODEL`, `STT_API_KEY` | El agente no acepta audio |
| Demostración sin firma | `SRI_SIMULADO_EMPRESAS` | **Dejar vacía en producción**: las facturas se envían al SRI |

El **correo de facturas de proveedores** no usa variables: cada empresa lo configura en la app, en
Configuración → Correo de facturas. El worker lo revisa cada 5 minutos.

### Llave maestra (`MASTER_ENCRYPTION_KEY`) — importante

Cifra los certificados `.p12` de las empresas y sus contraseñas dentro de la base de datos.

1. Generarla **una vez por ambiente** (staging y producción tienen llaves distintas):
   `docker compose -f docker-compose.yml run --rm --no-deps api python -m app.core.cifrado` (imprime 44 caracteres en base64).
2. Cargarla en las variables de entorno del despliegue (Coolify: **Environment Variables**).
3. **Respaldarla en un gestor de contraseñas fuera del servidor.** Si se pierde, los certificados guardados no se
   pueden recuperar y cada empresa tendría que volver a subir su `.p12`.
4. No cambiarla con certificados ya guardados: se dejarían de poder descifrar.

## Qué incluye la imagen del frontend

- Compila con Node 22 y sirve con Nginx Alpine (imagen final pequeña).
- Rutas de la SPA (`/ventas/123` entrega `index.html`).
- Caché correcta para la PWA: `ngsw-worker.js`, `ngsw.json` e `index.html` **sin caché**; los archivos con hash, un año.
- Reenvío de `/api/*` al contenedor `api` por la red interna (mismo origen: sin CORS).
- Cabeceras de seguridad y healthcheck en `/healthz`.

## Primera instalación

Con el `.env` completo (en Coolify, desde la terminal del servicio `api`, sin el prefijo `docker compose …`):

1. **Crear las tablas, los permisos y los roles:**
   `docker compose -f docker-compose.yml run --rm --no-deps api alembic upgrade head`
2. **Dar inicio de sesión a los roles**, una sola vez, en el editor SQL de Supabase. Cada clave distinta, de 12
   caracteres o más y la misma que va en su conexión (`scripts.configurar_roles_locales` es solo para la base
   local):

   ```sql
   ALTER ROLE iondu_app LOGIN PASSWORD '<clave de la API>';
   ALTER ROLE iondu_auth LOGIN PASSWORD '<clave de autenticación>';
   ALTER ROLE iondu_worker LOGIN PASSWORD '<clave del worker>';
   ```

3. **Crear la empresa** (anota el id que muestra; se repite por cada empresa nueva):

   ```bash
   docker compose -f docker-compose.yml run --rm --no-deps api python -m scripts.crear_empresa      --ruc <RUC de 13 dígitos> --razon-social "<razón social>" --correo <correo>
   ```

4. **Crear el primer Administrador** (pide la contraseña sin mostrarla; `--empresa` es el id del paso 3):

   ```bash
   docker compose -f docker-compose.yml run --rm --no-deps api python -m scripts.crear_usuario \
     --email <correo> --nombre "<nombre>" --empresa <id>
   ```

5. Levantar todo y comprobar que `https://<dominio>/api/health` responde `"database": "ok"`.

## Actualizar

Antes de actualizar, respaldar la base. Después:

```bash
git pull
docker compose -f docker-compose.yml build
docker compose -f docker-compose.yml run --rm --no-deps api alembic upgrade head
docker compose -f docker-compose.yml up -d
```

**Instalaciones anteriores al 10/12/2026:** hay migraciones nuevas (numeración de ventas por empresa, permisos de los
enlaces de contraseña y buzones del worker); sin `alembic upgrade head` esas funciones fallan.

Las migraciones **no se aplican solas** al desplegar. Si una versión añade variables, revisar `.env.example`.

## Copias de seguridad (RNF-07)

No dependas solo de Supabase: los respaldos automáticos de su panel dependen del plan contratado (verificar en
**Database → Backups**). Dos scripts del repositorio cubren la copia propia; necesitan Docker y se ejecutan desde
la raíz del repositorio en el servidor.

| Script | Qué hace |
|---|---|
| `scripts/respaldar_base.sh` | Vuelca el esquema `public` a `backups/iondu_<fecha>.dump` y borra los de más de 14 días (`DIAS_A_CONSERVAR`) |
| `scripts/probar_restauracion.sh <archivo>` | Restaura el volcado en un PostgreSQL desechable y cuenta las filas. No toca ninguna base |

**Programarlo cada día.** Guarda la conexión en un archivo que solo lea root (no en el crontab):

```bash
sudo install -m 600 /dev/null /etc/iondu-respaldo.env
sudo nano /etc/iondu-respaldo.env   # MIGRATION_DATABASE_URL='postgresql+psycopg://...?sslmode=require'
sudo crontab -e
```

```cron
0 2 * * * cd /ruta/a/proyectoIONDU && set -a && . /etc/iondu-respaldo.env && ./scripts/respaldar_base.sh >> /var/log/iondu-respaldo.log 2>&1
```

La versión de `pg_dump` no puede ser menor que la del servidor: si Supabase usa una más nueva que 17, define
`IMAGEN=postgres:<versión>-alpine`.

**Además:**
- **Copia fuera del servidor** (otro proveedor o equipo). Si el VPS se pierde, los volcados que estén en él también.
  El archivo contiene datos personales: guárdalo cifrado y con acceso restringido.
- **Prueba la restauración** al instalar y una vez al mes con `probar_restauracion.sh`.
- El volcado no incluye los roles de la base, los PDF del almacenamiento S3 ni las variables de entorno. Guarda
  aparte `MASTER_ENCRYPTION_KEY`: sin ella no se recuperan los certificados.

**Restaurar de verdad** (sobre un proyecto de base nuevo y vacío, nunca encima del actual): crear los roles
`iondu_app`, `iondu_auth`, `iondu_worker` y `iondu_funciones` como `NOLOGIN`, ejecutar `DROP SCHEMA public;`
(falla si no está vacío), restaurar con `pg_restore --exit-on-error --single-transaction`, y repetir el paso 2 de
"Primera instalación". Los pasos se han probado en PostgreSQL 17 local, **no todavía contra Supabase**.

## Comandos útiles

```bash
docker compose -f docker-compose.yml ps             # estado y salud de los servicios
docker compose -f docker-compose.yml logs -f api    # logs en vivo (api, worker o web)
docker compose -f docker-compose.yml down           # detener todo
```
