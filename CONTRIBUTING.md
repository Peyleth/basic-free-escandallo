# Contribuir

Gracias por dedicar tiempo a mejorar Escandallo Simple.

Este proyecto busca ser una utilidad pequeña, gratuita y mantenible para negocios que necesitan controlar costes sin depender de servicios externos.

## Antes de empezar

- Mantén la aplicación sin dependencias externas salvo que haya una razón clara.
- No subas bases de datos reales, historiales de precios ni datos de clientes.
- Evita cambios grandes de interfaz si no mejoran una tarea concreta.
- Comprueba que el programa arranca con `python escandallo.py`.

## Flujo recomendado

1. Crea una rama descriptiva.
2. Haz cambios pequeños y fáciles de revisar.
3. Ejecuta:

```bat
python -m py_compile escandallo.py
python escandallo.py
```

4. Abre un pull request explicando el problema y la solución.

## Estilo

- La aplicación debe seguir funcionando sin internet.
- El almacenamiento debe seguir siendo local mediante SQLite.
- Los textos deben ser claros para usuarios no técnicos.
- Los exports deben seguir siendo compatibles con Excel.

## Datos de prueba

Puedes usar los ejemplos de `examples/`, pero no añadas datos de negocios reales al repositorio.
