# IONDU · Manual técnico

Para quien va a mantener, ampliar u operar el código. Explica cómo está armado el sistema, por qué, y cómo
trabajar en él. Los detalles que ya tienen su propio documento se enlazan en vez de repetirse:

| Para saber… | Ver |
|---|---|
| Cómo instalarlo en un servidor, cambiar la IA, el correo o la base | [`MANUAL_DESPLIEGUE.md`](MANUAL_DESPLIEGUE.md) |
| Cómo se usa cada pantalla | [`MANUAL_USUARIO.md`](MANUAL_USUARIO.md) |
| Cada endpoint, con sus campos y errores | [`docs/API.md`](../docs/API.md) |
| Por qué se tomó cada decisión | [`docs/DECISIONES.md`](../docs/DECISIONES.md) |
| Tablas, columnas y permisos de la base | [`docs/MATRIZ_BASE_DATOS.md`](../docs/MATRIZ_BASE_DATOS.md) y [`docs/SEGURIDAD_BD.md`](../docs/SEGURIDAD_BD.md) |
| Qué está hecho y qué falta | [`docs/ESTADO.md`](../docs/ESTADO.md) |

---

## 1. Visión general

IONDU es una PWA multi-tenant (varias empresas en un mismo sistema, aisladas entre sí) para PyMEs ecuatorianas:
ventas con factura electrónica del SRI, gastos, inventario, dashboard financiero y un agente de IA.

```
Navegador (PWA Angular)
        │  HTTPS, mismo origen: todo va a /api/...
        ▼
   web  (Nginx)  ── sirve la app y reenvía /api/* ──►  api  (FastAPI)  ──►  PostgreSQL (Supabase)
                                                          │            └─►  Almacenamiento S3 (PDF de facturas)
                                                          ├──────────────►  Servicio de IA (API tipo OpenAI)
                                                          └──────────────►  Servidor de correo (SMTP)
                                          worker (Python) ──► SRI (facturas)   ·   buzón IMAP de cada empresa
```

| Servicio | Tecnología | Qué hace |
|---|---|---|
| `web` | Angular 22 + Nginx | Sirve la app y reenvía `/api/*`. Es el único con dominio público. |
| `api` | FastAPI (Python 3.12) | Toda la lógica de negocio. Salud en `/api/health`. |
| `worker` | Python, misma imagen que `api` | Envía facturas al SRI y lee el correo de facturas de proveedores. |

Los contenedores **no guardan estado**: los archivos van al almacenamiento S3 y los datos a PostgreSQL.

### Reglas que no se rompen
(Son los acuerdos del proyecto; ver también [`docs/DECISIONES.md`](../docs/DECISIONES.md) 2.9.)
- Solo PostgreSQL (Supabase), nunca sintaxis de MySQL.
- **Toda consulta filtra por `id_empresa`**, y además la base lo exige con RLS (ver 3.3).
- Las peticiones del frontend usan rutas relativas `/api/...`, nunca URLs absolutas.
- Las fechas y los comprobantes usan la zona horaria `America/Guayaquil`.
- Los certificados `.p12` no se guardan en disco: se descifran en memoria solo al firmar.
- La IA **nunca crea ni altera ingresos**, y toda acción sugerida sobre inventario o gastos necesita la confirmación
  explícita del usuario.
- El Dashboard es exclusivo del rol Administrador.

---

## 2. Estructura del repositorio

```
IONDU/
├── backend/            API y worker (Python)
├── frontend/           Aplicación Angular
├── database/           schema.sql: esquema de referencia (la verdad son las migraciones de Alembic)
├── docs/               Documentación
├── scripts/            Copias de seguridad y prueba de restauración
├── docker-compose.yml          Servicios de producción (lo que lee Coolify)
├── docker-compose.override.yml Solo desarrollo: base, almacenamiento, correo y voz locales
└── .env.example        Plantilla de variables de entorno
```

### 2.1 Backend (`backend/app/`)

| Carpeta | Contenido |
|---|---|
| `main.py` | Crea la app FastAPI, registra los routers bajo `/api` y los manejadores de error. |
| `api/` | **Rutas.** Un archivo por módulo (`sales.py`, `expenses.py`, `inventory.py`…). `deps.py` resuelve la sesión, la empresa y el rol. |
| `schemas/` | **DTO** con Pydantic: lo que entra y sale por la API. |
| `services/` | **Servicios:** reglas de negocio (`venta.py`, `gasto.py`, `inventario.py`, `autenticacion.py`…). |
| `repositories/` | **Repositorios:** consultas a la base filtradas por empresa. |
| `models/` | **Modelos** SQLAlchemy: una clase por tabla. |
| `core/` | Configuración (`config.py`), errores comunes, cifrado, contraseñas, correo saliente. |
| `db/` | Sesión de base de datos y contexto de empresa. |
| `sri/` | Facturación electrónica: clave de acceso, XML, firma XAdES-BES, RIDE (PDF), servicios web del SRI, modo simulado. |
| `ia/` | Agente: cliente del modelo, catálogo de acciones, lectura de imágenes, voz y recomendaciones. |
| `correo_entrante/` | Lectura por IMAP de facturas de proveedores. |
| `worker/` | Bucle que ejecuta las tareas en segundo plano. |

Fuera de `app/`: `alembic/` (migraciones), `scripts/` (comandos de administración), `tests/` (pruebas).

### 2.2 Frontend (`frontend/src/app/`)

| Carpeta | Contenido |
|---|---|
| `core/` | Lo transversal: `guards/` (autenticación y rol), `interceptors/` (token, errores, carga), `services/` (sesión, tema, avisos), `layout/` (cabecera, menú lateral, shell). |
| `features/` | Un módulo por área: `dashboard`, `sales`, `expenses`, `inventory`, `ai-agent`, `recommendations`, `settings`, `audit`, `auth`. Cada uno con `pages/`, `components/`, `services/`, `models/` y su archivo de rutas. |
| `shared/` | Componentes reutilizables (`button`, `card`, `data-table`, `modal`, `stat-card`, `logo`…), utilidades y los íconos. |
| `styles/` (en `src/`) | `_tokens.scss` (colores, tipografía, radios, sombras), `_base.scss`, `_auth-brand.scss`. |

El menú se define en `core/layout/sidebar/nav-items.const.ts` (qué rol ve qué opción).

---

## 3. Backend en profundidad

### 3.1 Las cinco capas

Una petición atraviesa siempre las mismas capas, cada una con una sola responsabilidad:

```
Ruta (api/)  →  Esquema (schemas/)  →  Servicio (services/)  →  Repositorio (repositories/)  →  Modelo (models/)
 recibe HTTP     valida y da forma      reglas de negocio        consultas a la base             tablas
```

**Ejemplo real: registrar una venta (`POST /api/sales`).**

1. `api/sales.py` → `create_sale(datos: SaleCreate, …)` recibe la petición. Solo traduce HTTP a una llamada.
2. `schemas/venta.py` → `SaleCreate` valida el cuerpo. Aquí solo viajan **productos y cantidades**: el precio y el
   IVA no vienen del navegador (`DECISIONES.md` 2.25).
3. `services/venta.py` → `VentaService.crear()` aplica las reglas: productos activos, stock suficiente, totales
   (con `sri/totales.py`), una sola transacción para la venta, sus líneas, el descuento de stock y el movimiento
   de inventario. Si algo falla, no se guarda nada.
4. `repositories/venta.py` → `VentaRepository` bloquea los productos (`SELECT … FOR UPDATE`, en orden de id para
   evitar bloqueos cruzados) y guarda los registros, siempre filtrando por `id_empresa`.
5. `models/venta.py`, `detalle_venta.py`, `movimiento_inventario.py` son las tablas.

Los errores de negocio son excepciones propias (`core/errors.py`: `NotFoundError`, `UnprocessableError`…) que
`main.py` convierte en un formato único `{ code, message }` (ver [`API.md`](../docs/API.md) sección 2).

### 3.2 Patrones de diseño usados

| Patrón | Dónde | Para qué |
|---|---|---|
| **DTO** | `schemas/` | La API nunca expone los modelos de la base directamente. |
| **Repositorio** | `repositories/` | Aísla las consultas; el servicio no escribe SQL. |
| **Inyección de dependencias** | `api/deps.py` (`Depends` de FastAPI) | La ruta recibe ya resueltas la sesión (`DbSession`), la empresa (`EmpresaId`), el rol (`SoloAdministrador`) y el auditor. Facilita las pruebas. |
| **Estrategia** | `sri/emision.py` y `sri/simulado.py` | La firma/emisión es intercambiable: real contra el SRI o simulada para demostraciones. |

### 3.3 Aislamiento entre empresas (multi-tenant)

Hay **dos candados**, para que un error en uno no filtre datos:

1. **En el código:** cada repositorio recibe `empresa_id` y lo agrega a toda consulta.
2. **En la base (RLS, Row Level Security):** `db/session.py` fija la empresa de la sesión con `set_config(...)`
   y PostgreSQL rechaza cualquier fila de otra empresa, aunque el código se equivoque.

La API se conecta como `iondu_app` (sin privilegios de administrador, sujeto a RLS), el login como `iondu_auth`
(el único que lee hashes de contraseñas) y el worker como `iondu_worker`. Detalle en
[`SEGURIDAD_BD.md`](../docs/SEGURIDAD_BD.md).

### 3.4 Autenticación y roles

- Inicio de sesión propio (no Supabase Auth): contraseña con hash, token de acceso **ES256** de 15 minutos
  (`AUTH_ACCESS_TOKEN_MINUTES`) y token de renovación de 7 días (`AUTH_REFRESH_TOKEN_DAYS`). La llave que firma es
  `AUTH_JWT_PRIVATE_KEY`; si se cambia, se cierran todas las sesiones.
- Un usuario puede pertenecer a varias empresas (`usuario_empresa`), con un rol por empresa:
  **Administrador** u **Operativo**.
- `api/deps.py`: `get_contexto` valida el token y la membresía; `requiere_administrador` bloquea con 403 lo exclusivo
  del Administrador (dashboard, usuarios, ajustes de inventario, correo de facturas, recomendaciones, auditoría).
- El frontend repite esas reglas con `guards/role.guard.ts` y ocultando opciones del menú, pero **la protección real
  es la del backend**.

### 3.5 Facturación electrónica (`app/sri/`)

Flujo de una factura: `clave_acceso.py` (clave de 49 dígitos) → `factura_xml.py` (XML contra el esquema oficial,
carpeta `xsd/`) → `firma.py` / `xades.py` (firma XAdES-BES con el `.p12` descifrado en memoria) → `servicios_web.py`
(envío y consulta de autorización) → `ride.py` (PDF) que se guarda en el almacenamiento S3.

- La **API** crea la factura en estado pendiente; el **worker** la firma, la envía y consulta la autorización,
  con reintentos.
- `simulado.py`: si el id de la empresa está en `SRI_SIMULADO_EMPRESAS` y está en ambiente de pruebas, la factura
  se firma con un certificado de prueba y se "autoriza" sin llegar al SRI; el RIDE dice *SIMULADO - SIN VALIDEZ
  TRIBUTARIA*. **En producción debe estar vacía.**
- El `.p12` de cada empresa se guarda **cifrado** en la base con `MASTER_ENCRYPTION_KEY`
  (`services/certificado_empresa.py`, `core/cifrado.py`).

### 3.6 Agente de IA (`app/ia/` y `services/agente_ia.py`)

- `ia/cliente.py`: `ClienteOpenAICompatible` habla con cualquier servicio que exponga `/v1/chat/completions`
  (Ollama en local; OpenAI u otro proveedor en producción). Pide **salida estructurada** (JSON con esquema) y
  reintenta una vez si el modelo corta la respuesta. Solo cambian `LLM_BASE_URL`, `LLM_MODEL` y `LLM_API_KEY`.
- `ia/agente.py` y `agente_catalogo.py`: el catálogo de acciones permitidas (registrar gasto, corregir gasto,
  mover inventario, crear o actualizar producto…). **Ninguna incluye ventas ni ingresos.**
- `ia/imagen.py` (fotos de facturas, `LLM_VISION_MODEL`) y `ia/voz.py` (audio, `STT_*`).
- El agente solo **propone**: la propuesta se guarda en `accion_ia` y el usuario debe elegir *Confirmar*,
  *Corregir* o *Cancelar* antes de que se escriba nada.
- Consumo: cada llamada suma sus tokens en `consumo_tokens`. Si la empresa tiene límite mensual
  (`PUT /api/ai/usage/limit`, solo Administrador) y lo alcanza, el agente responde 429
  (`services/consumo_ia.py`). El mes es el calendario de Ecuador.
- `ia/recomendaciones.py`: análisis con IA bajo demanda (Recomendaciones).

### 3.7 Worker (`app/worker/`)

`python -m app.worker` corre un bucle cada `WORKER_TICK_SECONDS` (30 s): procesa facturas pendientes y, cada
`IMAP_INTERVALO_SEGUNDOS` (300 s), lee los buzones de correo de facturas de proveedores
(`correo_entrante/`), que dejan **borradores** de gasto para que una persona los confirme. Escribe un archivo
latido (`/tmp/worker-heartbeat`) que usa el healthcheck de Docker: si no se actualiza en 10 minutos, el contenedor
queda `unhealthy`.

### 3.8 Base de datos y migraciones

- Las migraciones están en `backend/alembic/` y **no se aplican solas** al desplegar:
  `alembic upgrade head` (ver el manual de despliegue).
- Todas las tablas del negocio llevan `id_empresa` y políticas RLS.
- `database/schema.sql` es una foto de referencia; si difiere de las migraciones, mandan las migraciones.
- Los scripts de `backend/scripts/` son comandos de administración: `crear_empresa`, `crear_usuario`,
  `generar_llave_jwt`, `cargar_datos_demo` (solo desarrollo) y `configurar_roles_locales` (solo base local).

---

## 4. Frontend en profundidad

- **Angular 22**, componentes *standalone*, **signals** para el estado, plantillas con `@if` / `@for`, rutas
  cargadas bajo demanda (cada `*.routes.ts`) para que el bundle inicial sea pequeño.
- **Peticiones HTTP:** servicios dentro de cada `features/*/services/` que llaman a rutas relativas `/api/...`.
  `auth.interceptor.ts` agrega el token y renueva la sesión si vence; `error.interceptor.ts` convierte los errores
  de la API en avisos; `loading.interceptor.ts` controla el indicador de carga.
- **Listas paginadas:** `core/utils/paged-list.ts` encapsula página, filtros y carga.
- **Estilos:** SCSS con variables CSS (`--color-*`, `--space-*`, `--radius-*`) definidas en
  `src/styles/_tokens.scss`, con tema claro y oscuro. **No hay colores sueltos en los componentes**: se usan los
  tokens. La identidad (paleta, Raleway, Jost, logo) está en `docs/DECISIONES.md` 4.1.
- **Gráficos:** CSS puro, sin librería (`features/dashboard/components/sales-chart`).
- **Animaciones:** CSS con la curva `cubic-bezier(0.22, 1, 0.36, 1)`; las cifras que cuentan usan
  `shared/utils/animated-number.ts`. Respetan "reducir movimiento" (`DECISIONES.md` 4.7).
- **PWA:** service worker de Angular. Al cerrar sesión se limpian `localStorage`, `sessionStorage` y la caché del
  service worker (equipos compartidos).
- **Presupuesto de bundle:** 500 kB para el inicial (`angular.json`); hoy ronda 499 kB. Antes de agregar una
  librería pesada o código al arranque, hay que revisarlo con `npx ng build`.
- **Íconos:** Phosphor, generados con `npm run icons` (agregar uno nuevo: `frontend/scripts/generate-icons.mjs`).

---

## 5. Pruebas

| Qué | Comando | Notas |
|---|---|---|
| Frontend | `cd frontend && npx ng test --watch=false` | Vitest. 237 pruebas hoy. Requiere Node 22.22.3+, 24.15+ o 26. |
| Compilación | `cd frontend && npx ng build` | Debe terminar sin errores y sin superar el presupuesto. |
| Backend | `cd backend && pytest -q` | Con `TEST_DATABASE_URL` hay pruebas con base real; sin ella se saltan. |
| Aislamiento por empresa y roles | `pytest -q tests/postgres_auth` | Necesita un PostgreSQL desechable; ver el `README.md` raíz. |

Las pruebas con base corren con un usuario **restringido** (`iondu_test_runner`, sin SUPERUSER ni BYPASSRLS), igual
que el CI, para demostrar que RLS aísla de verdad. El CI (GitHub Actions) ejecuta lint, pruebas y build.

---

## 6. Cómo trabajar en el proyecto

### 6.1 Formato de commits
`tipo(alcance): descripción en minúsculas, en español, en imperativo y sin punto final` (unos 72 caracteres).
- Tipos: `feat`, `fix`, `refactor`, `docs`, `chore`, `ci`, `test`, `perf`, `style`.
- Alcances: `backend`, `frontend`, `db`, `auth`, `docker`, `nginx`, `sri`, `ia`, `worker`, `inventario`, `gastos`, `ventas`, `dashboard`.
- Un commit por cambio lógico. Revisar `git status` antes: **nunca** entran `.env`, `*.p12`, `*.pfx` ni `*.zip`.

### 6.2 Agregar un endpoint o un módulo nuevo (backend)
1. **Modelo** en `models/` y **migración** (`alembic revision --autogenerate`, revisarla a mano), con `id_empresa`,
   política RLS y los permisos a los tres roles que correspondan.
2. **Esquemas** en `schemas/` (entrada y salida).
3. **Repositorio** en `repositories/`, con `empresa_id` en el constructor y en cada consulta.
4. **Servicio** en `services/` con las reglas y los errores de negocio.
5. **Ruta** en `api/`, usando `EmpresaId`, `DbSession` y, si hace falta, `SoloAdministrador` y `AuditorActual`.
   Registrar el router en `main.py`.
6. **Pruebas** en `tests/`, incluida la de que otra empresa no ve esos datos.
7. Documentar el endpoint en `docs/API.md`.

### 6.3 Agregar una pantalla (frontend)
1. Servicio y modelo en `features/<módulo>/`.
2. Página en `pages/`, registrada en el `*.routes.ts` del módulo (con `roleGuard` si es solo del Administrador).
3. Opción en `nav-items.const.ts`.
4. Usar los componentes de `shared/` y los tokens de color; no inventar colores ni sombras.
5. Pruebas (`*.spec.ts`) y `npx ng build`.

### 6.4 Agregar una acción al agente de IA
Se declara en `ia/agente_catalogo.py`; debe pasar por una propuesta confirmable y **no puede tocar ingresos**.
Cada acción nueva exige su prueba en `tests/test_agente_ia*.py`.

---

## 7. Operación

### 7.1 Ver que todo está bien
- `https://<dominio>/api/health` debe responder `"database": "ok"`.
- `docker compose -f docker-compose.yml ps` muestra la salud de `web`, `api` y `worker` (en Coolify, la pestaña de cada servicio).
- Logs: `docker compose -f docker-compose.yml logs -f api` (o `worker`, `web`). El nivel se cambia con `LOG_LEVEL`.
- La pantalla **Auditoría** (solo Administrador) registra quién hizo qué.

### 7.2 Problemas frecuentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| El despliegue se detiene pidiendo una variable | Falta `DATABASE_URL`, `WORKER_DATABASE_URL`, `MIGRATION_DATABASE_URL` o `AUTH_DATABASE_URL` | Cargarla y volver a desplegar. |
| Todos reciben "sesión expirada" tras un despliegue | Cambió `AUTH_JWT_PRIVATE_KEY` | Es lo esperado; deben iniciar sesión de nuevo. No la cambies sin necesidad. |
| `/api/health` dice `database: error` | Conexión mal escrita, clave de rol incorrecta o falta `?sslmode=require` | Revisar las cuatro conexiones y el `ALTER ROLE … LOGIN PASSWORD` (manual de despliegue, paso 7). |
| "permission denied" tras una versión nueva | Falta aplicar migraciones | `alembic upgrade head`. |
| El agente dice que no está configurado | `LLM_BASE_URL` vacío | Ver "Cambiar la IA" en el manual de despliegue. |
| El agente responde 429 | La empresa llegó a su límite mensual de tokens | El Administrador lo amplía en Configuración → IA. |
| No hay PDF (RIDE) de la factura | Almacenamiento S3 sin configurar o bucket inexistente | Revisar `STORAGE_*` y que el bucket exista y sea privado. |
| Las facturas quedan "En proceso" | El worker no corre, o el SRI no responde | Revisar `logs worker`; el worker reintenta solo. |
| Los usuarios nuevos reciben contraseña temporal en vez de correo | `SMTP_HOST` vacío | Configurar el SMTP. |
| `worker` aparece `unhealthy` | No actualiza el latido hace más de 10 min (se cayó o se bloqueó) | Ver sus logs y reiniciarlo. |

### 7.3 Llaves y contraseñas: cuándo rotarlas

| Secreto | Si se cambia… | Cómo |
|---|---|---|
| `MASTER_ENCRYPTION_KEY` | **Los `.p12` guardados dejan de poder descifrarse.** No cambiarla con certificados cargados. | Respaldarla fuera del servidor. |
| `AUTH_JWT_PRIVATE_KEY` | Se cierran todas las sesiones. Sin otro daño. | `python -m scripts.generar_llave_jwt` y redesplegar. |
| Claves de `iondu_app`, `iondu_auth`, `iondu_worker` | La API o el worker no conectan hasta actualizar su variable. | `ALTER ROLE … PASSWORD '…'` en la base y la misma clave en `DATABASE_URL`, `AUTH_DATABASE_URL` o `WORKER_DATABASE_URL`. |
| `LLM_API_KEY`, `SMTP_PASSWORD`, `STORAGE_*` | Ese servicio deja de funcionar hasta actualizarla. | Cambiarla en el proveedor y en las variables; redesplegar. |
| Contraseña de un usuario | — | El propio usuario en Preferencias, o `scripts.crear_usuario` repetido para la misma persona. |

### 7.4 Copias de seguridad
Ver "Copias de seguridad" en [`docs/DESPLIEGUE.md`](../docs/DESPLIEGUE.md) y el paso 11 del manual de despliegue: volcado
diario con `scripts/respaldar_base.sh`, copia fuera del servidor y prueba mensual de restauración. El volcado **no**
incluye los PDF del almacenamiento ni las variables de entorno; hay que respaldarlos aparte.

### 7.5 Actualizar a una versión nueva
1. Respaldar la base.
2. Redesplegar (en Coolify, *Redeploy* o el despliegue automático desde `main`).
3. Aplicar migraciones: `alembic upgrade head` desde el servicio `api`.
4. Revisar `.env.example` por si hay variables nuevas.
5. Comprobar `/api/health`.
