# IONDU · Contrato de la API

> Qué datos viajan entre el frontend y el backend. Si cambia un endpoint, se actualiza aquí **antes** de programarlo.
> Estado de cada endpoint: ✅ disponible · 🚧 en construcción · ⏳ pendiente de una decisión.
> La documentación interactiva está en `/api/docs` (solo fuera de producción).

## 1. Reglas generales

- **Rutas relativas** bajo `/api/...` (Nginx las reenvía a la API). Nombres de rutas y del JSON en **inglés**, con
  el estilo del frontend (`camelCase`); la base de datos sigue en español y el backend traduce.
- **Empresa (multi-tenant):** cada petición trabaja solo con los datos de la empresa del usuario. Nunca se envía
  `id_empresa` en el cuerpo ni en la ruta.
  - **Con sesión:** encabezado `Authorization: Bearer <token>` (el `access_token` de Supabase Auth). La empresa y
    el rol salen de las pertenencias del usuario (tabla `usuario_empresa`). Un usuario **puede pertenecer a varias
    empresas**: si tiene una sola, se usa esa; si tiene varias, el frontend envía también `X-Empresa-Id` con la
    elegida, y el backend comprueba que el usuario pertenezca a ella. Ver sección 5.
  - **Sin sesión, solo desarrollo:** encabezado `X-Empresa-Id: <número>`, con rol Administrador, para probar sin
    login. En cualquier otro entorno se responde `401`.
  - **Usuario demo, solo desarrollo:** además de `X-Empresa-Id`, el encabezado `X-Usuario-Id: <uuid>` actúa como
    ese usuario con su pertenencia real (rol y nombre), así se pueden registrar ventas, gastos y movimientos desde
    Swagger sin Supabase. `backend/scripts/cargar_datos_demo.py` crea el Administrador
    `11111111-1111-1111-1111-111111111111` y el Operativo `22222222-2222-2222-2222-222222222222`. En producción se ignora.
- **IDs:** números enteros (`"id": 12`). *En el frontend hoy son texto (`id: string`); hay que cambiarlos a `number`.*
- **Montos y cantidades:** números con hasta 2 decimales (`"salePrice": 2.5`).
- **Fechas:** texto ISO 8601 con zona horaria de Ecuador (`"2026-10-25T14:30:00-05:00"`).
- **Listas con páginas:** igual que `PageResult` del frontend.

  ```json
  { "items": [ ... ], "total": 57, "page": 1, "pageSize": 20 }
  ```
  Parámetros: `page` (desde 1, por defecto 1) y `pageSize` (por defecto 20, máximo 100).

## 2. Errores

Todo error responde con la misma forma, para que el frontend lo muestre sin casos especiales:

```json
{
  "error": {
    "code": "PRODUCT_SKU_TAKEN",
    "message": "Ya existe un producto con el código ABC-001.",
    "details": []
  }
}
```

- `code`: identificador fijo para el programa (no cambia aunque cambie el texto).
- `message`: texto en español que se puede mostrar al usuario.
- `details`: solo en errores de validación; un elemento por campo.

  ```json
  "details": [ { "field": "salePrice", "message": "Debe ser mayor o igual a 0." } ]
  ```

| HTTP | `code` | Cuándo |
|---|---|---|
| 400 | `BAD_REQUEST` | El cuerpo no es un JSON válido o no está en UTF-8 |
| 401 | `UNAUTHENTICATED` | Falta identificar al usuario o la empresa |
| 403 | `FORBIDDEN`, `NO_COMPANY`, `COMPANY_ACCESS_DENIED` | Se sabe quién es el usuario, pero no puede hacer esto (ver sección 5) |
| 404 | `NOT_FOUND` | El recurso no existe **o es de otra empresa** (no se revela cuál de las dos) |
| 409 | `PRODUCT_SKU_TAKEN`, `COMPANY_SELECTION_REQUIRED`, … | Choca con un dato existente, o falta elegir empresa (sección 5) |
| 422 | `VALIDATION_ERROR` | Datos con formato o valores inválidos (ver `details`) |
| 503 | `DATABASE_UNAVAILABLE` | La base de datos no responde |
| 500 | `INTERNAL_ERROR` | Error inesperado (el detalle queda en los registros del servidor, no en la respuesta) |

## 3. Categorías de producto

### Objeto `ProductCategory`

| Campo | Tipo | Columna en la base | Notas |
|---|---|---|---|
| `id` | number | `id_categoria_producto` | Solo lectura |
| `name` | string (1–100) | `nombre` | Obligatorio |
| `description` | string \| null (≤255) | `descripcion` | Opcional |

### Endpoints

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/product-categories` | Todas las categorías de la empresa, ordenadas por nombre (sin páginas: son pocas) | `200` con `ProductCategory[]` |
| ✅ | `POST /api/product-categories` | Crea una categoría. Cuerpo: `{ "name", "description"? }` | `201` con `ProductCategory` |

## 4. Productos

### Objeto `Product`

| Campo | Tipo | Columna en la base | Notas |
|---|---|---|---|
| `id` | number | `id_producto` | Solo lectura |
| `sku` | string (1–25) | `codigo_principal` | Código interno del producto. Máximo 25 porque es el límite de `codigoPrincipal` en el XML de la factura del SRI. Opcional al crear: sin código se genera `P-0001`. |
| `name` | string (1–150) | `nombre` | Obligatorio |
| `description` | string \| null | `descripcion` | Opcional |
| `categoryId` | number | `id_categoria_producto` | Obligatorio; debe ser una categoría de la misma empresa |
| `categoryName` | string | `categoria_producto.nombre` | Solo lectura, para mostrar en tablas |
| `type` | `"venta"` \| `"insumo"` \| `"ambos"` | `tipo` | ⏳ Provisional (RF-4.1); por defecto `"venta"` |
| `unit` | string (1–20) | `unidad_medida` | Por defecto `"UNIDAD"` |
| `salePrice` | number ≥ 0 | `precio_venta` | Por defecto 0 (un insumo que no se vende queda en 0) |
| `cost` | number ≥ 0 | `precio_compra` | Por defecto 0 |
| `appliesVat` | boolean | `aplica_iva` | Por defecto `true`; necesario para facturar |
| `currentStock` | number | `stock_actual` | **Solo se fija al crear** (≥ 0, por defecto 0). Después cambia por ventas, compras y ajustes de inventario, nunca editando el producto |
| `minStock` | number ≥ 0 \| null | `stock_minimo` | Opcional; sin valor, no hay alerta |
| `lowStock` | boolean | (calculado) | Solo lectura; `true` si `minStock` tiene valor y `currentStock ≤ minStock` (RF-4.6) |
| `active` | boolean | `producto.activo` | Lectura y edición; por defecto `true` (RF-4.1) |

Ejemplo:

```json
{
  "id": 12,
  "sku": "CAF-250",
  "name": "Café molido 250 g",
  "description": null,
  "categoryId": 3,
  "categoryName": "Bebidas",
  "type": "venta",
  "unit": "UNIDAD",
  "salePrice": 4.5,
  "cost": 2.8,
  "appliesVat": true,
  "currentStock": 18,
  "minStock": 5,
  "lowStock": false
}
```

### Endpoints

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/products` | Lista con páginas, ordenada por nombre. Filtros opcionales: `search` (busca en `sku` y `name`), `categoryId`, `type`, `lowStock=true`, `sellable=true` (activos que no son insumo) | `200` con `PageResult<Product>` |
| ✅ | `GET /api/products/{id}` | Un producto | `200` con `Product`, o `404` |
| ✅ | `POST /api/products` | Crea un producto. Cuerpo: todos los campos editables (`sku`, `name`, `categoryId` obligatorios) y `currentStock` inicial | `201` con `Product`; `409 PRODUCT_SKU_TAKEN` si el código ya existe en la empresa; `422 CATEGORY_NOT_FOUND` si la categoría no existe |
| ✅ | `PATCH /api/products/{id}` | Modifica solo los campos enviados. **No acepta `currentStock`** | `200` con `Product`; mismos errores que al crear, y `404` |
| ✅ | Desactivar / reactivar | `PATCH` con `{ "active": false }` o `{ "active": true }` | Disponible; los productos inactivos siguen visibles en el listado |

No hay `DELETE`: un producto con ventas o movimientos no se puede borrar sin romper el historial; se desactiva.

## 5. Sesión

El backend gestiona el inicio de sesión (`DECISIONES.md` 2.3). El login entrega un **token de acceso** (JWT de
15 minutos) que el frontend guarda en memoria y envía en cada petición: `Authorization: Bearer <token>`. La sesión
se mantiene con una **cookie de renovación** (`iondu_refresh`, `HttpOnly`) que el navegador envía solo a
`/api/auth`. Con el token, el backend busca la empresa y el rol del usuario en `usuario_empresa` (solo pertenencias
`ACTIVO`).

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `POST /api/auth/login` | Cuerpo `{ "email", "password" }`. Verifica la contraseña y crea la sesión | `200` con `AuthToken` y la cookie |
| ✅ | `POST /api/auth/refresh` | Con la cookie: entrega un token nuevo y rota la cookie. Sirve también para recuperar la sesión al recargar la página | `200` con `AuthToken` y la cookie nueva |
| ✅ | `POST /api/auth/logout` | Revoca la cookie de renovación y la borra. Sin cookie no falla | `204` |
| ✅ | `GET /api/me/companies` | Empresas activas del usuario, con su rol en cada una. **No** exige haber elegido empresa: sirve para mostrar el selector | `200` con `CompanyOption[]` |
| ✅ | `GET /api/me` | Perfil del usuario en la empresa de la petición. Sirve para comprobar que el login funciona de punta a punta | `200` con `Me` |
| ✅ | `POST /api/me/password` | Cuerpo `{ "currentPassword", "newPassword" }` (mínimo 10 caracteres). Cierra las demás sesiones del usuario y entrega una nueva para este navegador | `200` con `AuthToken` y la cookie |

### Usuarios de la empresa (solo Administrador)

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/users` | Usuarios de la empresa seleccionada, activos e inactivos | `200` con `CompanyUser[]` |
| ✅ | `POST /api/users` | Cuerpo `{ "email", "fullName", "role" }`. Si el correo no tiene cuenta, la crea con una contraseña temporal; si ya la tiene (por otra empresa), solo le da acceso a esta | `201` con `{ "user": CompanyUser, "temporaryPassword": string \| null }` |
| ✅ | `PATCH /api/users/{id}` | Cuerpo con cualquiera de `fullName`, `role`, `active` | `200` con `CompanyUser` |
| ✅ | `POST /api/users/{id}/reset-password` | Genera una contraseña temporal nueva, quita el bloqueo y cierra las sesiones del usuario | `200` con `{ "temporaryPassword" }` |

Objeto `CompanyUser`:

```json
{ "id": "6f1c2a1e-…", "email": "luis@empresa.ec", "fullName": "Luis Pérez", "role": "operator", "active": true, "createdAt": "2026-11-25T10:00:00-05:00" }
```

La contraseña temporal se muestra **una sola vez** (respuestas con `Cache-Control: no-store`); el usuario la cambia
con `POST /api/me/password`. Desactivar (`active: false`) quita el acceso solo a esta empresa.

| HTTP | `code` | Cuándo |
|---|---|---|
| 404 | `USER_NOT_FOUND` | El usuario no pertenece a la empresa seleccionada |
| 409 | `USER_ALREADY_MEMBER` | El correo ya es usuario de esta empresa |
| 409 | `CANNOT_MODIFY_SELF` | El Administrador intenta cambiar su propio rol, desactivarse o restablecer su propia contraseña |
| 409 | `LAST_ADMIN` | El cambio dejaría a la empresa sin un Administrador activo |
| 409 | `USER_IN_OTHER_COMPANY` | Restablecer la contraseña de alguien que también trabaja en otra empresa (solo él puede cambiarla) |
| 422 | `INVALID_EMAIL` | El correo no es válido |
| 422 | `INVALID_CURRENT_PASSWORD` / `SAME_PASSWORD` | En `POST /api/me/password`: la contraseña actual no coincide o la nueva es igual |

Objeto `AuthToken`:

```json
{
  "accessToken": "eyJhbGciOiJFUzI1NiIs…",
  "tokenType": "Bearer",
  "expiresIn": 900,
  "user": { "id": "6f1c2a1e-…", "email": "ana@empresa.ec", "createdAt": "2026-11-25T23:04:55-05:00" }
}
```

`expiresIn` está en segundos. Las respuestas de `/api/auth` llevan `Cache-Control: no-store`.

Objeto `Me` (mismos campos que `User` del frontend, `core/models/user.model.ts`):

```json
{
  "id": "6f1c2a1e-…",
  "email": "ana@empresa.ec",
  "fullName": "Ana Torres",
  "role": "admin",
  "tenantId": 7,
  "active": true
}
```

`role` es `"admin"` para el rol Administrador y `"operator"` para Operativo. `tenantId` es el `id_empresa`.

Objeto `CompanyOption`:

```json
{ "id": 7, "name": "CAFETERÍA DEMO S.A.", "tradeName": "Café Demo", "ruc": "1790010937001", "role": "admin" }
```

**Flujo de inicio de sesión:**

1. Al abrir la app, `POST /api/auth/refresh`: si hay cookie válida se recupera la sesión; si responde `401`, se
   muestra el login.
2. Login con `POST /api/auth/login`.
3. `GET /api/me/companies`. Si devuelve **una** empresa, se usa esa. Si devuelve **varias**, se muestra el
   selector y desde ahí toda petición lleva `X-Empresa-Id: <id elegido>` (se puede cambiar de empresa en cualquier
   momento). Si devuelve **ninguna**, mostrar "tu usuario no tiene acceso".
4. `GET /api/me` (con `X-Empresa-Id` si corresponde) para el perfil y el rol en esa empresa.
5. Al cerrar sesión, `POST /api/auth/logout`.

Errores de sesión:

| HTTP | `code` | Cuándo | Qué hacer en el frontend |
|---|---|---|---|
| 401 | `INVALID_CREDENTIALS` | Correo o contraseña incorrectos, cuenta sin contraseña o desactivada (mismo mensaje en todos los casos) | Mostrar el mensaje en el login |
| 429 | `TOO_MANY_ATTEMPTS` | La cuenta está bloqueada 15 minutos tras 5 intentos fallidos | Mostrar el mensaje en el login |
| 401 | `SESSION_INVALID` | Cookie de renovación ausente, vencida, revocada o reutilizada | Ir al login |
| 401 | `UNAUTHENTICATED` | Sin token o token inválido | Ir al login |
| 401 | `TOKEN_EXPIRED` | El token de acceso venció | Renovar con `POST /api/auth/refresh` y repetir la petición; si falla, ir al login |
| 403 | `NO_COMPANY` | El usuario no tiene empresa asignada o está inactivo | Mostrar "tu usuario no tiene acceso; contacta al administrador" |
| 403 | `COMPANY_ACCESS_DENIED` | `X-Empresa-Id` es de una empresa a la que el usuario no pertenece (o su pertenencia está inactiva) | Volver al selector de empresa |
| 403 | `FORBIDDEN` | Su rol no permite esa acción (por ejemplo, el dashboard es solo para Administrador) | Ocultar o bloquear esa opción |
| 409 | `COMPANY_SELECTION_REQUIRED` | El usuario tiene varias empresas y no envió `X-Empresa-Id` | Mostrar el selector de empresa |
| 503 | `AUTH_NOT_CONFIGURED` | Falta `AUTH_JWT_PRIVATE_KEY` en el servidor | Mostrar "intenta en un momento" |

## 6. Certificado de firma electrónica de la empresa

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `PUT /api/company/certificate` | **Solo Administrador.** Sube el `.p12` de la empresa con su contraseña. Se valida (contraseña, no vencido) y se guarda **cifrado**; nunca se escribe en disco | `200` con `{ "mensaje", "fecha_vencimiento" }` |

Se envía como formulario `multipart/form-data` con dos campos: `archivo` (el `.p12`, máximo 5 MiB) y `clave`.
Errores: `422` si el archivo no es `.p12`, supera el tamaño, la contraseña es incorrecta o el certificado está
vencido; `403` si el usuario no es Administrador.

## 7. Clientes

En la venta se escribe la cédula o el RUC del cliente; si ya existe, se autocompletan sus datos (`lookup`). El
**consumidor final** (`9999999999999`) no se guarda como cliente: se usa directamente en la venta.

### Objeto `Customer`

| Campo | Tipo | Columna en la base | Notas |
|---|---|---|---|
| `id` | number | `id_cliente` | Solo lectura |
| `identificationType` | `"cedula"` \| `"ruc"` \| `"pasaporte"` \| `"exterior"` | `tipo_identificacion` (código SRI `05`, `04`, `06`, `08`) | Opcional al crear: con 10 dígitos se toma cédula; con 13, RUC |
| `identification` | string | `identificacion` | Obligatorio; validado con las reglas del SRI (dígito verificador, provincia, etc.) |
| `name` | string (1–255) | `nombre_razon_social` | Obligatorio |
| `address` | string \| null | `direccion` | Opcional |
| `phone` | string \| null (≤20) | `telefono` | Opcional |
| `email` | string \| null (≤150) | `correo_electronico` | Opcional; si tiene, se le envía la factura |
| `identificationWarning` | string \| null | (calculado) | Solo lectura. Aviso si el RUC de una sociedad no cumple el dígito verificador clásico (se acepta igual, `DECISIONES.md` 2.16) |

### Endpoints

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/customers` | Lista con páginas, ordenada por nombre. Filtro `search` (en identificación y nombre) | `200` con `PageResult<Customer>` |
| ✅ | `GET /api/customers/lookup?identification=…` | Busca por cédula, RUC o pasaporte exactos (para autocompletar en la venta) | `200` con `Customer`, o `404` |
| ✅ | `GET /api/customers/{id}` | Un cliente | `200` con `Customer`, o `404` |
| ✅ | `POST /api/customers` | Crea un cliente | `201` con `Customer`; `409 CUSTOMER_EXISTS` si ya existe esa identificación en la empresa; `422` si la identificación no es válida |
| ✅ | `PATCH /api/customers/{id}` | Modifica solo los campos enviados | `200` con `Customer`; mismos errores que al crear |

No hay `DELETE`: un cliente con ventas o facturas no se puede borrar sin romper el historial.

## 8. Ventas

Registrar una venta **exige sesión** (`Authorization: Bearer`): la venta guarda qué usuario la hizo. Con el encabezado de desarrollo `X-Empresa-Id` se pueden consultar, pero no registrar (`403 USER_SESSION_REQUIRED`).

Una venta admite líneas de **productos** y de **concepto libre** (servicios u otros conceptos sin producto). En las líneas de producto, el backend obtiene el precio y el código de IVA desde el producto. En las líneas de concepto libre, el frontend envía descripción, precio unitario y código de IVA. El código de IVA se conserva como dato histórico en cada detalle de venta.

Los totales se calculan con las reglas del SRI (decisión 2.18), usando aritmética decimal y redondeo comercial.

### Registrar: `POST /api/sales`

Ejemplo con una línea de producto y otra de concepto libre:

```json
{
  "customerId": 5,
  "items": [
    { "productId": 12, "quantity": 2, "discount": 0 },
    {
      "description": "Servicio de instalación",
      "quantity": 1,
      "unitPrice": 15.00,
      "vatPercentageCode": "4",
      "discount": 0
    }
  ],
  "paymentMethod": "efectivo",
  "observation": "Entrega a domicilio"
}
```

| Campo | Tipo | Notas |
|---|---|---|
| `customerId` | number \| null | Un cliente de la empresa (sección 7). `null` = consumidor final |
| `items` | lista (1–200) | Líneas de producto o concepto libre |
| `items[].productId` | number \| null | Para una línea de producto: producto activo de tipo `venta` o `ambos`. Si se omite o es `null`, la línea se interpreta como concepto libre |
| `items[].quantity` | number > 0 | Hasta 4 decimales |
| `items[].discount` | number ≥ 0 | Descuento en dólares de esa línea; por defecto 0, hasta 2 decimales |
| `items[].description` | string | Obligatorio para concepto libre; hasta 255 caracteres |
| `items[].unitPrice` | number ≥ 0 | Obligatorio para concepto libre; hasta 4 decimales |
| `items[].vatPercentageCode` | string | Obligatorio para concepto libre. Códigos admitidos: `"0"` (0 %), `"4"` (15 %), `"5"` (5 %), `"6"` (no objeto de IVA) y `"7"` (exento de IVA) |
| `paymentMethod` | `"efectivo"` \| `"tarjeta_debito"` \| `"tarjeta_credito"` \| `"transferencia"` | Se separa la tarjeta en débito y crédito porque el SRI las distingue |
| `observation` | string \| null (≤255) | Opcional |
| `date` | `AAAA-MM-DD` o `null` | Opcional. Día de la venta en Ecuador, para registrar una venta atrasada (hasta un año; se guarda a las 12:00). Sin fecha o con la de hoy, la hora actual. Fuera de rango: `422 INVALID_SALE_DATE`. La factura electrónica se emite siempre con la fecha del día en que se factura |

**Reglas de las líneas:**
- Una línea de producto envía `productId`, `quantity` y, opcionalmente, `discount`. No debe enviar `description`, `unitPrice` ni `vatPercentageCode`: esos datos se obtienen del producto.
- Una línea de concepto libre no envía `productId` y debe incluir `description`, `quantity`, `unitPrice` y `vatPercentageCode`.
- Un mismo producto no puede repetirse en la lista. Las líneas de concepto libre no están sujetas a esa restricción.
- El descuento no puede superar el importe bruto de su línea.

En una sola transacción (se guarda todo o nada), se crea la venta y sus líneas. **Solo las líneas de producto descuentan stock** y generan su movimiento de inventario (`VENTA`). Las líneas de concepto libre no modifican el inventario.

Respuestas: `201` con `Sale`; `409 INSUFFICIENT_STOCK` si no alcanza el stock (con el producto en `details`); `422` si un producto o cliente no existe en la empresa, está inactivo, no se vende, los datos de una línea son inválidos o el descuento supera el importe bruto; `403 USER_SESSION_REQUIRED` sin sesión de usuario.

### Objeto `Sale`

`id` identifica la venta en las rutas (es global). `number` es el número que se muestra al usuario: correlativo por empresa, lo asigna la base.

```json
{
  "id": 31,
  "number": 12,
  "date": "2026-11-03T15:20:00-05:00",
  "customerId": 5,
  "customerName": "Juan Pérez",
  "customerIdentification": "1710000009",
  "items": [
    {
      "productId": 12,
      "sku": "CAF-250",
      "productName": "Café molido 250 g",
      "quantity": 2,
      "unitPrice": 4.5,
      "discount": 0,
      "vatPercentageCode": "4",
      "subtotal": 9.0
    },
    {
      "productId": null,
      "sku": null,
      "productName": "Servicio de instalación",
      "quantity": 1,
      "unitPrice": 15.0,
      "discount": 0,
      "vatPercentageCode": "4",
      "subtotal": 15.0
    }
  ],
  "subtotal": 24.0,
  "ivaAmount": 3.6,
  "total": 27.6,
  "paymentMethod": "efectivo",
  "status": "completada",
  "observation": "Entrega a domicilio",
  "createdById": "11111111-1111-1111-1111-111111111111",
  "createdBy": "Ana Torres",
  "invoice": {
    "id": 9, "saleId": 31, "invoiceNumber": "001-001-000000007", "accessKey": "0311202601179001...",
    "authorizationStatus": "rechazada", "authorizationNumber": null, "authorizationDate": null,
    "messages": [ { "identifier": "45", "message": "ERROR SECUENCIAL REGISTRADO",
                    "additionalInformation": null, "type": "ERROR" } ],
    "issueDate": "2026-11-03T15:21:00-05:00", "subtotal": 24.0, "taxes": 3.6, "total": 27.6
  }
}
```

- `createdBy`: nombre en la empresa de quien registró la venta (columna "Usuario" del historial).
- `invoice`: la factura de la venta con su estado (`autorizada`, `rechazada`, `por_enviar`, `por_autorizar`)
  y los mensajes del SRI; `null` si todavía no se facturó. El historial (`GET /api/sales`) ya la trae en cada
  venta, sin una petición por fila.

En la respuesta, `vatPercentageCode` representa el código de IVA guardado en cada detalle. Para las líneas de concepto libre, `productId` y `sku` son `null`, y `productName` contiene la descripción registrada.

Sin cliente: `customerId` y `customerIdentification` son `null` y `customerName` es `"CONSUMIDOR FINAL"`.

### Consultar

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `POST /api/sales` | Registra la venta (arriba) | `201` con `Sale` |
| ✅ | `GET /api/sales` | Historial, de la más reciente a la más antigua. Filtros: `from` y `to` (fechas `AAAA-MM-DD`, en hora de Ecuador), `search` (número, cliente o usuario), `client`, `product`, `minTotal`, `maxTotal`, `invoiceType` (`manual`, `electronic`), `invoiceStatus` (`authorized`, `pending`, `rejected`, `none`), `customerId`, `paymentMethod`. `GET /api/sales/counts` admite los mismos (menos `invoiceStatus`) y devuelve `{ all, authorized, pending, rejected, none }` | `200` con `PageResult<Sale>` |
| ✅ | `GET /api/sales/{id}` | Una venta | `200` con `Sale`, o `404` |
| ✅ | `POST /api/sales/{id}/invoice` | **Emite la factura electrónica** de la venta: XML, firma con el `.p12` de la empresa, envío al SRI y RIDE. Exige sesión | `201` con `Invoice`; `409 INVOICE_ALREADY_ISSUED` si ya tiene una factura autorizada o en proceso |
| ✅ | `GET /api/sales/{id}/invoice` | Estado actual de la factura de la venta, para seguirla mientras el worker la autoriza | `200` con `Invoice`; `404 INVOICE_NOT_FOUND` si no tiene |
| ✅ | `GET /api/sales/{id}/invoice/ride` | Descarga el PDF (RIDE) de la factura. Exige sesión | `200` con `application/pdf` |

**Reintentar una factura rechazada:** el mismo `POST /api/sales/{id}/invoice`. Si la factura de la venta está
`rechazada`, se vuelve a emitir con **secuencial y clave de acceso nuevos** (reusar el rechazado provoca el error 45
del SRI, "secuencial registrado") y con los datos actuales: por ejemplo, tras corregir la cédula del cliente con
`PATCH /api/customers/{id}`. Queda en `por_enviar` y el worker la envía; en `messages` queda constancia del número
que reemplaza.

**Corregir una venta (RF-2.7):** `POST /api/sales/{id}/correct` (solo Administrador) con el mismo cuerpo que `POST /api/sales` más `reason`. En una transacción anula la original y registra la nueva (número nuevo); responde `201` con la nueva. Valen las mismas restricciones que al anular.

**Anular una venta (RF-2.7):** `POST /api/sales/{id}/void` con `{ "reason": "Cliente devolvió el producto" }`.
**Solo el Administrador** (`403 FORBIDDEN` para otros roles). La venta no se borra: queda con `status: "anulada"` y
el motivo, la fecha y quién la anuló se agregan a `observation`. **Devuelve el stock** de cada producto con un
movimiento de inventario de tipo `anulacion`, y deja de contar en el dashboard. Responde `200` con `Sale`.

| Error | Cuándo |
|---|---|
| `409 SALE_HAS_INVOICE` | Tiene una factura autorizada o en proceso en el SRI: se anula con una nota de crédito, no desde aquí. Con factura rechazada o sin factura sí se puede |
| `409 SALE_ALREADY_VOIDED` | Ya estaba anulada |
| `422` | Motivo vacío |

## 9. Cambios que implica en el frontend

1. `Product.id`: de `string` a `number`.
2. `category` (texto libre) pasa a ser `categoryId` (elegir de `GET /api/product-categories`) y `categoryName` (para mostrar).
3. `type`: valores según la decisión pendiente (hoy el frontend usa `simple`, `insumo`, `compuesto`).
4. Campos nuevos: `description`, `appliesVat`, `lowStock`.
5. El formulario de edición no debe cambiar `currentStock`; eso se hace desde Ajustes o Movimientos.
6. En `ProductsService`, reemplazar `simulateRequest(...)` por `HttpClient` contra estas rutas.
7. Login: `AuthService.login` usa Supabase Auth (`signInWithPassword`), luego `GET /api/me/companies` (selector
   si hay varias empresas) y `GET /api/me` para obtener el `User` (mismos campos). `User.tenantId` pasa de
   `string` a `number`. Ver el flujo en la sección 5.
8. Un interceptor HTTP agrega `Authorization: Bearer <access_token>` (y `X-Empresa-Id` si el usuario eligió
   empresa) a toda petición a `/api/...`, y maneja `TOKEN_EXPIRED`, `NO_COMPANY`, `COMPANY_SELECTION_REQUIRED` y
   `COMPANY_ACCESS_DENIED` (sección 5).
9. El `sku` admite máximo 25 caracteres (sección 4).
10. Nueva venta: al escribir la cédula o el RUC, `GET /api/customers/lookup` autocompleta el cliente; si no existe,
    `POST /api/customers` lo crea. El consumidor final debe ser `9999999999999` (13 nueves), no `9999999999`.
11. `SalesService.createSale` envía `customerId` (no el nombre), `items` con `productId` y `quantity` (sin precio)
    y `paymentMethod` con tarjeta separada en `tarjeta_debito` / `tarjeta_credito` (sección 8).

**Estado de estos cambios en el frontend (24/11/2026):** ✅ los puntos 6 a 8 (login, interceptor y productos),
10 y 11, y todas las secciones de este contrato que tienen backend (ventas, facturas y RIDE, clientes, gastos,
categorías de gasto, proveedores, inventario, dashboard y empresa con su configuración y firma). Siguen pendientes
los puntos 2 a 5 (`categoryId`, tipos de producto, campos nuevos y bloqueo de
`currentStock`): los IDs ya son `number` en todo el frontend (09/12/2026). Sin conectar, por falta de backend:
usuarios, auditoría, lectura de correo, agente de IA y recetas y producción. Detalle por módulo en
[`ESTADO.md`](ESTADO.md), sección "Frontend: conexión con la API".

**Pendiente del backend** detectado al conectar la facturación: `Sale` no trae el estado de su factura ni
`createdBy`, no hay `GET` de facturas y una factura rechazada no se puede reintentar (`409`). Lista completa en
`ESTADO.md`, sección 2.G.

## 10. Empresa y configuración de facturación

Cualquier usuario de la empresa puede consultarlas; **solo el Administrador las modifica** (`403 FORBIDDEN`).

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/company` | Datos de la empresa, estado de la firma y configuración de facturación | `200` con `Company` |
| ✅ | `PUT /api/company` | Edita solo los campos enviados: `businessName`, `tradeName`, `economicActivity`, `address`, `email`. **El RUC no se edita** (va dentro de cada clave de acceso) | `200` con `Company` |
| ✅ | `PUT /api/company/billing-settings` | Guarda la configuración del emisor (objeto `BillingSettings` completo) | `200` con `Company` |

Objeto `Company` (mismos nombres que `Tenant` del frontend):

```json
{
  "id": 7, "ruc": "1790010937001", "businessName": "CAFETERÍA DEMO S.A.", "tradeName": "Café Demo",
  "economicActivity": "Venta de café", "address": "Av. Amazonas N12-34, Quito", "email": "demo@iondu.ec",
  "electronicSignature": { "configured": true, "expiresAt": "2027-03-01", "expiresSoon": false, "expired": false },
  "billing": {
    "environment": "pruebas", "establishment": "001", "emissionPoint": "001",
    "requiredToKeepAccounts": false, "rimpe": true, "specialTaxpayer": null
  }
}
```

- `electronicSignature.expiresSoon` es `true` cuando faltan 30 días o menos (alerta de RNF-25).
- `billing` es `null` mientras la empresa no configure su facturación; sin ella no se puede emitir.
- `environment`: `pruebas` (SRI de pruebas, sin validez legal) o `produccion`. `establishment` y `emissionPoint`:
  3 dígitos. `specialTaxpayer`: número de resolución de contribuyente especial, o `null`.

## 11. Gastos, categorías de gasto y proveedores

Cualquier usuario de la empresa puede consultarlos y registrarlos. **Registrar o editar un gasto exige
iniciar sesión** (`403 USER_SESSION_REQUIRED`): el gasto guarda qué usuario lo registró.

### Categorías de gasto

La primera vez que se piden se crean solas las 7 de RF-3.5: Materia prima, Servicios, Transporte,
Empaque, Mantenimiento, Arriendo y Otros gastos operativos (`predefined: true`).

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/expense-categories` | Lista las categorías por nombre (sin paginar) | `200` con `ExpenseCategory[]` |
| ✅ | `POST /api/expense-categories` | Crea una propia: `{ "name", "description"? }`. Nombre repetido (sin importar mayúsculas) → `409 CATEGORY_EXISTS` | `201` con `ExpenseCategory` |

```json
{ "id": 3, "name": "Servicios", "description": null, "predefined": true }
```

### Proveedores

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/suppliers?page=&pageSize=&search=` | Lista paginada; `search` busca en identificación y nombre | `200` con `Page<Supplier>` |
| ✅ | `GET /api/suppliers/lookup?identification=` | Busca por RUC o cédula exactos (para autocompletar) | `200` o `404` |
| ✅ | `GET /api/suppliers/{id}` | Un proveedor | `200` o `404` |
| ✅ | `POST /api/suppliers` | Crea: `identification`, `name`, `phone`?, `email`?, `address`? | `201` con `Supplier` |
| ✅ | `PATCH /api/suppliers/{id}` | Edita solo los campos enviados | `200` con `Supplier` |

```json
{
  "id": 4, "identification": "1790016919001", "name": "Corporación Favorita", "phone": "022345678",
  "email": "compras@favorita.ec", "address": "Quito", "identificationWarning": null
}
```

- `identification`: RUC (13 dígitos) o cédula (10), validados con las reglas del SRI; si no →
  `422 INVALID_IDENTIFICATION`. Repetida en la empresa → `409 SUPPLIER_EXISTS`.
- `identificationWarning`: aviso (no error) para RUC de sociedades cuyo dígito verificador no cuadra.

### Gastos

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/expenses` | Lista paginada, el más reciente primero. Filtros: `from`, `to` (fechas `YYYY-MM-DD` de Ecuador), `categoryId`, `supplierId`, `paymentMethod`, `minTotal`, `maxTotal`, `search` (descripción, proveedor o categoría), `supplier` (nombre del proveedor) | `200` con `Page<Expense>` |
| ✅ | `GET /api/expenses/{id}` | Un gasto | `200` o `404` |
| ✅ | `POST /api/expenses` | Registra un gasto manual | `201` con `Expense` |
| ✅ | `PATCH /api/expenses/{id}` | Edita solo los campos enviados (`supplierId: null` quita el proveedor) | `200` con `Expense` |
| ✅ | `POST /api/expenses/{id}/void` | **Solo Administrador** (RF-3.7). Anula el gasto: `{ "reason": "Registrado dos veces" }`. No se borra: queda `status: "anulado"` con el motivo al final de `description`, y deja de contar en el dashboard. Ya no se puede editar (`409 EXPENSE_VOIDED`); anularlo otra vez → `409 EXPENSE_ALREADY_VOIDED` | `200` con `Expense` |

Cuerpo de `POST /api/expenses`:

```json
{
  "categoryId": 3, "supplierId": 4, "total": 25.50, "ivaAmount": 3.33, "description": "Pago de internet",
  "paymentMethod": "transferencia", "date": "2026-11-20T10:30:00-05:00", "receiptNumber": "001-001-000000123"
}
```

- Obligatorios: `categoryId`, `total` (mayor a 0), `description`, `paymentMethod`
  (`efectivo`, `tarjeta_debito`, `tarjeta_credito`, `transferencia`, `cheque`).
- `date` es opcional: sin ella se usa la hora actual; sin zona horaria se toma como hora de Ecuador.
- `ivaAmount` es opcional (por defecto 0): la parte de `total` que es IVA. `total` es lo pagado, **con** IVA,
  y es lo que cuenta en el dashboard. `ivaAmount` mayor que `total` → `422`, también al editar.
- Categoría o proveedor que no son de la empresa → `422 CATEGORY_NOT_FOUND` / `422 SUPPLIER_NOT_FOUND`.

**Compra que suma inventario (RF-4.4).** Por ejemplo, "Compré 5 frascos por $12,50": el mismo
`POST /api/expenses` acepta `items` opcionales y, **en una sola operación**, registra el gasto y suma el stock:

```json
{
  "categoryId": 4, "supplierId": 2, "total": 12.50, "description": "Compra de 5 frascos",
  "paymentMethod": "efectivo",
  "items": [ { "productId": 9, "quantity": 5, "unitCost": 2.50 } ]
}
```

- Cada línea deja en el historial de inventario un movimiento de tipo `compra`, con el motivo
  `"Compra (gasto #<id>)"`. `unitCost` es opcional: si viene, actualiza el costo del producto (y con eso el
  valor del inventario del dashboard).
- Producto que no es de la empresa → `422 PRODUCT_NOT_FOUND`; producto repetido → `422 DUPLICATE_PRODUCT`.
  Si algo falla no se guarda nada: ni el gasto ni el stock.
- **Anular** un gasto de compra (`POST /api/expenses/{id}/void`) también **retira** del stock lo que había sumado
  (movimiento `anulacion`). Si parte ya salió del inventario → `409 INSUFFICIENT_STOCK` y el gasto no se anula:
  se corrige con una salida o un ajuste.

Objeto `Expense`:

```json
{
  "id": 12, "date": "2026-11-20T10:30:00-05:00", "categoryId": 3, "categoryName": "Servicios",
  "supplierId": 4, "supplierName": "Corporación Favorita", "supplierIdentification": "1790016919001",
  "total": 25.5, "ivaAmount": 3.33, "description": "Pago de internet", "paymentMethod": "transferencia",
  "receiptNumber": "001-001-000000123", "status": "confirmado", "source": "manual"
}
```

- `source`: `manual` o `correo` (cuando lo lea el worker desde una factura recibida, RF-3.2).
- `ivaAmount`: IVA incluido en el total (columna `gasto.iva`; los gastos anteriores quedan en 0).

## 12. Inventario: historial, entradas, salidas y ajustes

El stock de un producto **solo cambia junto con un movimiento** (ventas, entradas, salidas y ajustes), así el
historial siempre cuadra con el stock (DECISIONES 2.15). Registrar un movimiento **exige iniciar sesión**
(`403 USER_SESSION_REQUIRED`) porque guarda quién lo hizo.

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/inventory/movements` | Historial paginado, el más reciente primero. Filtros: `search` (producto o motivo), `productId`, `type` (`entrada`, `salida`, `ajuste`, `venta`, `compra`, `anulacion`), `from`, `to` (fechas de Ecuador) | `200` con `Page<InventoryMovement>` |
| ✅ | `GET /api/inventory/movements/{id}` | Un movimiento | `200` o `404` |
| ✅ | `POST /api/inventory/movements` | Entrada o salida manual (RF-4.3): `{ "productId", "type": "entrada" \| "salida", "quantity" (> 0), "reason" }` | `201` con `InventoryMovement` |
| ✅ | `POST /api/inventory/adjustments` | **Solo Administrador** (RF-4.8). Ajuste al conteo físico: `{ "productId", "newStock" (≥ 0), "reason" }`. Se envía el stock real, no la diferencia | `201` con `StockAdjustment` |

Errores: producto que no es de la empresa → `422 PRODUCT_NOT_FOUND`; salida mayor al stock →
`409 INSUFFICIENT_STOCK`; ajuste al mismo stock que ya tiene → `422 NO_STOCK_CHANGE`; motivo vacío → `422`.

Objeto `InventoryMovement` (igual que el modelo del frontend):

```json
{
  "id": 31, "productId": 5, "productName": "Café molido 250 g", "unit": "UNIDAD", "type": "salida",
  "quantity": -2.5, "resultingStock": 12.5, "reason": "Merma", "date": "2026-11-20T10:30:00-05:00",
  "createdBy": "Ana Torres"
}
```

- `quantity` lleva signo: **positiva si entra** al inventario, **negativa si sale** (ventas, salidas y ajustes a la baja).
- `compra`: stock que entra con un gasto de compra (positivo).
- `anulacion`: deshace una venta (devuelve stock, positivo) o un gasto de compra (lo retira, negativo).
- `resultingStock`: stock del producto justo después de ese movimiento.
- Para la pantalla de ajustes: `GET /api/inventory/movements?type=ajuste`.

Objeto `StockAdjustment` (respuesta del ajuste):

```json
{
  "id": 32, "productId": 5, "productName": "Café molido 250 g", "previousStock": 10, "newStock": 7,
  "quantityDelta": -3, "reason": "Conteo de fin de mes", "date": "2026-11-20T18:00:00-05:00",
  "createdBy": "Ana Torres"
}
```

- Las alertas de stock bajo (RF-4.6) ya existen: `GET /api/products?lowStock=true` (sección 4).

## 13. Dashboard financiero

**Solo el Administrador** (RF-5.5): cualquier otro rol recibe `403 FORBIDDEN`. Los indicadores se calculan **en vivo**
en cada consulta, así reflejan al instante cada venta, gasto o movimiento (RF-5.4).

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/dashboard?from=&to=` | Indicadores del período (fechas `YYYY-MM-DD` de Ecuador). Sin fechas: el mes en curso hasta hoy. Máximo 366 días; `from` posterior a `to` → `422` | `200` con `DashboardSummary` |

Para RF-5.3 el frontend calcula el rango: hoy (`from = to = hoy`), semana, mes o personalizado.

```json
{
  "from": "2026-11-01", "to": "2026-11-20",
  "income": 2240.8, "expenses": 910, "profit": 1330.8,
  "salesCount": 125, "expensesCount": 9, "averageTicket": 17.93,
  "topProducts": [ { "productId": 1, "name": "Café en grano 500 g", "unitsSold": 98, "revenue": 833 } ],
  "dailySeries": [ { "date": "2026-11-01", "income": 74.5, "expenses": 0 } ],
  "expensesByCategory": [ { "categoryId": 6, "name": "Arriendo", "total": 450 } ],
  "inventory": {
    "activeProducts": 7, "lowStockCount": 2, "inventoryValue": 691.5,
    "lowStockProducts": [ { "productId": 5, "name": "Agua sin gas 500 ml", "unit": "UNIDAD", "currentStock": 6, "minStock": 12 } ]
  }
}
```

- `income`: total de las ventas **completadas** del período, **con IVA** (lo que entró a caja). Las anuladas no cuentan.
- `expenses`: gastos **confirmados**. `profit` = `income − expenses` (utilidad estimada, RF-5.2).
- `topProducts`: los 5 productos con más ingreso; `revenue` es el subtotal **sin IVA** de sus líneas.
- `dailySeries`: **un punto por cada día** del período, también los días en 0, listo para el gráfico.
- `inventory` es el estado **actual** (no depende del período): productos activos, cuántos tienen stock bajo,
  valor del inventario (stock × costo) y los 10 más críticos.
- Mismos nombres que `DashboardSummary` del frontend, más `expenses`, `expensesCount`, `expensesByCategory`,
  `inventory` y `dailySeries[].expenses`. Los ids pasan de `string` a `number`.

## 14. Auditoría

Solo el Administrador la consulta. **La escribe el backend** al terminar bien cada acción: el frontend no puede
crear, editar ni borrar registros (la tabla `auditoria` es de solo inserción, `DECISIONES.md` 2.31).

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `GET /api/audit` | Registros de la empresa, del más reciente al más antiguo. Filtros: `module`, `userId`, `from`, `to` (días en hora de Ecuador), `page`, `pageSize` (máx. 100) | `200` con `Page<AuditEntry>` |

Objeto `AuditEntry`:

```json
{
  "id": 164,
  "timestamp": "2026-11-26T00:41:10-05:00",
  "userId": "22222222-2222-2222-2222-222222222222",
  "userName": "Operador Demo",
  "module": "inventario",
  "action": "Registró entrada de inventario",
  "description": "Azúcar 1 kg: 3 UNIDAD. Stock resultante: 7.0000.",
  "entity": "movimiento_inventario",
  "entityId": "418"
}
```

`module` es uno de `auth`, `ventas`, `facturacion`, `gastos`, `inventario`, `ia`, `configuracion`, `usuarios`.
`userName` es el nombre del usuario en la empresa (o su correo); `userId` es `null` si la cuenta ya no existe.

**Qué se registra:** ventas (registrar, anular) y clientes (registrar, editar); emisión de facturas; gastos
(registrar, editar, anular) y proveedores; productos (crear, editar), entradas, salidas y ajustes de inventario;
datos de la empresa, configuración de facturación y firma electrónica; usuarios (crear, editar, restablecer
contraseña). Nunca se guardan contraseñas ni el contenido del `.p12`.

## 15. Agente de IA

Cualquier usuario de la empresa lo usa. **El modelo solo propone**: el backend valida su respuesta, guarda la
propuesta y la ejecuta únicamente cuando alguien la confirma (`DECISIONES.md` 2.32). Entiende **texto**, **fotos**
(facturas, tickets y guías) y **mensajes de voz**, y propone **gastos** y **movimientos de inventario** (entrada,
salida y ajuste por conteo, este último solo del Administrador); los límites de tokens llegan en la siguiente etapa.

| Estado | Método y ruta | Qué hace | Respuesta |
|---|---|---|---|
| ✅ | `POST /api/ai/messages` | Cuerpo `{ "text" }` (máx. 2000 caracteres). Interpreta el mensaje | `200` con `AiReply` |
| ✅ | `POST /api/ai/images` | `multipart/form-data`: `image` (JPG, PNG o WEBP, máx. 8 MB) y `text` opcional (máx. 500, indicación que acompaña la foto). La foto se reduce a 1280 px y se procesa en memoria: **no se guarda** | `200` con `AiReply` |
| ✅ | `POST /api/ai/audio` | `multipart/form-data`: `audio` (WebM/Opus, Ogg, MP4/M4A, WAV o MP3; máx. 5 MB). Se transcribe en español y sigue igual que un texto; la respuesta trae además `transcript` (lo que se entendió). El audio **no se guarda** | `200` con `AiReply` |
| ✅ | `POST /api/ai/actions/{id}/confirm` | Ejecuta la propuesta. Cuerpo opcional con correcciones: gasto (`total`, `ivaAmount`, `categoryId`, `description`, `paymentMethod`, `date`) o inventario (`quantity`: cantidad, o stock contado en un ajuste), cambio de gasto (los mismos campos que un gasto) o producto (`name`, `salePrice`, `cost`, `minStock`, `categoryId`, `quantity` = stock inicial) | `200` con `{ "actionId", "status": "confirmado" \| "corregido", "expenseId", "movementId", "productId" }` |
| ✅ | `POST /api/ai/actions/{id}/cancel` | Descarta la propuesta | `204` |
| ✅ | `GET /api/ai/actions` | Historial de la empresa (RF-6.13), del más reciente al más antiguo; `page`, `pageSize` | `200` con `Page<AiAction>` |

Objeto `AiReply` (con propuesta; sin propuesta, `actionId` y `proposal` son `null` y `reply` explica o pregunta):

```json
{
  "actionId": 12,
  "reply": "Te propongo registrar: Gasto de $45.50 en «Servicios»; descripción: Pago de luz; pago: transferencia.",
  "proposal": {
    "type": "expense",
    "summary": "Gasto de $45.50 en «Servicios»; …",
    "expense": {
      "total": 45.5, "ivaAmount": 0, "categoryId": 2, "categoryName": "Servicios",
      "description": "Pago de luz", "supplierName": "Empresa Eléctrica",
      "paymentMethod": "transferencia", "date": "2026-11-25"
    }
  }
}
```

**Modificar un gasto (RF-6.5):** `proposal.type = "expense_change"` con `proposal.expenseChange` (`expenseId`, `total`, `categoryId`, `categoryName`, `description`, `paymentMethod`, `date` y `changes`: lista de `{ field, before, after }`). Solo cambia lo que el mensaje respalda; al agente se le muestran los 20 gastos más recientes sin anular. No aplica a fotos.

**Crear o actualizar un producto (RF-4.5 y RF-6.6):** `proposal.type = "product"` con `proposal.product` (`productId`, `null` si se creará; `name`, `categoryId`, `categoryName`, `unit`, `salePrice`, `cost`, `minStock`, `initialStock`, `changes`). Los precios y cantidades que no estén escritos en el mensaje quedan en 0. Al crear, el código interno se asigna como `IA-0001`, `IA-0002`… y se necesita al menos una categoría de producto. Las existencias de un producto que ya existe se cambian con un movimiento de inventario.

Compra (RF-6.8): si un texto o audio habla de un gasto y de las unidades compradas de un producto del catálogo
("Compré 5 unidades de café por $12,50"), la propuesta de gasto trae además `expense.purchase`
(`productId`, `productName`, `quantity`, `unit`, `currentStock`, `resultingStock`). Al confirmar, el gasto y la
entrada se guardan en la misma transacción (RF-4.4); `quantity` permite corregir las unidades. Sin producto o
cantidad claros, `purchase` es `null`. Las fotos no la proponen.

Propuesta de inventario (`proposal.type = "inventory"`):

```json
{
  "type": "inventory",
  "summary": "Entrada de 20 UNIDAD de Croissant (stock: 160 → 180). Motivo: llegó pedido.",
  "inventory": {
    "productId": 3, "productName": "Croissant", "type": "entrada", "quantity": 20, "unit": "UNIDAD",
    "currentStock": 160, "resultingStock": 180, "reason": "llegó pedido"
  }
}
```

`AiAction` (historial): `id`, `timestamp`, `userName`, `instruction`, `reply`, `proposal`, `status`
(`pendiente`, `confirmado`, `corregido`, `cancelado`, `sin_propuesta`), `expenseId`, `movementId` e `inputType`
(`texto`, `imagen` o `voz`; en una foto, `instruction` es `[Imagen]` más la indicación, si la hubo; en un audio,
`[Voz]` más la transcripción).

| HTTP | `code` | Cuándo |
|---|---|---|
| 503 | `AI_NOT_CONFIGURED` | Falta `LLM_BASE_URL` en el servidor |
| 503 | `AI_VISION_NOT_CONFIGURED` | Se envió una foto y falta `LLM_VISION_MODEL` |
| 422 | `INVALID_IMAGE` | El archivo no es una foto JPG, PNG o WEBP válida |
| 422 | `IMAGE_TOO_LARGE` | La foto pesa más de 8 MB |
| 503 | `AI_VOICE_NOT_CONFIGURED` | Se envió un audio y falta `STT_BASE_URL` |
| 422 | `INVALID_AUDIO` | El archivo no es un audio válido (o es demasiado corto) |
| 422 | `AUDIO_TOO_LARGE` | El audio pesa más de 5 MB |
| 503 | `AI_UNAVAILABLE` | El modelo no respondió o respondió con un formato inválido |
| 404 | `AI_ACTION_NOT_FOUND` | La propuesta no existe o es de otra empresa |
| 409 | `AI_ACTION_RESOLVED` | La propuesta ya fue confirmada o cancelada |
| 403 | `ADMIN_REQUIRED` | Un Operativo intenta confirmar un ajuste por conteo |

