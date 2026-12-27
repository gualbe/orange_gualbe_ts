# Desarrollo de orange_gualbe_ts

## Entorno

```bash
git clone https://github.com/gualbe/orange_gualbe_ts.git
cd orange_gualbe_ts
python -m venv .venv && source .venv/bin/activate
pip install Orange3 PyQt5 Orange3-Timeseries sphinx
pip install -e .
python -m Orange.canvas
```

## Pruebas

Cada `tests/test_*.py` se ejecuta con el Python de Orange y sale con un código distinto de 0 si algo falla:

```bash
python tests/test_timefeatures.py
python tests/test_widgets.py
```

## Cabecera e imágenes

La cabecera del README, `assets/banner.svg`, sale de la descripción de `pyproject.toml` y del icono y el color de la
categoría:

```bash
python3 assets/cabecera.py
```

Los esquemas, que usan el README y el manual, y las capturas de los widgets también están en `assets/`:

```bash
python assets/generar_imagenes.py --capturas
```

## Workflows de ejemplo

Se describen en `assets/generar_ejemplos.py`, que los monta con los widgets reales y los guarda, con sus datos, en
`orangecontrib/orange_gualbe_ts/tutorials/`:

```bash
python assets/generar_ejemplos.py
```

## Ayuda de los widgets

La ayuda (F1 o el icono «?») se genera con [Sphinx](https://www.sphinx-doc.org/) desde `doc/`, dentro del propio
paquete, para que funcione también instalada desde PyPI:

```bash
python -m sphinx -b html doc orangecontrib/orange_gualbe_ts/_help/html
```

Cada widget tiene su página `doc/widgets/<nombre>.rst`, que empieza con una etiqueta igual al nombre del widget en
minúsculas (por ejemplo, `.. _variables lag/lead:`). Así la encuentra Orange. La carpeta `_help/` es generada y no se
versiona.

## Manual de usuario

El PDF (`manual/`) y la versión web (`docs/`, que publica GitHub Pages) salen del mismo texto,
`manual/fuentes/contenido.py`; no se editan a mano. Se rehacen con `manual/fuentes/crear.sh`, cuya cabecera explica los
pasos (en macOS, con Orange y LibreOffice). El guion hace también un Word, que se queda en el equipo donde se genera:
no se sube. [`manual/fuentes/web/LEEME.md`](manual/fuentes/web/LEEME.md) explica cómo se hace la web. Los datos y los
flujos resueltos de los ejercicios están en [`manual/ejercicios`](manual/ejercicios). No confundas `docs/` con `doc/`,
la ayuda de los widgets.

En Orange, el manual se abre desde **Help → Add-on User Manuals** (`orangecontrib/orange_gualbe_ts/_manuales.py`).

## Publicar una versión nueva

La publicación en PyPI es automática mediante [Trusted Publishing](https://docs.pypi.org/trusted-publishers/). Al
publicar una release en GitHub, el workflow `.github/workflows/publish.yml` genera la ayuda, construye el paquete, lo
sube a PyPI sin tokens y adjunta los ficheros a la release. Así GitHub y PyPI no pueden quedar desincronizados.

1. Sube `version` en `pyproject.toml` y haz commit y push a `main`.
2. Crea la release con una etiqueta `v` + la misma versión:

   ```bash
   gh release create vX.Y.Z --title "vX.Y.Z" --notes "Cambios de esta versión"
   ```

El workflow rechaza la publicación si la etiqueta no coincide con la versión de `pyproject.toml`. Para validar la
construcción sin publicar, lánzalo a mano desde la pestaña *Actions* o con `gh workflow run publish.yml`.
