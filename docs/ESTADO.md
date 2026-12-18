# IONDU · Estado del proyecto y siguientes pasos

> Resumen de traspaso. Última actualización: 10 de diciembre de 2026 (revisión local completa: 215 pruebas del frontend, 641 del backend con PostgreSQL y 80 de autenticación y RLS; recorrido en el navegador con los dos roles; corregido el cierre de sesión desde la cabecera).
> Documentos relacionados: [`DECISIONES.md`](DECISIONES.md) (el porqué de cada decisión) · [`REQUISITOS.md`](REQUISITOS.md) · [`PRESUPUESTO.md`](PRESUPUESTO.md) · [`DESPLIEGUE.md`](DESPLIEGUE.md) · [`CORRECCIONES_PDF.md`](CORRECCIONES_PDF.md)

> **Antes de actualizar un servidor ya instalado:** ejecutar `alembic upgrade head` (hay migraciones nuevas).
> Comandos en [`DESPLIEGUE.md`](DESPLIEGUE.md), sección «Actualizar».

## 1. Qué está hecho

### Infraestructura y repositorio
- Monorepo ordenado: `frontend/`, `backend/` y `docs/`.
- Docker con tres servicios: `web` (Angular + Nginx), `api` (FastAPI) y `worker`. `docker-compose.yml` es compatible con Coolify: solo `web` es público; `api` y `worker` usan `expose`.
- **PostgreSQL local para desarrollo** (servicio `db` en `docker-compose.override.yml`, que Coolify no lee): PostgreSQL 17 como Supabase, en `localhost:15432`. Exige `POSTGRES_PASSWORD` en el `.env` de cada uno.
- **Almacenamiento S3 local** (servicio `storage`, SeaweedFS, solo red interna): guarda los RIDE como lo haría Supabase Storage en producción. El backend usa `boto3` y las variables `STORAGE_*` (25/11/2026, `DECISIONES.md` 1.4).
- `.env.example` sin secretos. El `.gitignore` excluye `.env`, `*.p12`, `*.pfx`, `*.zip` y los archivos de Python (`.venv/`, `__pycache__/`, cachés).
- CI en GitHub Actions: pruebas del frontend, revisión con Ruff y pruebas del backend (dentro de Docker) y construcción de las imágenes **solo con `docker-compose.yml`** (lo mismo que usa Coolify).
- Corregido: `api` y `worker` compartían nombre de imagen y la construcción fallaba a veces con `image ... already exists`.
- `CLAUDE.md` con las reglas del proyecto y el formato obligatorio de commits.

### Backend: inicio de sesión propio
- `POST /api/auth/login`, `/refresh` y `/logout` (25/11/2026, `DECISIONES.md` 2.3): contraseñas con argon2id,
  bloqueo tras 5 intentos, token de acceso `ES256` de 15 minutos firmado por la API y token de renovación rotativo
  en cookie `HttpOnly`. Reemplaza a Supabase Auth; el frontend ya no depende de Supabase para entrar.
- `app/core/seguridad.py` verifica el token (firma, algoritmo, vencimiento, emisor y audiencia) y bloquea los
  ataques `alg: none` y confusión con `HS256`.
- **Empresa y rol desde el token** (`app/api/deps.py`): se buscan en `usuario_empresa`. Un usuario puede tener
  **varias empresas**: con una sola se usa esa; con varias, el frontend elige con `X-Empresa-Id` y el backend
  comprueba la pertenencia. Sin token, `X-Empresa-Id` solo vale en desarrollo. Permiso `SoloAdministrador` para
  lo exclusivo del Administrador (`DECISIONES.md` 2.14).
- `GET /api/me/companies` (selector de empresa) y `GET /api/me` (perfil con los campos de `User` del frontend);
  flujo completo en [`API.md`](API.md), sección 5.
- `PUT /api/company/certificate` (Ariana): el Administrador sube el `.p12`, que se guarda cifrado (`API.md` 6).

### Backend: ventas (fase 1)
- `POST /api/sales`, `GET /api/sales` (historial con filtros de fecha, cliente y método de pago) y
  `GET /api/sales/{id}` ([`API.md`](API.md), sección 8). Registrar exige sesión de usuario.
- En una transacción: venta, líneas, **descuento de stock** con la fila del producto bloqueada (dos ventas
  simultáneas no lo dejan en negativo) y **movimiento de inventario** `VENTA`. Precio e IVA salen del producto y
  los totales del módulo del SRI (`DECISIONES.md` 2.25).
- La factura de la venta se emite desde la propia venta (`POST /api/sales/{id}/invoice`).

### Backend: clientes
- `GET/POST /api/customers`, `GET/PATCH /api/customers/{id}` y `GET /api/customers/lookup` (autocompletar en la
  venta), según [`API.md`](API.md), sección 7. La cédula/RUC se valida con las reglas del SRI y el tipo se deduce de
  10 o 13 dígitos; el consumidor final no se guarda como cliente (`DECISIONES.md` 2.24).

### Backend: primer módulo (categorías y productos)
- Endpoints según [`API.md`](API.md): `GET/POST /api/product-categories` y `GET/POST /api/products`, `GET/PATCH /api/products/{id}`, con páginas, búsqueda y filtros (`categoryId`, `type`, `lowStock`).
- Capas: `models/` (empresa, categoría y producto, idénticos a `schema.sql`, comprobado con `alembic check`) → `repositories/` (cada repositorio recibe la empresa y todas sus consultas la filtran) → `services/` (reglas: categoría de la misma empresa, código único por empresa, el stock no se edita) → `schemas/` (validación y nombres del contrato) → `api/`.
- **Errores con formato único** (`app/core/errors.py`): `{"error": {"code", "message", "details"}}`, con mensajes de validación en español por campo.
- **Empresa de la petición** (`app/api/deps.py`): sale del token; sin token, `X-Empresa-Id` solo vale en desarrollo.
- Pruebas incluido el aislamiento entre empresas. Las de base de datos usan `TEST_DATABASE_URL` (ver sección 3) y en el CI corren contra un PostgreSQL temporal.

### Backend: base de la facturación del SRI (adelanto del Sprint 2)
- `app/sri/identificacion.py`: valida cédula, RUC (persona natural, sociedad y entidad pública), pasaporte,
  consumidor final e identificación del exterior, con mensajes en español (criterio en `DECISIONES.md` 2.16).
- `app/sri/clave_acceso.py`: genera y valida la clave de acceso de 49 dígitos (`DECISIONES.md` 2.17).
- `app/sri/totales.py`: totales e IVA por tarifa con redondeo comercial (`DECISIONES.md` 2.18).
- `app/sri/factura_xml.py`: XML de la factura (versión 2.1.0) validado siempre contra el esquema oficial del SRI
  (`app/sri/xsd/`), sin firmar (`DECISIONES.md` 2.19).
- `app/sri/ride.py`: RIDE en PDF con el código de barras de la clave de acceso, generado a partir del XML (`DECISIONES.md` 2.20).
- `app/sri/servicios_web.py`: cliente de recepción y autorización del SRI, probado con respuestas simuladas (`DECISIONES.md` 2.21).
- `app/sri/emision.py` y `app/sri/firma.py`: flujo de emisión completo con la firma como pieza intercambiable (`DECISIONES.md` 2.22).
- `app/core/cifrado.py` (AES-256-GCM con `MASTER_ENCRYPTION_KEY`) y `app/sri/certificado.py` (abrir el `.p12`, titular y vencimiento): listos para guardar y usar el certificado de cada empresa (`DECISIONES.md` 2.5).
- `app/sri/xades.py`: **firma XAdES-BES** como exige el SRI (RSA-SHA1), verificada en las pruebas con una librería independiente (`DECISIONES.md` 2.23).
- Sin base de datos; 117 pruebas (ninguna se conecta al SRI).
- Las ventas y facturas ya se guardan en la base y el worker reintenta. Falta para facturar: la prueba real contra el SRI de pruebas (requiere el `.p12` y el RUC del cliente).

### Backend (base)
- FastAPI con `/api/health`, hora en `America/Guayaquil`, configuración solo por variables de entorno y documentación `/api/docs` únicamente fuera de producción.
- **Conexión a PostgreSQL** con SQLAlchemy 2.1 + psycopg 3 (`app/db/session.py`): una conexión compartida con pool pequeño, zona horaria de Ecuador y *timeout* de 5 s. Los endpoints piden la sesión con `Depends(get_db)`.
- `/api/health` informa también el estado de la base: `"database": "ok" | "error" | "not_configured"` (siempre responde 200 si el proceso vive).
- **Migraciones con Alembic** (`backend/alembic/`): crean todo el esquema desde una base vacía, con RLS y permisos; el CI lo comprueba con `alembic upgrade head && alembic check`.
- **Clase base de los modelos** (`app/db/base.py`) con nombres de restricciones fijos; los modelos irán en `app/models/`.
- **Ruff** revisa y formatea el código (`backend/pyproject.toml`); las migraciones nuevas se formatean solas.
- Estructura por capas acordada (patrón Repositorio del PDF): `api/` (endpoints) → `schemas/` (datos de entrada y salida) → `services/` (reglas de negocio) → `repositories/` (consultas, siempre por `id_empresa`) → `models/` (tablas). Las carpetas se crean cuando se necesitan.
- Worker con latido (`/tmp/worker-heartbeat`) y apagado limpio ante SIGTERM.
- El login es propio (ver arriba); el estado de cada módulo del frontend está en "Frontend: conexión con la API".

### Base de datos (Ariana)
- **Modelos SQLAlchemy** en `backend/app/models/` (24 tablas): `usuario` propia y `usuario_empresa` con varias
  empresas por usuario, `timestamptz`, `activo` y `UNIQUE` en producto, claves foráneas por
  `(id_empresa, …)` para que la base impida mezclar datos entre empresas, campos anti-duplicados en `gasto`.
- Migraciones Alembic encadenadas desde el esquema inicial: `alembic upgrade head` deja la base completa.
- Auditoría de seguridad de la base (RLS, roles, permisos) y sus pendientes en [`SEGURIDAD_BD.md`](SEGURIDAD_BD.md).
- `database/schema.sql` es el esquema original (sin corregir); queda como referencia histórica.

### Frontend (rediseño completo de la base)
- **Colores:** paleta del manual de marca (Vivo Índigo como acento, Oscuro Índigo, Luminoso Cobalto, Suave Amatista y Apagado Cobalto), en tema claro y oscuro. Por defecto sigue al sistema, con botón de tema en la cabecera. Barra lateral azul marino y pantallas de acceso con el degradado de marca.
- **Tipografía:** Raleway (texto), incluida en la app (no se descarga de Google). Los títulos usan Jost mientras no se instale Ornitons Serial, la fuente de marca (ver `DECISIONES.md` 4.1).
- **Íconos:** Phosphor. Se reemplazaron los 89 emojis. Se generan con `npm run icons`.
- **Logo:** el nuevo del manual de marca (isotipo y logotipo), vectorizado a SVG a partir de sus PNG; si el diseño entrega los SVG originales conviene sustituirlos (`shared/components/logo/logo-mark.const.ts`). Íconos de la PWA y favicon regenerados.
- **Menú lateral:** retráctil a columna de íconos, redimensionable (arrastrando el borde o con el teclado), con una sola sección abierta a la vez (la de la página actual), recordando su estado. Cada sección muestra primero la pantalla a la que redirige.
- **Dashboard:** rejilla alineada, tarjetas de igual altura, gráfico de ingresos con ejes y datos de ejemplo relativos a la fecha actual. **Animado** (barras que crecen, cifras que cuentan, tarjetas que entran) y con barras de proporción en las listas de productos y gastos (`DECISIONES.md` 4.7).
- **Agente IA:** el panel flotante y la página `/ai` se abren con animación y los mensajes entran con ascenso.
- **Gastos:** el menú dice "Historial de gastos" y la tabla muestra el ID de cada gasto.
- **Revisión de usabilidad (18/12/2026):** 28/40 en las heurísticas de Nielsen; el botón de IA ya no tapa contenido, Nueva venta tiene barra de cobro fija, controles táctiles más altos y gráfico sin barras en $0 (`DECISIONES.md` 4.8).
- **Transición entre páginas:** la anterior desaparece al instante y la nueva se desvanece sobre un lienzo vacío.
- **Ventas y facturación unidas:** un solo módulo. Cada venta nueva lleva el interruptor "Emitir factura electrónica" **activado por defecto**; el historial muestra el estado de la factura (Autorizada, En proceso, Rechazada o Sin factura) con filtros, y el detalle permite emitir o reintentar (corrigiendo la cédula o el RUC). Las rutas antiguas `/billing/*` redirigen a Ventas.
- **Accesibilidad:** auditadas con Lighthouse 19 pantallas en escritorio, en tema claro y oscuro, y las principales en móvil: **100 en todas**. Incluye etiquetas vinculadas a sus campos, contraste, orden de encabezados, modales con foco atrapado y filas de tabla operables con teclado.
- **Móvil:** probado a 320, 390 y 768 px sin desborde horizontal. Las tablas se ven como tarjetas, y el menú lateral es un cajón que, cerrado, no recibe foco y se cierra con Escape.
- **Productos:** se crean uno a uno (basta nombre y precio) y el código se genera solo. Se quitaron recetas, producción y la carga desde documento (ver `DECISIONES.md` 3.1.1).
- **Ventanas flotantes:** ya no se cierran si el clic empieza dentro y termina afuera.
- **Cierre de sesión:** limpia `localStorage`, `sessionStorage` y la caché del service worker (regla de `CLAUDE.md`).
- 237 pruebas del frontend.

### Frontend: conexión con la API

Todos los módulos usan `HttpClient` contra `/api/...`; no quedan datos de ejemplo.

| Módulo del frontend | Estado | Servicio |
|---|---|---|
| Login, selector de empresa, `/api/me` | Real | `AuthService`, `MeApiService`, interceptor de autenticación |
| Productos y categorías (pantalla de Productos) | Real | `ProductsApiService` |
| Ventas (nueva venta e historial) | Real | `SalesService` |
| Clientes (autocompletar y crear al vender) | Real | `CustomersApiService` |
| Facturas (emitir, descargar RIDE) | Real | `BillingService` |
| Gastos, categorías de gasto y proveedores | Real | `ExpensesService`, `SuppliersApiService` |
| Movimientos (con entradas y salidas manuales), ajustes y alertas de inventario | Real | `MovementsService`, `AdjustmentsService`, `ProductsService` (caché de `/api/products`) |
| Dashboard | Real | `DashboardService` (`GET /api/dashboard`) |
| Recomendaciones | Real: alertas por reglas y análisis con IA a demanda | `RecommendationsService` |
| Empresa, configuración de facturación y firma electrónica | Real | `TenantService` |
| Bandeja de gastos por correo y buzón | Real: el worker lee por IMAP y el usuario confirma o descarta cada borrador; el Administrador configura el buzón en Configuración → Correo de facturas | `ExpenseInboxService` (`/api/expense-drafts`, `/api/company/email-inbox`) |
| Usuarios (gestión) y cambio de contraseña | Real | `UserDirectoryService`, `AuthService.changePassword` |
| Auditoría | Real: la escribe el backend, solo el Administrador la ve | `AuditService` (`GET /api/audit`) |
| Agente de IA | Real para texto, fotos de facturas, tickets y guías, y mensajes de voz: gastos y movimientos de inventario (Ollama y Whisper en local, `DECISIONES.md` 2.32). Límite mensual de tokens por empresa en Configuración → IA | `AiAgentService` (`/api/ai`) |

**Ventas, clientes y facturas (commits `6d5219a` y `1f143a0`):**
- `SalesService`: `GET /api/sales` (paginado en el servidor) y `POST /api/sales`. Envía `customerId`, `items` y `paymentMethod`; en las líneas de producto el precio y el IVA los calcula el backend. El método de pago `tarjeta` se separó en `tarjeta_debito` y `tarjeta_credito`.
- `CustomersApiService`: `lookup`, `create` y `findOrCreate`. En Nueva venta, al escribir una cédula o RUC completo se autocompleta el cliente; si no existe, se pide el nombre y se crea al confirmar. El consumidor final es `9999999999999` (13 nueves) y no se guarda como cliente (`customerId: null`).
- `BillingService`: `POST /api/sales/{id}/invoice` y `GET /api/sales/{id}/invoice/ride`. Se eliminaron `BillingAdapterService` y `billing.mock.ts`. Estados del backend → frontend: `por_enviar` → Procesando, `por_autorizar` → Pendiente.
- Nueva venta toma los productos de `ProductsApiService`, no del `ProductsService` simulado.
- Errores: `core/utils/api-error.util.ts` extrae el mensaje del formato `{"error": {"code", "message"}}` y el interceptor de errores lo muestra en un solo aviso (los componentes no repiten el aviso). El 404 de `customers/lookup` no muestra aviso (`SKIP_ERROR_TOAST`).
- Pruebas nuevas o reescritas: `sales.service.spec.ts`, `customers-api.service.spec.ts`, `new-sale.spec.ts`, `sales-history.spec.ts`.

**Inventario, gastos, dashboard y empresa (24/11/2026):**
- Los catálogos, movimientos, ventas y gastos se paginan en el servidor (10/12/2026).
- **Inventario.** `ProductsService` ya no tiene datos de ejemplo: es una caché de `/api/products` y cada pantalla llama a `refresh()` al abrirse. `MovementsService` lee `GET /api/inventory/movements` y registra entradas y salidas (`POST`); la pantalla Movimientos tiene un formulario nuevo para eso (RF-4.3). `AdjustmentsService` envía el stock real a `POST /api/inventory/adjustments` (solo Administrador) y arma su historial con los movimientos de tipo `ajuste` (stock anterior = resultante − cantidad). El backend usa `reason`; el frontend lo muestra como `reference`.
- **Gastos.** El formulario pide el total con IVA; la parte que es IVA va aparte en `ivaAmount`. Las categorías vienen de `/api/expense-categories` (7 predefinidas). El proveedor es opcional: con RUC o cédula se busca o crea (`SuppliersApiService`) y se autocompleta el nombre. Se agregó el número de comprobante. El método de pago `tarjeta` se separó en débito y crédito. Una categoría que no existe (por ejemplo las del agente de IA) va a "Otros gastos operativos".
- **Dashboard.** `DashboardService.summary(range)` es ahora un `Observable` de `GET /api/dashboard?from&to`; el cálculo en el navegador se eliminó. Se agregaron tarjetas de gastos por categoría y valor del inventario; el stock bajo sale del backend. Se corrigió `date-range.util.ts`: usaba `toISOString()` (UTC) y en Ecuador cambiaba de día a las 19:00, lo que enviaba un rango equivocado al backend.
- **Recomendaciones.** Mismas reglas que antes, pero sobre los indicadores reales de este mes y el anterior (dos consultas al dashboard). Como el dashboard es solo del Administrador, un Operativo ve el error 403.
- **Empresa.** `TenantService` usa `GET/PUT /api/company`, `PUT /api/company/billing-settings` y `PUT /api/company/certificate` (multipart). La pantalla Empresa ahora tiene datos generales (el RUC es de solo lectura), configuración de facturación (ambiente, establecimiento, punto de emisión, RIMPE, contabilidad, contribuyente especial) y la subida de la firma `.p12` con el estado de vencimiento. Se quitó el teléfono: el backend no lo guarda. El IVA que se muestra en Nueva venta es una constante (`TenantService.ivaRate = 0.15`, solo estimado).
- Se eliminaron `expenses.mock.ts`, `expenses-history.mock.ts`, `inventory-movements.mock.ts`, `products.mock.ts` y `tenant.mock.ts`.
- Pruebas nuevas: `expenses.service.spec.ts`, `inventory-api.service.spec.ts`, `dashboard.service.spec.ts` (incluye las reglas de recomendaciones), `tenant.service.spec.ts`. A las pruebas de los componentes que ahora usan HTTP se les agregó `provideHttpClient()` y `provideHttpClientTesting()`.

**Fase 2 (25/11/2026), resuelto en el frontend:**
- El historial de ventas muestra el estado real de la factura (viene en `Sale.invoice`), la columna "Usuario" (`createdBy`) y permite **reintentar** una factura rechazada.
- **Anular ventas** (solo Administrador, con motivo): sin factura o con factura rechazada. Con factura autorizada o en proceso se requiere nota de crédito.
- **Anular gastos** (solo Administrador, con motivo) desde el detalle del historial; los anulados no cuentan en los totales.
- **Clientes** (`/sales/customers`): listar, crear y editar con `GET/POST/PATCH /api/customers`.
- El Operativo ya no ve en el menú Dashboard, Recomendaciones ni Ajustes de inventario, y esas rutas tienen `roleGuard`.

**Verificación:** la última revisión completa (10/12/2026) está en el encabezado de este documento.

### Documentación
- Requerimientos y presupuesto corregidos en Markdown (el presupuesto baja de $96,93 a $60,93 al mes).
- Guía de despliegue para quien administra el servidor.
- Lista exacta de cambios pendientes en el PDF original.

## 2. Qué falta, por orden

### Avance por módulo (26/11/2026)

| Módulo (requisitos) | Estado | Falta |
|---|---|---|
| Infraestructura | Docker, base local, migraciones con permisos, CI, Ruff, `.gitattributes` | Desplegar en el VPS del cliente |
| 1. Usuarios, roles y empresa | Inicio de sesión propio, gestión de usuarios, varias empresas por usuario, auditoría, **recuperación de contraseña e invitaciones por correo** (Mailpit en local) | Elegir el proveedor de correo de producción |
| 2. Facturación y ventas | Ventas, clientes, emisión (XML, firma XAdES-BES, worker, RIDE en S3), reintentos, anulación. **SRI simulado** para demostración (`DECISIONES.md` 2.33) | Prueba real con el SRI de pruebas (requiere `.p12` y RUC habilitado) |
| 3. Gastos | Categorías, proveedores, registrar, filtrar, editar y anular. **Compra que suma inventario** (RF-4.4). **Facturas por correo** (IMAP, RF-3.2 y 3.3) | Probar con un correo real |
| 4. Productos e inventario | Productos, movimientos, ajustes, alertas, historial, compras desde gastos | — |
| 5. Dashboard | Indicadores reales, solo Administrador | — |
| 6. Agente IA | Texto, foto y voz para gastos e inventario, siempre con confirmación. **Límite mensual de tokens** por empresa (RF-6.1, RF-6.14, RNF-12) | Probar con voces reales y con ruido; confirmar el `pattern` del esquema contra OpenAI antes de producción |
| 7. Recomendaciones | Alertas por reglas y **análisis con IA** a demanda (`DECISIONES.md` 2.35) | — |

### A. Lo que depende del cliente o del equipo
1. **Cliente:** certificado `.p12`, RUC habilitado para facturación electrónica, VPS (mínimo 2 vCPU y 4 GB) y dominio.
2. **Documento:** aplicar [`CORRECCIONES_PDF.md`](CORRECCIONES_PDF.md) al PDF del proyecto.

### B. Código pendiente
0. **Notas de crédito:** una venta con factura autorizada o en proceso no se puede anular desde la app (`409 SALE_HAS_INVOICE`); ante el SRI se anula con una nota de crédito, que todavía no se emite.
1. Si el cliente quiere ajustar las instrucciones del agente por empresa (RF-6.12): hoy el prompt base es fijo en `app/ia/agente.py` y la pantalla simulada se quitó.

**Resuelto el 10/12/2026:** el número de venta es correlativo por empresa (`venta.numero_venta`, migración `c7d9e1f3a246`, lo asigna un disparador). En una base ya creada hay que correr `alembic upgrade head`: las ventas anteriores se renumeran desde 1 en cada empresa. El registro de auditoría conserva el número antiguo.

La revisión requisito por requisito está en [`AUDITORIA_REQUISITOS.md`](AUDITORIA_REQUISITOS.md).

3. Folio de gastos por empresa (hoy el ID es el interno y se comparte entre empresas), usuario operativo aterrizando en Nueva venta, ayuda contextual en Configuración y Facturas recibidas y atajos de teclado (ver `DECISIONES.md` 4.8).
4. Marca: instalar la fuente Ornitons Serial (hoy Jost) y sustituir el logo vectorizado por los SVG originales cuando el diseño los entregue.
5. El bundle inicial está en 499.3 kB de 500 kB de presupuesto: el próximo cambio al arranque exige optimizar o subir el límite.

### C. Pruebas pendientes
1. Instalar la PWA en el celular y comprobar el service worker y la limpieza de caché al cerrar sesión.
2. Revisar en un celular real. En emulación (360 px, 09/12/2026) ya se revisaron las pantallas y se corrigió el botón flotante, que tapaba el micrófono del Agente IA y la confirmación de una venta.
3. Agente de IA con voces reales y con ruido de fondo.
4. Esquema del agente (`pattern` en los textos) contra la API de OpenAI en modo estricto.

### D. Cuando llegue el `.p12`
1. Vaciar `SRI_SIMULADO_EMPRESAS` en el `.env`.
2. Subir el certificado en Configuración → Empresa y reiniciar con `docker compose up -d`.
3. Emitir una factura contra el SRI de pruebas y revisar el RIDE.

## 3. Cómo trabajar en el proyecto

| Tarea | Comando |
|---|---|
| Levantar todo con Docker | `docker compose up -d --build` y abrir http://localhost:8080 |
| Desarrollar el frontend | `cd frontend && npm start` (http://localhost:4200) |
| Pruebas del frontend | `cd frontend && npx ng test --no-watch` |
| Pruebas del backend | `docker build --target test backend` (no hace falta Python local), o `cd backend && .venv\Scripts\python -m pytest` con el entorno virtual |
| Revisar y formatear el backend (Ruff) | `cd backend && .venv\Scripts\ruff check --fix . && .venv\Scripts\ruff format .` (el CI falla si no pasa) |
| Aplicar las migraciones de la base | `docker compose exec api alembic upgrade head` |
| Ver en qué migración está la base | `docker compose exec api alembic current` |
| Crear una migración nueva | `cd backend && alembic revision -m "descripcion"` y completar `upgrade()` y `downgrade()` en `backend/alembic/versions/`; luego `docker compose up -d --build api` y aplicarla |
| Base de datos local | PostgreSQL en `127.0.0.1:15432`, usuario y base `iondu`, contraseña `POSTGRES_PASSWORD` del `.env` |
| Probar la API a mano | Con `APP_ENV=development` en el `.env`: abrir http://localhost:8080/api/docs y enviar el encabezado `X-Empresa-Id` (la empresa debe existir en la tabla `empresa`) |
| Pruebas del backend con base de datos | Una vez: `docker compose exec db createdb -U iondu iondu_test`. Luego, desde `backend/`, definir `TEST_DATABASE_URL=postgresql+psycopg://iondu:<POSTGRES_PASSWORD>@127.0.0.1:15432/iondu_test` y correr `pytest` (sin la variable, esas pruebas se saltan) |
| Agregar un ícono | añadirlo en `frontend/scripts/generate-icons.mjs` y correr `npm run icons` |

**Probar todo el sistema en local (frontend contra el backend real):**
1. Node 22.22.3 o superior, 24.15 o superior, o 26 (el Angular CLI no corre con menos). Luego `cd frontend && npm ci && npx ng test --no-watch`.
2. Con Docker encendido: copiar `.env.example` a `.env` y completar `POSTGRES_PASSWORD`, `APP_ENV=development`, las cuatro conexiones, `DEV_USER_ID=11111111-1111-1111-1111-111111111111`, `STORAGE_ACCESS_KEY_ID` y `STORAGE_SECRET_ACCESS_KEY` (cualquier valor) y `AUTH_JWT_PRIVATE_KEY` (generarla con `docker compose run --rm --no-deps api python -m scripts.generar_llave_jwt`). Luego `docker compose up --build -d`.
3. Preparar la base con los comandos del README ("Base local por primera vez"): migraciones, `configurar_roles_locales` (la API y el worker se conectan como `iondu_app` e `iondu_worker`, como en producción) y `cargar_datos_demo` con `DEMO_PASSWORD` (cafetería con un mes de ventas y usuarios demo con contraseña).
4. Entrar con `admin@demo.iondu.ec` (Administrador) u `operador@demo.iondu.ec` (Operativo) y la contraseña de `DEMO_PASSWORD`. Para crear otro usuario o cambiar una contraseña: `docker compose exec api python -m scripts.crear_usuario --email <correo> --nombre "Nombre" [--empresa 1] [--rol Operativo]` (pide la contraseña sin mostrarla).
5. Abrir http://localhost:8080 y recorrer: venta con cliente nuevo y con consumidor final (baja el stock), emitir factura (sin `.p12` debe dar un error claro), entrada, salida y ajuste de inventario, gasto con y sin proveedor, dashboard con distintos períodos, y configuración de la empresa. Con el Operativo, Dashboard, Recomendaciones, Ajustes y Empresa deben responder 403.
6. Para separar fallos del frontend de los del backend, probar la API sola en http://localhost:8080/api/docs con los encabezados `X-Empresa-Id` y `X-Usuario-Id`.

Ya no existen los usuarios de ejemplo `admin@iondu.demo` y `operador@iondu.demo` ni `scripts/asignar_usuario_local.py`: el login usa los usuarios de la tabla `usuario`.

## 4. Cosas a tener en cuenta
- El contenedor en `localhost:8080` usa la imagen que se construyó la última vez; se actualiza con `docker compose up -d --build`.
- `docker compose up` exige `POSTGRES_PASSWORD` en el `.env` (cualquier valor; ver `.env.example`). Si falta, muestra un error que lo pide.
- Backend sin Docker: Python 3.12 y un entorno virtual en `backend/.venv` (`py -3.12 -m venv .venv` y `.venv\Scripts\python -m pip install -r requirements-dev.txt`). La extensión **Ruff** de VS Code formatea al guardar.
- Los saltos de línea se unifican con `.gitattributes`.
- Commits: formato `tipo(alcance): descripción` en español, sin menciones a IA (ver `CLAUDE.md`).
- Reglas que no se rompen: solo PostgreSQL en Supabase, todo filtrado por `id_empresa`, rutas HTTP relativas `/api/...`, `.p12` solo en memoria y la IA nunca altera ingresos.
