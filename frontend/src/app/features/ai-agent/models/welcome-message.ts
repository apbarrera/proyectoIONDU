/**
 * Primer mensaje del agente. Es un texto fijo: no lo genera el modelo, no se guarda en el
 * historial ni consume tokens. Al cambiar lo que el agente sabe hacer, hay que actualizarlo.
 */
export const AI_WELCOME_MESSAGE = `¡Hola! Soy el asistente de IONDU. Puedo ayudarte con:

• Registrar gastos y compras: "Gasté $25 en fundas".
• Corregir un gasto ya registrado: "El último gasto fue de $30".
• Mover inventario: "Llegaron 10 cajas de café" o "Se dañó 1 café".
• Crear o actualizar productos: "Crea el producto té verde a $2".
• Leer fotos de facturas, tickets o guías.
• Escuchar mensajes de voz.

Antes de guardar cualquier cambio te pido confirmación. No registro ventas ni ingresos, y no borro ni anulo nada.`;
