# IONDU · Requisitos frente al código

> Revisión del 10 de diciembre de 2026 de [`REQUISITOS.md`](REQUISITOS.md): 50 funcionales y 25 no
> funcionales. Es una revisión de código y de las pruebas existentes, no una prueba de cada requisito en el
> navegador. Lo que no aparece en las tablas de abajo no mostró faltantes en esta revisión.

## 1. Faltan o están a medias (código)

No quedan requisitos funcionales sin implementar según esta revisión.

## 2. Faltan (operación y legal)

| Requisito | Estado |
|---|---|
| RNF-01, 02 y 04 Rendimiento y 100 usuarios | Sin pruebas de carga ni mediciones. |
| RNF-03 Disponibilidad | Sin monitor externo (depende del despliegue). |
| RNF-07 Copias de seguridad diarias | Scripts e instrucciones listos (`DESPLIEGUE.md`). Falta programar la tarea en el servidor y probar contra Supabase. |
| RNF-20 Protección de datos personales | Hay un aviso en `/privacidad` marcado como borrador. Falta la revisión legal. |

## 3. Dependen del cliente o del despliegue

- RNF-17, 18 y 19 (SRI y firma): requieren el `.p12` y el RUC habilitado.
- RNF-05 (HTTPS) y 16 (Docker en el VPS): requieren el VPS y el dominio.

## 4. El documento de requisitos quedó atrás

- Restricción "Autenticación" y RNF-06 piden Supabase Auth; el inicio de sesión es propio (`DECISIONES.md` 2.3).
- Restricción "IA: API externa (OpenAI)": en local se usa Ollama.

## 5. Orden propuesto

1. Revisión legal del aviso de privacidad (RNF-20), antes de producción.
