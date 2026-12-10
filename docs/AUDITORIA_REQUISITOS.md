# IONDU · Requisitos frente al código

> Revisión del 10 de diciembre de 2026 de [`REQUISITOS.md`](REQUISITOS.md): 50 funcionales y 25 no
> funcionales. Es una revisión de código y de las pruebas existentes, no una prueba de cada requisito en el
> navegador. Lo que no aparece en las tablas de abajo no mostró faltantes en esta revisión.

## 1. Faltan o están a medias (código)

| Requisito | Prio. | Estado | Qué falta |
|---|---|---|---|
| RF-2.4 Venta manual | P0 | A medias | La pantalla solo vende productos del catálogo: no permite un concepto libre ni elegir la fecha. El backend sí acepta concepto libre; la fecha no. |
| RF-4.5 Alta de inventario con IA | P0 | A medias | El agente solo mueve stock de productos que ya existen: no crea productos. |
| RF-6.6 Inventario desde el agente | P0 | A medias | Entradas, salidas y ajustes sí; crear productos y actualizar sus datos no. |
| RF-6.5 Gastos desde el agente | P0 | A medias | Crea y deja corregir antes de guardar; no modifica un gasto ya registrado. |
| RF-6.8 Cambios en varios módulos | P0 | Falta | Cada mensaje produce un gasto **o** un movimiento, nunca los dos. "Compré 5 frascos por $12,50" no actualiza ambos. |
| RF-2.6 Historial de ventas | P1 | A medias | Hay estado de factura y búsqueda de texto; faltan filtros de fecha, cliente, producto, monto y tipo. La API ya filtra por fecha, cliente y método de pago. |
| RF-3.6 Historial de gastos | P0 | A medias | Solo búsqueda de texto; faltan filtros de fecha, categoría, proveedor y monto. |
| RF-2.7 Editar o anular ventas | P1 | A medias | Se anula; no se edita. |
| RNF-11 Auditoría | — | A medias | `PUT /api/company/billing-config` cambia la facturación sin dejar registro. El frontend usa `billing-settings`, que sí lo deja. |

## 2. Faltan (operación y legal)

| Requisito | Estado |
|---|---|
| RNF-01, 02 y 04 Rendimiento y 100 usuarios | Sin pruebas de carga ni mediciones. |
| RNF-03 Disponibilidad | Sin monitor externo (depende del despliegue). |
| RNF-07 Copias de seguridad diarias | No hay tarea ni instrucciones en `DESPLIEGUE.md`. |
| RNF-20 Protección de datos personales | No hay política de privacidad ni aviso de tratamiento en la aplicación. |

## 3. Dependen del cliente o del despliegue

- RNF-17, 18 y 19 (SRI y firma): requieren el `.p12` y el RUC habilitado.
- RNF-05 (HTTPS) y 16 (Docker en el VPS): requieren el VPS y el dominio.

## 4. El documento de requisitos quedó atrás

- Restricción "Autenticación" y RNF-06 piden Supabase Auth; el inicio de sesión es propio (`DECISIONES.md` 2.3).
- Restricción "IA: API externa (OpenAI)": en local se usa Ollama.

## 5. Orden propuesto

1. RF-6.8 (con RF-4.4 por el agente): es el diferencial del producto.
2. Filtros de los dos historiales (RF-2.6 y 3.6): la API de ventas ya tiene parte.
3. Concepto libre en Nueva venta (RF-2.4).
4. Quitar o auditar `billing-config` (RNF-11).
5. Respaldos (RNF-07) y aviso de privacidad (RNF-20), antes de producción.
6. Crear productos desde el agente (RF-4.5 y 6.6).
