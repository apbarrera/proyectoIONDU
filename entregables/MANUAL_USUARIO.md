# IONDU · Manual de usuario

**IONDU conecta tu operación para el control financiero.** Con esta aplicación registras tus ventas (y emites la
factura electrónica del SRI), tus gastos y tu inventario, ves cómo va tu negocio y cuentas con un asistente de
inteligencia artificial que te ayuda a registrar cosas más rápido.

Funciona en computadora y en celular, y se puede instalar como una app.

## Índice
1. [Quién ve qué: los dos roles](#1-quién-ve-qué-los-dos-roles)
2. [Entrar y salir](#2-entrar-y-salir)
3. [Cómo moverte por la app](#3-cómo-moverte-por-la-app)
4. [Ventas y facturas](#4-ventas-y-facturas)
5. [Gastos](#5-gastos)
6. [Inventario](#6-inventario)
7. [Agente IA](#7-agente-ia)
8. [Dashboard (solo Administrador)](#8-dashboard-solo-administrador)
9. [Recomendaciones (solo Administrador)](#9-recomendaciones-solo-administrador)
10. [Configuración](#10-configuración)
11. [Auditoría (solo Administrador)](#11-auditoría-solo-administrador)
12. [Preguntas frecuentes](#12-preguntas-frecuentes)

---

## 1. Quién ve qué: los dos roles

| | **Administrador** (dueño/a del negocio) | **Usuario operativo** (quien trabaja a diario) |
|---|---|---|
| Registrar ventas, clientes y facturas | ✅ | ✅ |
| **Anular o corregir** una venta, y **anular** un gasto | ✅ | ❌ |
| Registrar gastos, proveedores y facturas recibidas | ✅ | ✅ |
| Productos, movimientos y alertas de inventario | ✅ | ✅ |
| **Ajustes** de stock | ✅ | ❌ |
| Agente IA | ✅ | ✅ |
| Dashboard financiero | ✅ | ❌ |
| Recomendaciones | ✅ | ❌ |
| Usuarios y correo de facturas | ✅ | ❌ |
| Auditoría | ✅ | ❌ |
| Datos de la empresa, preferencias | ✅ | ✅ (los datos de la empresa, solo para consulta) |

Lo que tu rol no puede usar no aparece en el menú.

---

## 2. Entrar y salir

**Entrar:** escribe tu **correo** y tu **contraseña** y pulsa *Iniciar sesión*.
- Si tu administrador te creó una **contraseña temporal**, entra con ella y cámbiala enseguida en
  *Configuración → Preferencias → Seguridad*.
- Si perteneces a **más de una empresa**, la app te pedirá elegir cuál usar al iniciar sesión. Para cambiar de
  empresa, cierra sesión y vuelve a entrar.

**¿Olvidaste tu contraseña?** Pulsa *¿Olvidaste tu contraseña?* en la pantalla de entrada, escribe tu correo y sigue el
enlace que te llega. Si no llega nada, pide a tu administrador que te cree una contraseña temporal.

**Salir:** abre el menú de tu usuario (arriba a la derecha; también tiene *Preferencias* y el *Aviso de privacidad*)
y elige *Cerrar sesión*. Al salir, la app borra los datos
guardados en ese equipo. **Hazlo siempre si usas una computadora compartida.**

---

## 3. Cómo moverte por la app

- **Menú lateral (izquierda):** las secciones del negocio. Se abre un grupo a la vez, el de la página donde estás.
  Puedes **contraerlo** a solo íconos con el botón de la parte superior y **ensanchar** su borde arrastrándolo.
- **En el celular:** el menú está detrás del botón ☰ (arriba a la izquierda). Se cierra al tocar fuera o al elegir una opción.
- **Cabecera:** el botón de **tema** (claro u oscuro; por defecto sigue a tu dispositivo) y el menú de tu **usuario**.
- **Botón flotante azul (esquina inferior derecha):** abre un **chat rápido con el Agente IA** desde cualquier pantalla.
- **Tablas:** casi todas tienen un buscador arriba, filtros y paginación. Pulsa una fila para ver su detalle. En el
  celular las tablas se muestran como tarjetas.
- **Avisos:** los mensajes de "guardado" o de error aparecen en un recuadro temporal en pantalla.

---

## 4. Ventas y facturas

En IONDU **vender y facturar es una sola acción**: cada venta puede emitir su factura electrónica.

### 4.1 Registrar una venta
Menú **Ventas → Nueva venta**.

1. **Busca el producto** (por nombre o código) y pulsa sobre él para agregarlo al carrito. Debajo de cada producto
   ves cuántas unidades *quedan*. Un producto sin stock no se puede vender.
2. Ajusta la **cantidad** con − y + y quita una línea con la ✕. Los precios ya incluyen IVA cuando así lo indica la lista.
3. ¿Vendes algo que no está en el catálogo? Abre **"Vender algo que no está en el catálogo"** y escribe el concepto,
   el precio y el IVA.
4. En **Resumen de venta** elige el **método de pago** (efectivo, tarjeta de débito, tarjeta de crédito o transferencia).
   La *fecha* es opcional: vacía significa *ahora*. Puedes dejar una *observación*.
5. Decide la **factura**:
   - **Emitir factura electrónica** (activado por defecto): se envía al SRI automáticamente al confirmar.
     - **Consumidor final:** para ventas pequeñas sin datos del cliente.
     - **Con datos:** escribe la cédula o RUC (se valida), el nombre y, si quieres, el correo donde enviar la factura.
   - Apaga el interruptor si **no** vas a facturar esa venta.
6. Mira el **total** en la barra inferior y pulsa **Cobrar** (o *Confirmar venta y emitir factura*).

La venta descuenta el stock automáticamente. Si falta stock de algún producto, no se guarda nada y la app te dice cuál.

### 4.2 Ver y gestionar tus ventas
Menú **Ventas → Historial de ventas**. Verás el **N°** de venta (empieza en 1 para tu empresa), la fecha, el cliente, el
total, el método de pago, quién la registró y el **estado de la factura**:

| Estado | Qué significa |
|---|---|
| **Autorizada** | El SRI aceptó la factura. Ya puedes ver o descargar el PDF. |
| **En proceso** | Se está enviando o esperando respuesta del SRI. Suele resolverse sola en minutos. |
| **Rechazada** | El SRI la devolvió (por ejemplo, un RUC o cédula incorrectos). Abre la venta, corrige el dato y **reintenta**. |
| **Sin factura** | La venta se registró sin factura electrónica. Desde su detalle puedes **emitirla** si hace falta. |
| **Anulada** | La venta se anuló. |

Pulsa una fila para abrir el **detalle**. Ahí puedes, según el caso: **descargar el RIDE (PDF)** de la factura,
**emitir** o **reintentar** la factura y, solo si eres **Administrador** y la venta no tiene factura autorizada,
**anular** la venta (te pide el motivo) o **corregirla**. Usa los **filtros** de la parte
superior para buscar por fecha, cliente o estado.

> ⚠️ Anular o corregir una venta **devuelve el stock** y queda registrado en la auditoría. **Solo se puede si la
> venta no tiene factura, o si su factura fue rechazada.** Una venta con factura **autorizada o en proceso** ya no se
> anula desde IONDU: ante el SRI eso se hace con una **nota de crédito**, que la aplicación todavía no emite.
> Consúltalo con tu contador.

### 4.3 Clientes
Menú **Ventas → Clientes**. Guarda los datos de quienes te compran con factura para no volver a escribirlos: tipo y
número de identificación, nombre o razón social, dirección, teléfono y correo. Pulsa **Nuevo cliente** para agregarlo.

---

## 5. Gastos

### 5.1 Registrar un gasto
Menú **Gastos → Registrar gasto**.

1. **Fecha** y **categoría** (por ejemplo, transporte, empaque, servicios).
2. **Proveedor** (opcional): escribe su **RUC o cédula** (la app lo valida) y su nombre. Si es la primera vez, se
   registra como proveedor nuevo.
3. **Total (con IVA)**, **método de pago** (efectivo, tarjeta, transferencia o cheque), **descripción** y, si la
   tienes, el **N.º de comprobante** (formato `001-001-000000123`).
4. Pulsa **Guardar gasto**.

**¿La compra era mercadería para vender?** Activa **"Esta compra suma al inventario"**, agrega los **productos
comprados** con su costo unitario y la app registra el gasto **y** aumenta el stock en una sola operación.

### 5.2 Ver, editar y anular
Menú **Gastos → Historial de gastos**. La primera columna es el **ID** del gasto. Filtra por fechas, categoría,
proveedor y monto. Abre una fila para ver su detalle y **editarlo**; **anularlo** (con motivo) es solo del Administrador. Un gasto anulado no
se borra: queda marcado como *Anulado*.

### 5.3 Facturas recibidas (desde el correo)
Menú **Gastos → Facturas recibidas**. Si tu Administrador conectó el correo de facturas, IONDU lee ese buzón y deja
aquí las **facturas de tus proveedores** como borradores. **Nada se registra solo**: para cada una pulsa **Revisar**,
completa la categoría y el método de pago, y **Confirmar gasto**; o **Descartar** si no corresponde.

### 5.4 Proveedores
Menú **Gastos → Proveedores**: consulta y actualiza los datos de tus proveedores.

---

## 6. Inventario

### 6.1 Productos
Menú **Inventario → Productos**. Filtra por **Todos / Para venta / Insumos / Venta e insumo**.

Pulsa **+ Nuevo producto**. Basta con el **nombre**, el **precio de venta** y la **categoría** (puedes crear una
categoría nueva ahí mismo). El **código se genera solo**. En *Más datos* puedes agregar código (SKU), costo, stock
mínimo, unidad, tipo (producto para venta o insumo) y descripción. Un producto *inactivo* no se puede vender.

> El **stock no se edita** en la ficha del producto: cambia con las ventas, las compras y los movimientos o ajustes
> (así queda siempre el historial de qué pasó).

### 6.2 Movimientos
Menú **Inventario → Movimientos**. Aquí ves el historial de **entradas, salidas, ajustes y ventas**, con el stock
que quedó después de cada uno. Para registrar uno a mano: elige el **producto**, el **tipo** (entrada o salida), la
**cantidad** y el **motivo** (por ejemplo, "compra a proveedor", "merma" o "consumo interno").

### 6.3 Ajustes (solo Administrador)
Menú **Inventario → Ajustes**. Sirve para **corregir el stock después de un conteo físico**. Eliges el producto,
escribes la **nueva cantidad** (el stock contado, no la diferencia) y el **motivo**. La app te muestra la diferencia y
guarda el ajuste en el historial.

### 6.4 Alertas de stock
Menú **Inventario → Alertas de stock**. Lista los productos **por debajo del mínimo, agotados o próximos a agotarse**,
con un enlace para ir al producto. En el Dashboard también aparece un resumen.

---

## 7. Agente IA

Es un asistente al que le **escribes, le mandas una foto o le grabas un mensaje de voz** para registrar cosas más rápido.
Menú **Agente IA**, o el **botón azul flotante** desde cualquier pantalla.

### Qué puede hacer
- **Registrar gastos y compras:** *"Gasté $25 en fundas"*.
- **Corregir un gasto ya registrado:** *"El último gasto fue de $30"*.
- **Mover inventario:** *"Llegaron 10 cajas de café"*, *"Se dañó 1 café"*.
- **Crear o actualizar productos:** *"Crea el producto té verde a $2"*.
- **Leer fotos** de facturas, tickets o guías (botón de la **cámara**).
- **Escuchar mensajes de voz** (botón del **micrófono**).

### Lo que nunca hace
- **No registra ventas ni ingresos.** Las ventas se hacen solo desde *Nueva venta* y la facturación electrónica.
- **No borra ni anula nada.**
- **No guarda nada sin tu confirmación.**

### Cómo funciona: siempre te pide confirmar
Cuando entiende lo que pediste, te muestra una **Propuesta de la IA** con los datos (categoría, monto, nombre,
precio…). Tú decides:

| Botón | Qué hace |
|---|---|
| **Confirmar** | Guarda el registro tal como está. |
| **Corregir** | Te deja cambiar los datos antes de guardar. |
| **Cancelar** | No guarda nada. |

Revisa siempre los datos antes de confirmar: la IA puede equivocarse, sobre todo con fotos borrosas o audios con ruido.

### Historial y consumo
- **Historial del agente:** todas las conversaciones y su resultado.
- **Configuración → Configuración IA:** muestra qué puede y qué no puede hacer el agente, y cuánto **consumo del límite
  mensual** llevas. Si llegas al límite, el agente se detiene hasta el mes siguiente o hasta que tu Administrador lo amplíe.
- Si el agente dice que **no está disponible**, tu administrador aún no lo ha configurado o el servicio de IA está
  caído; el resto de la app funciona igual.

---

## 8. Dashboard (solo Administrador)

Es la primera pantalla del Administrador. Resume cómo va tu negocio en el **período** que elijas arriba a la
derecha: *Hoy, Últimos 7 días, Este mes, Mes anterior* o *Personalizado*.

- **Ingresos, Gastos, Utilidad, Ventas y Ticket promedio:** cinco cifras clave. La **utilidad** es ingresos menos gastos;
  si sale negativa, lo ves señalado.
- **Ingresos por día:** gráfico de barras. Pasa el cursor (o toca) sobre una barra para ver el monto de ese día.
- **Productos de mayor rotación:** los que más vendiste, con una barra que los compara.
- **Productos con stock bajo:** enlaza a las alertas.
- **Gastos por categoría:** en qué se va tu dinero, con su proporción.

---

## 9. Recomendaciones (solo Administrador)

Menú **Recomendaciones**. Son sugerencias basadas en tus ventas, gastos e inventario. **No modifican nada
automáticamente.**
- **Alertas automáticas:** avisos por reglas (por ejemplo, stock bajo).
- **Análisis con IA:** un resumen que se genera **cuando tú lo pides**, e indica qué datos usó.

---

## 10. Configuración

| Opción | Quién | Para qué |
|---|---|---|
| **Empresa** | Todos (editar: Administrador) | Razón social, nombre comercial, dirección, correo. El **RUC no se cambia**. También la **configuración de facturación** (ambiente *Pruebas* o *Producción*, establecimiento, punto de emisión, contribuyente especial) y la **firma electrónica** (archivo `.p12` y su contraseña, que se guarda cifrada). |
| **Usuarios** | Administrador | Invitar personas (nombre, correo y rol), cambiar roles y desactivarlas. A quien invitas le llega un correo, o una contraseña temporal si el correo no está configurado. |
| **Correo de facturas** | Administrador | Conectar el buzón (servidor IMAP, puerto, seguridad, usuario, clave y carpeta) del que IONDU lee las facturas de tus proveedores. |
| **Configuración IA** | Todos | Qué puede hacer el agente y el consumo de tokens del mes. |
| **Preferencias** | Todos | **Apariencia** (tema claro, oscuro o el del sistema) y **Seguridad** (cambiar tu contraseña). |

> ⚠️ **Ambiente Pruebas vs. Producción:** mientras la empresa esté en *Pruebas*, las facturas **no tienen validez
> legal**. Pasa a *Producción* solo cuando tu contador lo confirme y la firma electrónica real esté cargada.

---

## 11. Auditoría (solo Administrador)

Menú **Auditoría**. Registra **quién hizo qué y cuándo** (ventas, anulaciones, cambios de usuarios, etc.). Sirve para
revisar movimientos sospechosos o aclarar un error.

---

## 12. Preguntas frecuentes

**¿Por qué no veo el Dashboard?** Es exclusivo del Administrador. Si necesitas verlo, pídele acceso a tu administrador.

**Registré un producto pero no puedo venderlo.** Revisa que esté *activo*, que sea de tipo *para venta* (o *venta e
insumo*) y que tenga stock.

**La factura quedó "En proceso" mucho rato.** Puede ser que el SRI esté lento. Espera unos minutos; el sistema reintenta
solo. Si pasa a *Rechazada*, abre la venta, corrige el dato indicado y reintenta.

**Me equivoqué en un gasto.** Ábrelo desde *Historial de gastos* y edítalo, o anúlalo con su motivo y regístralo de nuevo.

**La IA entendió mal.** Pulsa **Corregir** y cambia los datos, o **Cancelar**. No se guarda nada hasta que confirmes.

**El stock no coincide con lo que tengo.** Haz un **ajuste** (el Administrador) con el conteo físico, o registra el
movimiento que falta (entrada o salida) con su motivo.

**Cerré la ventana sin guardar.** Lo no confirmado no se guarda. Vuelve a registrarlo.

**Trabajo en una computadora compartida.** Cierra siempre la sesión al terminar: la app borra los datos de ese equipo.

**¿A quién pido ayuda?** A tu Administrador. Si él no lo resuelve, revisa el *manual técnico* (sección 7) o contacta
a quien instaló el sistema.
