# Crear el ejecutable de Windows

Este documento resume el flujo para generar una versión descargable de Escandallo Simple.

## Requisitos

- Windows.
- Python 3.10 o superior.
- PyInstaller.

## Preparar entorno

```bat
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
pip install pyinstaller
```

## Generar build

```bat
pyinstaller EscandalloSimple.spec --clean
```

El ejecutable queda en:

```text
dist/EscandalloSimple.exe
```

## Comprobar antes de publicar

1. Ejecuta `dist/EscandalloSimple.exe`.
2. Verifica que se abre sin consola.
3. Crea un ingrediente de prueba.
4. Crea un producto de prueba.
5. Exporta un CSV.
6. Borra cualquier carpeta `DATOS/` generada durante las pruebas antes de crear commits.

## Publicar release

Usa una etiqueta semántica:

```bat
git tag v1.0.0
git push origin v1.0.0
```

Después, crea un release en GitHub y adjunta `dist/EscandalloSimple.exe`.

La base SQLite no debe adjuntarse nunca al release.
