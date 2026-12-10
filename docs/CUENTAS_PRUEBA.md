# Cuenta de prueba (entorno local)

Empresa y usuario **ficticios, solo para ingresar a probar**. No usarlos en producción ni con datos reales.

| Dato | Valor |
|---|---|
| URL | http://localhost:8080 |
| Empresa | Empresa de Prueba IONDU |
| RUC (ficticio) | 1712341005001 |
| Correo | `prueba@iondu.test` |
| Rol | Administrador |
| Contraseña | No se guarda en el repositorio; pedirla a quien creó la cuenta |

Para probar los permisos hay además un usuario con rol Operativo en la misma empresa: `operativo@iondu.test`.

La empresa empieza vacía: antes de vender hay que crear una categoría y un producto en Inventario.
La facturación simulada (`SRI_SIMULADO_EMPRESAS`) está activa solo para la empresa demo, no para esta.

## Crearla en otra computadora

Con el proyecto levantado (ver `README.md`):

```powershell
docker compose exec api python -m scripts.crear_empresa --ruc 1712341005001 --razon-social "Empresa de Prueba IONDU" --correo prueba@iondu.test
docker compose exec api python -m scripts.crear_usuario --email prueba@iondu.test --nombre "Usuario de Prueba" --empresa <id que mostró el paso anterior>
```

El segundo comando pide la contraseña. Repetirlo sirve para cambiarla si se olvida.
