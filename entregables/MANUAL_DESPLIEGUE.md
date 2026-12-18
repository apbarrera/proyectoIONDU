# IONDU · Manual de despliegue

Para quien instala y administra IONDU en su propio servidor (VPS con **Coolify**), con una **base de datos externa**
(el ejemplo usa **Supabase**) y sus propios servicios de IA, correo y almacenamiento.

Durante el desarrollo todo corrió en local: la base en un contenedor, la IA con Ollama, el correo en Mailpit, los
PDF en un almacenamiento de prueba y el SRI simulado. **Este manual explica cómo reemplazar cada uno** por el
servicio real. Para el detalle de cada variable, ver también [`docs/DESPLIEGUE.md`](../docs/DESPLIEGUE.md).

> **Aviso honesto:** el despliegue contra Supabase no se ha probado de punta a punta; las migraciones y los roles se
> verificaron con PostgreSQL 17 local y en el CI. Los nombres de los botones de Supabase y Coolify cambian con el
> tiempo: si algo no coincide, busca la opción equivalente y revisa su documentación.

## Índice

**Parte A · Instalación paso a paso**
1. [Qué necesitas antes de empezar](#paso-1-qué-necesitas-antes-de-empezar)
2. [Preparar el VPS e instalar Coolify](#paso-2-preparar-el-vps-e-instalar-coolify)
3. [Crear la base de datos en Supabase](#paso-3-crear-la-base-de-datos-en-supabase)
4. [Crear el almacenamiento de PDF](#paso-4-crear-el-almacenamiento-de-pdf)
5. [Generar las llaves](#paso-5-generar-las-llaves)
6. [Crear la aplicación en Coolify y desplegar](#paso-6-crear-la-aplicación-en-coolify-y-desplegar)
7. [Preparar la base por primera vez](#paso-7-preparar-la-base-por-primera-vez)
8. [Comprobar que todo funciona](#paso-8-comprobar-que-todo-funciona)
9. [Configurar la empresa dentro de la app](#paso-9-configurar-la-empresa-dentro-de-la-app)
10. [Actualizar a una versión nueva](#paso-10-actualizar-a-una-versión-nueva)
11. [Copias de seguridad](#paso-11-copias-de-seguridad)

**Parte B · Cambiar los servicios**
- [B.1 Cambiar la IA (clave, modelo, proveedor)](#b1-cambiar-la-ia)
- [B.2 Voz (mensajes de audio)](#b2-voz-mensajes-de-audio)
- [B.3 Correo saliente (SMTP)](#b3-correo-saliente-smtp)
- [B.4 Almacenamiento de PDF](#b4-almacenamiento-de-pdf)
- [B.5 Base de datos distinta de Supabase](#b5-base-de-datos-distinta-de-supabase)
- [B.6 Facturación real con el SRI](#b6-facturación-real-con-el-sri)
- [B.7 Resumen: de local a producción](#b7-resumen-de-local-a-producción)

**Parte C · Referencia**
- [C.1 Todas las variables](#c1-todas-las-variables)
- [C.2 Checklist de entrega](#c2-checklist-de-entrega)
- [C.3 Si algo falla](#c3-si-algo-falla)

---

# Parte A · Instalación paso a paso

## Paso 1. Qué necesitas antes de empezar

| Qué | Detalle |
|---|---|
| **VPS** | Ubuntu 24.04, **mínimo 2 vCPU y 4 GB de RAM** (con 2 GB la compilación de Angular falla) |
| **Dominio** | Por ejemplo `app.tuempresa.com`, apuntando (registro DNS tipo A) a la IP del VPS |
| **Cuenta de Supabase** | Para la base de datos y el almacenamiento (o la base externa que uses, ver B.5) |
| **Repositorio** | Acceso al repositorio del código en GitHub |
| **Clave del servicio de IA** | De tu proveedor (ver B.1). Sin ella la app funciona, pero el agente no |
| **Servidor SMTP** | Para recuperar contraseñas e invitar usuarios (ver B.3). Opcional |
| **Certificado `.p12` y RUC habilitado** | Para facturar de verdad al SRI. Opcional al inicio (ver B.6) |
| **Gestor de contraseñas** | Para guardar las llaves y claves de este manual **fuera del servidor** |

Guarda cada clave que generes en el gestor de contraseñas a medida que avanzas.

## Paso 2. Preparar el VPS e instalar Coolify

1. Entra al VPS por SSH y actualízalo: `sudo apt update && sudo apt -y upgrade`.
2. Firewall: deja abiertos **solo 22, 80 y 443** (y el 8000 solo mientras configuras Coolify).
3. Instala Coolify:
   ```bash
   curl -fsSL https://cdn.coollabs.io/coolify/install.sh | sudo bash
   ```
4. Abre `http://<IP-del-VPS>:8000`, crea la cuenta de administrador y, en la configuración de Coolify, asígnale un
   dominio propio al panel (por ejemplo `coolify.tuempresa.com`). Después **cierra el puerto 8000** del firewall.
5. En **Sources**, conecta GitHub con una *GitHub App* y dale acceso **solo al repositorio de IONDU**.

## Paso 3. Crear la base de datos en Supabase

1. En [supabase.com](https://supabase.com) crea un **proyecto nuevo**. Elige una región cercana (por ejemplo, la
   más próxima a Ecuador que ofrezca tu plan) y guarda la **contraseña del administrador de la base**.
2. Anota la **referencia del proyecto** (`<ref>`): aparece en la URL del panel y en *Project Settings → General*.
3. Abre el botón **Connect** del proyecto y copia los datos del **Session Pooler**. Debes usar el pooler en
   **modo sesión, puerto 5432** (la conexión directa de Supabase es solo IPv6 y suele fallar desde un VPS). El host se
   ve parecido a `aws-0-<región>.pooler.supabase.com`: copia el exacto que te muestra el panel.
4. Con eso arma **cuatro cadenas de conexión** (las claves de los tres roles las inventas tú ahora, de **12
   caracteres o más**, distintas entre sí, y las usarás otra vez en el paso 7):

   | Variable | Usuario en la cadena | Clave |
   |---|---|---|
   | `MIGRATION_DATABASE_URL` | `postgres.<ref>` | La del administrador de la base (punto 1 de este paso) |
   | `DATABASE_URL` | `iondu_app.<ref>` | Una nueva: clave de la API |
   | `AUTH_DATABASE_URL` | `iondu_auth.<ref>` | Una nueva: clave de autenticación |
   | `WORKER_DATABASE_URL` | `iondu_worker.<ref>` | Una nueva: clave del worker |

   Formato (cambia usuario y clave en cada una):
   ```
   postgresql+psycopg://iondu_app.<ref>:<clave>@aws-0-<región>.pooler.supabase.com:5432/postgres?sslmode=require
   ```
   Si la clave tiene caracteres especiales (`@`, `:`, `/`, `#`, `%`), codifícalos (por ejemplo `@` → `%40`) o, más
   simple, usa claves solo con letras y números.

Los roles `iondu_app`, `iondu_auth` y `iondu_worker` **todavía no existen**: los crean las migraciones en el paso 7.

## Paso 4. Crear el almacenamiento de PDF

Las facturas generan un PDF (RIDE) que se guarda en un almacenamiento compatible con S3. En Supabase:

1. **Storage → New bucket**: nombre `rides`, **privado** (no marcar "Public bucket").
2. En Storage, abre **S3 Connection** (o *Settings → S3*) y crea una **clave de acceso S3**. Copia tres datos:
   el **endpoint** (parecido a `https://<ref>.supabase.co/storage/v1/s3`), la **región** y el par
   **Access key ID / Secret access key**. El secreto solo se muestra una vez.
3. Estas son las variables de este paso:
   ```
   STORAGE_ENDPOINT_URL=<endpoint>
   STORAGE_REGION=<región>
   STORAGE_ACCESS_KEY_ID=<access key id>
   STORAGE_SECRET_ACCESS_KEY=<secreto>
   STORAGE_BUCKET=rides
   ```
Para usar otro proveedor de S3 en vez de Supabase, ver [B.4](#b4-almacenamiento-de-pdf).

## Paso 5. Generar las llaves

Se generan **una vez por ambiente** (producción y pruebas tienen llaves distintas). Necesitas Docker y el repositorio
en tu equipo, o puedes hacerlo luego desde la terminal del servicio `api` en Coolify.

| Llave | Comando | Qué pasa si se pierde o cambia |
|---|---|---|
| `AUTH_JWT_PRIVATE_KEY` (firma las sesiones) | `docker compose -f docker-compose.yml run --rm --no-deps api python -m scripts.generar_llave_jwt` | Si se cambia, se cierran todas las sesiones. Sin otro daño. |
| `MASTER_ENCRYPTION_KEY` (cifra los `.p12`) | `docker compose -f docker-compose.yml run --rm --no-deps api python -m app.core.cifrado` | **Si se pierde, los certificados guardados no se recuperan** y cada empresa debe volver a subir su `.p12`. |

La llave JWT se pega en **una sola línea**, con `\n` en lugar de los saltos de línea. Guarda ambas en el gestor de
contraseñas. **Nunca las subas al repositorio.**

## Paso 6. Crear la aplicación en Coolify y desplegar

1. **Projects → New**: crea el proyecto *IONDU* y el entorno `production`.
2. **New Resource → Docker Compose** (repositorio con GitHub App): elige el repositorio, la rama `main` y la ruta
   del archivo **`/docker-compose.yml`**.
   > Coolify solo lee `docker-compose.yml`. El archivo `docker-compose.override.yml` es para desarrollo y **no** se usa
   > (publica puertos y levanta una base y un correo de prueba que no quieres en producción).
3. **Dominio:** asígnalo **solo al servicio `web`**, por ejemplo `https://app.tuempresa.com`. Coolify emite el
   certificado HTTPS. `api` y `worker` no llevan dominio. Si el dominio está en Cloudflare con el proxy activado
   (nube naranja), usa el modo SSL **Full (strict)**; "Flexible" provoca bucles de redirección.
4. **Environment Variables:** carga las del paso 3 (las cuatro conexiones), 4 (almacenamiento) y 5 (llaves), más:

   ```
   APP_ENV=production
   APP_PUBLIC_URL=https://app.tuempresa.com        # sin "/" al final: se usa en los enlaces de los correos
   LLM_BASE_URL=...  LLM_MODEL=...  LLM_API_KEY=... # ver B.1 (opcional al inicio)
   SMTP_HOST=...  SMTP_PORT=...  SMTP_USERNAME=...  SMTP_PASSWORD=...  SMTP_FROM=...   # ver B.3 (opcional)
   SRI_SIMULADO_EMPRESAS=                            # VACÍA en producción
   ```
   La lista completa está en [C.1](#c1-todas-las-variables).
5. Pulsa **Deploy**. Coolify construye las tres imágenes (la primera vez tarda varios minutos).
6. En las notificaciones de Coolify, activa el aviso de **despliegues fallidos**, y en tu proveedor de VPS activa los
   **snapshots**.

Al terminar verás `web`, `api` y `worker` en estado *healthy*. La app aún no sirve para entrar: falta preparar la base.

## Paso 7. Preparar la base por primera vez

En Coolify, abre la **terminal del servicio `api`** (Servicio → *Terminal*). Todos los comandos se escriben **sin**
el prefijo `docker compose …`.

1. **Crear las tablas, los permisos y los roles:**
   ```bash
   alembic upgrade head
   ```
   Debe terminar sin errores. Esto también crea los roles `iondu_app`, `iondu_auth` y `iondu_worker` (todavía sin
   poder iniciar sesión).

2. **Darles inicio de sesión** (una sola vez). En Supabase abre **SQL Editor** y ejecuta, con las **mismas claves**
   que pusiste en las cadenas del paso 3:
   ```sql
   ALTER ROLE iondu_app    LOGIN PASSWORD '<clave de la API>';
   ALTER ROLE iondu_auth   LOGIN PASSWORD '<clave de autenticación>';
   ALTER ROLE iondu_worker LOGIN PASSWORD '<clave del worker>';
   ```
   (`scripts.configurar_roles_locales` es solo para la base local: no lo uses aquí.)

3. **Crear la empresa** (anota el **id** que muestra; se repite por cada empresa nueva):
   ```bash
   python -m scripts.crear_empresa --ruc <RUC de 13 dígitos> --razon-social "<razón social>" --correo <correo>
   ```

4. **Crear el primer Administrador** (pide la contraseña sin mostrarla; `--empresa` es el id del punto anterior):
   ```bash
   python -m scripts.crear_usuario --email <correo> --nombre "<nombre>" --empresa <id>
   ```
   Para crear otro usuario más adelante, también se puede hacer desde la app (Configuración → Usuarios).

5. Reinicia `api` y `worker` desde Coolify para que tomen las conexiones con los logins ya activos.

> **Importante:** las migraciones **no se aplican solas** al desplegar. Se repiten en cada actualización (paso 10).

## Paso 8. Comprobar que todo funciona

1. Abre `https://<tu-dominio>/api/health`. Debe responder:
   ```json
   {"status":"ok","env":"production","timezone":"America/Guayaquil","time":"…","database":"ok"}
   ```
   Si `database` no dice `ok`, ver [C.3](#c3-si-algo-falla).
2. Abre `https://<tu-dominio>` e inicia sesión con el Administrador del paso 7.
3. Verifica, en este orden:
   - **Configuración → Empresa:** se ven los datos de la empresa.
   - **Inventario → Productos:** crea una categoría y un producto de prueba.
   - **Ventas → Nueva venta:** registra una venta sin factura (apaga "Emitir factura electrónica") y revisa que bajó el stock.
   - **Agente IA:** escribe "Gasté $5 en fundas". Debe proponerte un gasto para confirmar (si ya configuraste la IA).
   - **Recuperar contraseña** desde el login (si ya configuraste el SMTP): debe llegar el correo.
4. Borra o anula lo que creaste de prueba.

## Paso 9. Configurar la empresa dentro de la app

Con el Administrador, en **Configuración → Empresa**:
- Completa los datos generales y la **configuración de facturación**: establecimiento y punto de emisión (3 dígitos
  cada uno) y contribuyente especial si aplica.
- **Ambiente:** deja **Pruebas** mientras ensayas (sin validez legal). Cámbialo a **Producción** solo cuando todo esté
  validado y subas el `.p12` real (ver B.6).
- En **Configuración → Correo de facturas**, la empresa puede conectar su buzón IMAP para que las facturas de
  proveedores lleguen como borradores de gasto (no usa variables de entorno).
- En **Configuración → IA**, fija un **límite mensual de tokens** para controlar el costo del proveedor de IA.

## Paso 10. Actualizar a una versión nueva

1. **Respalda la base** (paso 11).
2. En Coolify pulsa **Redeploy** (o activa el despliegue automático al subir a `main`).
3. En la terminal de `api`: `alembic upgrade head`.
4. Revisa [`.env.example`](../.env.example) por si hay variables nuevas y cárgalas.
5. Comprueba `/api/health` y entra a la app.

## Paso 11. Copias de seguridad

No dependas solo de Supabase: sus respaldos automáticos dependen del plan (revisa *Database → Backups*).

- **Volcado diario propio:** el script `scripts/respaldar_base.sh` genera `backups/iondu_<fecha>.dump` y borra los de
  más de 14 días. Programarlo con `cron` en el servidor, guardando `MIGRATION_DATABASE_URL` en un archivo que solo
  lea root (`/etc/iondu-respaldo.env`):
  ```cron
  0 2 * * * cd /ruta/a/proyectoIONDU && set -a && . /etc/iondu-respaldo.env && ./scripts/respaldar_base.sh >> /var/log/iondu-respaldo.log 2>&1
  ```
  Si Supabase usa una versión de PostgreSQL más nueva que 17, define `IMAGEN=postgres:<versión>-alpine`.
- **Copia fuera del servidor** (otro proveedor o equipo), cifrada: contiene datos personales.
- **Prueba la restauración** al instalar y una vez al mes: `scripts/probar_restauracion.sh <archivo>` (no toca ninguna base).
- El volcado **no incluye** los PDF del almacenamiento, las variables de entorno ni los roles. Respalda aparte las
  variables (especialmente `MASTER_ENCRYPTION_KEY`) y, si importan, los PDF del bucket.
- **Restaurar de verdad:** solo sobre un proyecto de base **nuevo y vacío**, nunca encima del actual. Los pasos
  exactos están en [`docs/DESPLIEGUE.md`](../docs/DESPLIEGUE.md), sección "Copias de seguridad".

---

# Parte B · Cambiar los servicios

Todos se cambian **editando variables de entorno** en Coolify (*Environment Variables*) y volviendo a desplegar o
reiniciando: los servicios leen las variables solo al arrancar. **No hace falta tocar el código.**

## B.1 Cambiar la IA

**Qué usa hoy:** en desarrollo, un modelo local (Ollama con `qwen2.5:7b`) sin clave. En producción se usa el servicio
de IA que elija la empresa, con **su propia clave**.

### Variables

| Variable | Qué es | Ejemplo |
|---|---|---|
| `LLM_BASE_URL` | URL base de la API, **terminada en `/v1`** | `https://api.openai.com/v1` |
| `LLM_API_KEY` | La clave (API key) del proveedor | `sk-…` |
| `LLM_MODEL` | Modelo para texto | el que ofrezca tu proveedor |
| `LLM_VISION_MODEL` | Modelo con visión, para leer **fotos de facturas**. Vacío: el agente solo acepta texto | un modelo con visión |
| `LLM_TIMEOUT_SECONDS` | Tiempo máximo de espera (por defecto 120) | `120` |

### Cómo cambiar la clave (la tarea más común)
1. Crea o copia la nueva clave en el panel de tu proveedor de IA.
2. En Coolify: tu recurso IONDU → **Environment Variables** → edita `LLM_API_KEY` y pega la nueva.
3. **Redeploy** o reinicia el servicio `api`.
4. Prueba: entra a **Agente IA** y escribe "Gasté $5 en fundas". Debe responder con una propuesta.
5. **Revoca la clave anterior** en el panel del proveedor.

### Cómo cambiar de proveedor o de modelo
Cambia `LLM_BASE_URL`, `LLM_MODEL` y `LLM_API_KEY` juntos, y vuelve a desplegar. Ejemplos de combinaciones
(consulta el nombre exacto del modelo y la URL en la documentación de tu proveedor):

| Servicio | `LLM_BASE_URL` | `LLM_API_KEY` |
|---|---|---|
| OpenAI | `https://api.openai.com/v1` | Clave de OpenAI |
| Otro proveedor compatible con OpenAI | La URL `/v1` que indique su documentación | Su clave |
| Ollama en un servidor propio | `http://<servidor>:11434/v1` | (vacía) |

### Requisitos que debe cumplir el servicio
- Exponer **`/v1/chat/completions`** al estilo de OpenAI.
- Soportar **salida estructurada estricta** (`response_format` con `json_schema` y `strict: true`): el agente la
  exige para que sus respuestas sean siempre un JSON válido. Si el proveedor no la soporta, el agente fallará aunque
  la clave sea correcta.
- Pendiente de confirmar antes de producción (`ESTADO.md`, sección C): que el esquema del agente (campos con
  `pattern`) sea aceptado por la API de OpenAI en modo estricto. Probarlo con una cuenta real al instalar.

### Costos y privacidad
- Cada mensaje consume **tokens** del proveedor y cuesta dinero. Controla el gasto con el **límite mensual de tokens**
  por empresa (Configuración → IA). Al alcanzarlo, el agente responde que se llegó al límite hasta el mes siguiente
  o hasta que el Administrador lo amplíe.
- Los textos y las **fotos de facturas** que se envían al agente salen hacia el proveedor elegido. Infórmalo a tus
  clientes y revisa la política de datos del proveedor.
- Sin `LLM_BASE_URL` el agente no está disponible, pero **todo lo demás funciona igual**.

## B.2 Voz (mensajes de audio)

El agente puede transcribir audios con un servicio compatible con la API `/v1/audio/transcriptions` de OpenAI.

| Variable | Ejemplo |
|---|---|
| `STT_BASE_URL` | `https://api.openai.com/v1` |
| `STT_MODEL` | `whisper-1` |
| `STT_API_KEY` | La clave del proveedor (puede ser la misma que `LLM_API_KEY`, pero es otra variable) |

Vacío `STT_BASE_URL`: el agente no acepta audio. En desarrollo se usaba el servicio local `stt` (Whisper en CPU,
perfil `ia`), que **no** se usa en producción con Coolify.

## B.3 Correo saliente (SMTP)

Se usa para **recuperar contraseña** e **invitar usuarios**. Cualquier servidor SMTP sirve (un proveedor de correo
transaccional, el de tu hosting o el de tu empresa).

| Variable | Ejemplo | Nota |
|---|---|---|
| `SMTP_HOST` | `smtp.tuproveedor.com` | Vacío: no se envían correos |
| `SMTP_PORT` | `587` | 587 con STARTTLS, o 465/25 según el proveedor |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | los de tu cuenta SMTP | |
| `SMTP_STARTTLS` | `true` | `false` solo para servidores locales sin cifrado |
| `SMTP_FROM` | `IONDU <no-responder@tuempresa.com>` | El remitente; el proveedor suele exigir que el dominio esté verificado |
| `APP_PUBLIC_URL` | `https://app.tuempresa.com` | Dominio de los enlaces dentro de los correos |

Si `SMTP_HOST` queda vacío, el sistema sigue funcionando: los usuarios nuevos reciben una **contraseña temporal** que
ve el Administrador, y "olvidé mi contraseña" no enviará nada. Para evitar que los correos caigan en spam, configura
SPF y DKIM del dominio remitente en tu proveedor.

> Distinto de esto: el **correo de facturas de proveedores** (IMAP) lo configura cada empresa dentro de la app
> (Configuración → Correo de facturas), no con variables.

## B.4 Almacenamiento de PDF

Guarda el RIDE (PDF) de cada factura. Cualquier servicio con **API S3** sirve: Supabase Storage (paso 4), AWS S3,
Cloudflare R2, Backblaze B2, MinIO propio, etc.

| Variable | Qué es |
|---|---|
| `STORAGE_ENDPOINT_URL` | Endpoint S3 del servicio |
| `STORAGE_REGION` | Región (`us-east-1` por defecto; algunos servicios aceptan `auto`) |
| `STORAGE_ACCESS_KEY_ID` / `STORAGE_SECRET_ACCESS_KEY` | Credenciales de la clave S3 |
| `STORAGE_BUCKET` | Nombre del bucket, **privado** (por defecto `rides`) |

Para cambiar de proveedor: crea el bucket privado y las credenciales en el nuevo servicio, actualiza las cinco
variables y redespliega. **Los PDF ya guardados no se mueven solos**: cópialos al bucket nuevo con la herramienta de
tu proveedor (por ejemplo, `rclone`), o conserva el bucket anterior. Sin `STORAGE_ENDPOINT_URL` no se generan RIDE.

## B.5 Base de datos distinta de Supabase

IONDU solo necesita un **PostgreSQL 17** con:
- Acceso por **SSL** (`?sslmode=require` en las cadenas).
- Un usuario **administrador** capaz de crear roles y tablas (para `MIGRATION_DATABASE_URL`).
- Permiso para crear tres roles (`iondu_app`, `iondu_auth`, `iondu_worker`) y asignarles `LOGIN` y contraseña.
- Si usas un **pooler de conexiones**, en **modo sesión** (no *transaction*), porque la API fija la empresa de cada
  sesión con `set_config`.

Los pasos son los mismos que en el paso 3 y 7: arma las cuatro cadenas con el host de tu proveedor (sin los sufijos
`.<ref>` de Supabase, que son propios de su pooler), ejecuta `alembic upgrade head` y los `ALTER ROLE … LOGIN`.
Mantén la versión mayor de PostgreSQL igual o más nueva que la usada en el CI (17).

## B.6 Facturación real con el SRI

Hoy las facturas pueden usar un **SRI simulado** (solo demostración, sin validez tributaria). Para facturar de
verdad:

1. Asegúrate de que `SRI_SIMULADO_EMPRESAS` esté **vacía** en las variables de entorno.
2. La empresa necesita su **RUC habilitado para facturación electrónica** y su **certificado de firma `.p12`**
   (el que entrega la entidad certificadora) con su contraseña.
3. En la app: **Configuración → Empresa → Firma electrónica**: sube el `.p12` (máximo 5 MiB) y escribe su
   contraseña. Queda **cifrado** en la base con `MASTER_ENCRYPTION_KEY` y nunca se escribe en disco.
4. Con **Ambiente = Pruebas**, emite una factura y revisa que el SRI la autorice y el RIDE se vea bien. Es la prueba
   real que falta hacer con el certificado del cliente.
5. Cuando todo esté validado, cambia el **Ambiente a Producción**.

## B.7 Resumen: de local a producción

| Servicio | En local (desarrollo) | En producción | Dónde se cambia |
|---|---|---|---|
| Base de datos | PostgreSQL en contenedor (`db`) | Supabase u otro PostgreSQL | `DATABASE_URL`, `AUTH_DATABASE_URL`, `WORKER_DATABASE_URL`, `MIGRATION_DATABASE_URL` |
| Almacenamiento de PDF | SeaweedFS en contenedor (`storage`) | Supabase Storage u otro S3 | `STORAGE_*` |
| IA (texto y fotos) | Ollama con `qwen2.5:7b` | Proveedor compatible con OpenAI, con la clave de la empresa | `LLM_*` |
| Voz | Whisper local (`stt`, perfil `ia`) | Servicio `/v1/audio/transcriptions` | `STT_*` |
| Correo saliente | Mailpit (bandeja de prueba) | SMTP real | `SMTP_*`, `APP_PUBLIC_URL` |
| Facturas al SRI | Simulado | SRI real con `.p12` | `SRI_SIMULADO_EMPRESAS` vacía + subir `.p12` |
| Dominio y HTTPS | `http://localhost:8080` | Coolify (Traefik + Let's Encrypt) | Dominio del servicio `web` |
| Archivos de compose | `docker-compose.yml` + `override` | Solo `docker-compose.yml` | Ruta del recurso en Coolify |

---

# Parte C · Referencia

## C.1 Todas las variables

Marcadas con ✱ las que el despliegue **exige** (sin ellas Docker Compose se detiene con un error).

| Variable | Obligatoria | Para qué | Por defecto |
|---|---|---|---|
| `DATABASE_URL` ✱ | Sí | Datos del negocio (rol `iondu_app`) | — |
| `AUTH_DATABASE_URL` ✱ | Sí | Login y contraseñas (rol `iondu_auth`), solo la recibe `api` | — |
| `WORKER_DATABASE_URL` ✱ | Sí | Worker (rol `iondu_worker`) | — |
| `MIGRATION_DATABASE_URL` ✱ | Sí | Migraciones y primer usuario (administrador de la base) | — |
| `AUTH_JWT_PRIVATE_KEY` | Sí (sin ella no hay login) | Firma de las sesiones | — |
| `MASTER_ENCRYPTION_KEY` | Sí para guardar `.p12` | Cifrado de certificados y claves de correo | — |
| `APP_ENV` | No | `production` o `development` (en `development` se abre `/api/docs`) | `production` |
| `APP_PUBLIC_URL` | Recomendada | Dominio de los enlaces de los correos | `http://localhost:8080` |
| `LOG_LEVEL` | No | Detalle de los logs | `info` |
| `AUTH_ACCESS_TOKEN_MINUTES` / `AUTH_REFRESH_TOKEN_DAYS` | No | Duración de la sesión | 15 / 7 |
| `STORAGE_ENDPOINT_URL`, `STORAGE_REGION`, `STORAGE_ACCESS_KEY_ID`, `STORAGE_SECRET_ACCESS_KEY`, `STORAGE_BUCKET` | Para el PDF | Almacenamiento S3 | región `us-east-1`, bucket `rides` |
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_VISION_MODEL`, `LLM_TIMEOUT_SECONDS` | Para el agente | IA de texto y fotos | modelo `qwen2.5:7b`, 120 s |
| `STT_BASE_URL`, `STT_MODEL`, `STT_API_KEY` | Para audio | Voz a texto | modelo `Systran/faster-whisper-small` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_STARTTLS`, `SMTP_FROM` | Para correos | Correo saliente | puerto 587, STARTTLS activo |
| `SRI_SIMULADO_EMPRESAS` | **Debe estar vacía** | Facturación de demostración | vacía |
| `CORS_ORIGINS` | No | Solo para `ng serve` en desarrollo; vacía en producción | vacía |
| `NG_BUILD_CONFIGURATION`, `NG_APP_NAME` | No | Solo en la construcción del frontend | `production`, `iondu-app` |

Solo para desarrollo local (no cargar en Coolify): `POSTGRES_PASSWORD`, `DEV_USER_ID`, `COMPOSE_PROFILES`.

## C.2 Checklist de entrega

Marca cada punto antes de dar el sistema por entregado.

**Infraestructura**
- [ ] VPS con 2 vCPU / 4 GB, Ubuntu 24.04, firewall con solo 22, 80 y 443 abiertos.
- [ ] Coolify instalado, con dominio propio y el puerto 8000 cerrado.
- [ ] Dominio de la app apuntando al VPS, con HTTPS válido.
- [ ] Snapshots del VPS y avisos de despliegues fallidos activados.

**Base de datos y almacenamiento**
- [ ] Proyecto de Supabase (o base externa) creado y con la contraseña del administrador guardada.
- [ ] Bucket privado `rides` y claves S3 creadas.
- [ ] `alembic upgrade head` ejecutado sin errores y los tres roles con `LOGIN`.
- [ ] `/api/health` responde `"database": "ok"`.

**Seguridad**
- [ ] `MASTER_ENCRYPTION_KEY` y `AUTH_JWT_PRIVATE_KEY` generadas para este ambiente y **respaldadas fuera del servidor**.
- [ ] `SRI_SIMULADO_EMPRESAS` vacía.
- [ ] `APP_ENV=production` (no existe `/api/docs`).
- [ ] Ningún `.env`, `.p12` ni clave dentro del repositorio.
- [ ] Contraseñas de los usuarios iniciales cambiadas (no se usan las de demostración).

**Servicios**
- [ ] Clave de IA cargada y probada en Agente IA; límite mensual de tokens fijado.
- [ ] SMTP configurado; llega el correo de "olvidé mi contraseña".
- [ ] Empresa creada, con su Administrador, y datos de facturación completos.
- [ ] `.p12` de la empresa cargado y una factura de **Pruebas** autorizada por el SRI, con su RIDE.

**Operación**
- [ ] Copia diaria programada, copia fuera del servidor y **restauración probada**.
- [ ] Quien administra conoce el manual técnico, sección 7 (operación y problemas frecuentes).
- [ ] Se entregó el manual de usuario a cada rol.

## C.3 Si algo falla

| Síntoma | Qué revisar |
|---|---|
| El despliegue se detiene pidiendo una variable | Falta una de las cuatro conexiones (✱ en C.1). |
| `web` no arranca | Espera a que `api` esté *healthy* (`web` depende de él). Revisa los logs de `api`. |
| `/api/health` → `"database": "error"` | Usuario y clave de la cadena (los de los `ALTER ROLE`), el sufijo `.<ref>` del pooler de Supabase, `?sslmode=require`, puerto 5432 y modo sesión. Reinicia `api` y `worker` tras corregir. |
| `permission denied` al operar | Faltan migraciones: `alembic upgrade head`. |
| No puedes entrar al login | `AUTH_JWT_PRIVATE_KEY` vacía o mal pegada (una sola línea, con `\n`), o no creaste el usuario del paso 7. |
| El agente dice que no está configurado | `LLM_BASE_URL` vacío. Ver B.1. |
| El agente falla con error del proveedor | Clave inválida o sin saldo, modelo mal escrito, o el proveedor no soporta salida estructurada estricta. Mira `logs api`. |
| No llegan los correos | `SMTP_*`, remitente verificado en el proveedor, y spam. Ver B.3. |
| Las facturas no tienen PDF | Variables `STORAGE_*`, o el bucket no existe o no es el de `STORAGE_BUCKET`. |
| Las facturas se quedan "En proceso" | `worker` caído (`unhealthy`) o el SRI sin respuesta; ver `logs worker`, reintenta solo. |
| Las sesiones se cierran tras un despliegue | Cambió `AUTH_JWT_PRIVATE_KEY`. |
| Los `.p12` ya no se pueden usar | Cambió o se perdió `MASTER_ENCRYPTION_KEY`. Restáurala del respaldo o vuelve a subir los certificados. |

Más diagnóstico en el [manual técnico](MANUAL_TECNICO.md), sección 7.
