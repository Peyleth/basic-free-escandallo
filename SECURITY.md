# Seguridad

## Datos locales

Escandallo Simple no usa servidor, cuentas de usuario ni APIs externas. Los datos se guardan localmente en `DATOS/escandallo.sqlite`.

No publiques esa carpeta ni bases de datos generadas por la aplicación. Pueden contener precios, recetas, márgenes, proveedores o historiales privados.

## Reportar problemas

Si encuentras un problema de seguridad o privacidad:

1. No publiques datos sensibles en issues.
2. Describe el riesgo con pasos de reproducción mínimos.
3. Indica versión, sistema operativo y si el problema ocurre ejecutando desde Python o desde el `.exe`.

## Alcance

Se consideran dentro de alcance:

- Filtración accidental de datos locales.
- Archivos generados con información privada.
- Comportamientos que puedan sobrescribir datos del usuario sin aviso.
- Errores que afecten a la integridad de la base SQLite.

No se consideran dentro de alcance:

- Problemas derivados de ejecutar binarios modificados por terceros.
- Pérdida de datos sin copia de seguridad externa.
- Vulnerabilidades de dependencias del sistema operativo o de Python.
