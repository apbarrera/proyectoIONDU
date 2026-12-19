# Entregables al cliente

Documentación final de IONDU, pensada para quien recibe y opera el sistema. Cada manual está en Markdown (para
leerlo en GitHub o en el editor) y en **PDF** (carpeta [`pdf/`](pdf/)) para imprimir o compartir.

| Manual | Para quién | Qué contiene | PDF |
|---|---|---|---|
| [Manual de usuario](MANUAL_USUARIO.md) | Administrador y Usuario operativo | Cómo usar cada pantalla: ventas y facturas, gastos, inventario, Agente IA, dashboard y configuración | [PDF](pdf/MANUAL_USUARIO.pdf) |
| [Manual de despliegue](MANUAL_DESPLIEGUE.md) | Quien administra el servidor | Instalar en un VPS con Coolify y Supabase, cambiar la IA, el correo, el almacenamiento y la base, checklist de entrega | [PDF](pdf/MANUAL_DESPLIEGUE.pdf) |
| [Manual técnico](MANUAL_TECNICO.md) | Quien mantiene o amplía el código | Arquitectura, capas, seguridad, pruebas, cómo agregar módulos y operación del sistema | [PDF](pdf/MANUAL_TECNICO.pdf) |
| [Video de demostración](IONDU_demo.mp4) | Cualquiera | Recorrido de 53 s: venta, factura (SRI simulado), gastos con IA, inventario y dashboard. Sin voz | — |


**Por dónde empezar:** el Administrador, por el manual de usuario; quien instala el sistema, por el de despliegue
(y su checklist de entrega); quien programa, por el técnico.


## Documentación del proyecto
| Archivo | Qué es |
|---|---|
| [Proyecto Final Ing. Software I](Proyecto%20Final%20Ing.%20Software%20I.docx) | Documento del proyecto final |
| [Taller de Riesgos](Taller%20de%20Riesgos.xlsx) | Análisis de riesgos |
| [Taller de Puntos de Función](Taller%20de%20Puntos%20de%20Funci%C3%B3n.pdf) ([Word](Taller%20de%20Puntos%20de%20Funci%C3%B3n.docx)) | Estimación por puntos de función |
| [Aprobaciones del cliente](APROBACIONES.md) | Enlace a los videos de aprobación de requerimientos y de prototipo y mockup |

## Documentación de referencia (en `docs/`)
Los manuales la citan; no se duplica aquí para que no se desactualice.
- [`docs/API.md`](../docs/API.md): cada endpoint con sus campos y errores.
- [`docs/MATRIZ_BASE_DATOS.md`](../docs/MATRIZ_BASE_DATOS.md) y [`docs/SEGURIDAD_BD.md`](../docs/SEGURIDAD_BD.md): base de datos y permisos.
- [`docs/DECISIONES.md`](../docs/DECISIONES.md): por qué se decidió cada cosa.
- [`docs/REQUISITOS.md`](../docs/REQUISITOS.md): requerimientos funcionales y no funcionales.
- [`.env.example`](../.env.example): plantilla de variables de entorno.

> Los PDF se generan a partir de los `.md`. Si editas un manual, vuelve a generarlo para que no queden distintos.
