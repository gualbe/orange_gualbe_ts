<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/banner.svg" alt="orange_gualbe_ts: utilidades de series temporales para Orange Data Mining" width="860">
</p>

<p align="center">
  <a href="https://pypi.org/project/orange-gualbe-ts/"><img src="https://img.shields.io/pypi/v/orange-gualbe-ts?label=PyPI&color=3EA6A6" alt="Versión en PyPI"></a>
  <a href="https://github.com/gualbe/orange_gualbe_ts/actions/workflows/publish.yml"><img src="https://github.com/gualbe/orange_gualbe_ts/actions/workflows/publish.yml/badge.svg" alt="Estado de la publicación en PyPI"></a>
  <a href="https://github.com/gualbe/orange_gualbe_ts/blob/main/LICENSE"><img src="https://img.shields.io/badge/licencia-GPL--3.0--or--later-blue" alt="Licencia GPL-3.0-or-later"></a>
  <a href="https://orangedatamining.com/"><img src="https://img.shields.io/badge/Orange3-add--on-F7941D" alt="Add-on de Orange3"></a>
  <a href="https://doi.org/10.5281/zenodo.24144734"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.24144734.svg" alt="DOI"></a>
</p>

Add-on para [Orange Data Mining](https://orangedatamining.com/) que añade
la categoría **Utilidades de Series Temporales** al lienzo, con widgets
para preparar series temporales, crear variables a partir de ellas y
pronosticarlas con cualquier modelo de regresión de Orange. Trabaja sobre las series temporales del
add-on [Orange3-Timeseries](https://orange3-timeseries.readthedocs.io/),
del que depende.

| Widget | Para qué sirve |
| --- | --- |
| **Variables Lag/Lead** | Añade a la tabla copias desplazadas de las variables elegidas: valores de *t-1 … t-T* (pasado) y *t+1 … t+T* (futuro). |
| **Constructor de Variables Temporales** | Crea variables con expresiones que usan otras filas: `mean(Ventas, -6, 0)`, `Ventas / shift(Ventas, -7) - 1`… |
| **Grafo de Dependencias de Variables** | Dibuja de qué variables depende cada variable creada, y en qué instantes. |
| **Predicción vía Regresión** | Pronostica la serie con kNN, Árbol, Regresión Lineal, Bosque Aleatorio… usando sus propios lags. Se compara con ARIMA y VAR en *Model Evaluation*. |

## Instalación

Desde Orange: menú **Options → Add-ons…**, botón **Add more…**, escribe
`orange_gualbe_ts` y reinicia Orange.

O con `pip`, en el mismo entorno de Python que Orange (instala también
Orange3-Timeseries):

```bash
pip install orange_gualbe_ts
```

## Flujo de trabajo típico

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/flujo.svg" alt="Flujo en el lienzo de Orange: File, Form Timeseries, Constructor de Variables Temporales con su Grafo de Dependencias, Variables Lag/Lead, Predicción vía Regresión con un learner kNN, ARIMA y Model Evaluation">
</p>

1. **Form Timeseries** convierte la tabla en serie temporal. *Variables
   Lag/Lead* y *Predicción vía Regresión* solo aceptan series temporales;
   el *Constructor* acepta cualquier tabla.
2. **Constructor de Variables Temporales** añade variables calculadas con
   expresiones. Su salida *Variable Definitions* se conecta al **Grafo de
   Dependencias de Variables** para ver de dónde sale cada una.
3. **Variables Lag/Lead** añade variables desplazadas en el tiempo, por
   ejemplo para usarlas después como atributos de cualquier modelo.
4. **Predicción vía Regresión** recibe la serie y un modelo del panel
   *Model* por su entrada *Learner*. Su salida *Time series model* se
   conecta a **Model Evaluation**, junto con ARIMA o VAR, para comparar
   errores. *Model Evaluation* también necesita la serie, desde Form
   Timeseries (enlace superior del esquema).

## Variables Lag/Lead

Cada operación indica **variables**, **tamaño de ventana T** y
**dirección** (pasado o futuro). Las operaciones se acumulan en una lista
y se ejecutan juntas al pulsar **Aplicar**.

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/lag_lead.svg" alt="Ejemplo: Ventas con LAG T=3 y LEAD T=3 genera Ventas_t-3 a Ventas_t+3, con valores ausentes donde no hay dato">
</p>

- Una ventana **T** genera **T variables**: `Ventas_t-1 … Ventas_t-3` en
  pasado, `Ventas_t+1 … Ventas_t+3` en futuro (como `LAG()`/`LEAD()` en
  SQL o `shift()` en pandas).
- Se **conservan todas las variables originales**. El orden de columnas
  es fijo: primero las variables no elegidas y luego, por cada variable
  elegida, su bloque del pasado más lejano al futuro más lejano, con la
  original en el centro.
- Donde no hay dato (primeras filas de un LAG, últimas de un LEAD) queda
  un valor ausente de Orange (`?`).
- Los desplazamientos siguen el orden del tiempo, aunque las filas lleguen
  desordenadas (tras *Data Sampler*, por ejemplo); con instantes
  repetidos, avisa.
- La variable objetivo pasa a ser un atributo: la salida no tiene objetivo.
- Si dos operaciones piden la misma variable y dirección, no se duplican
  columnas: se usa el T mayor.
- Admite atributos y variable objetivo de cualquier tipo (continuas,
  discretas o temporales), pero no metadatos. La variable temporal no se
  desplaza.

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/captura_lag_lead.png" alt="Interfaz del widget Variables Lag/Lead" width="400">
</p>

## Constructor de Variables Temporales

Cada variable nueva es un **nombre** y una **expresión**. Además de los
valores de la fila, puede usar los de otras filas. Los desplazamientos
**negativos son pasado** y los **positivos, futuro**.

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/ventanas.svg" alt="Ejemplos: shift(Ventas, -1) toma la fila anterior; mean(Ventas, -2, 0), la media de las tres últimas; sum(Ventas, 1, 3) suma las tres siguientes sin contar el dato que falta">
</p>

| Función temporal | Resultado en la fila *t* |
| --- | --- |
| `shift(x, k)` | Valor de la fila *t+k*. |
| `sum`, `mean`, `min`, `max`, `sd`, `count` `(x, inf, sup)` | Suma, media, mínimo, máximo, desviación típica poblacional y número de valores en la ventana [*t+inf*, *t+sup*], con los dos extremos. |
| `shiftBatch(x, n)` | Genera *n* variables: de `shift(x, -1)` a `shift(x, -n)`. |

- **Expresiones:** `+ - * / // % **`, comparaciones, `and`, `or`, `not`,
  `a if condición else b` y funciones como `abs`, `int`, `round`, `sqrt`,
  `log` o `exp`. No ejecutan código: solo se admiten estos elementos.
- **Encadenadas:** una variable puede usar otras de la lista, en cualquier
  orden, y una ventana puede contener otra.
- **Nombres:** los caracteres especiales se escriben `_` (`PM2.5` es
  `PM2_5`), o el nombre exacto entre acentos graves.
- **Datos que faltan:** no cuentan en las ventanas. Al principio y al final
  de la tabla se calcula con las filas que haya.
- **En otras tablas:** las variables se recalculan solas al aplicar un modelo
  a una tabla nueva, que debe llegar entera y en orden. Excepción importante: si
  alguna usa la variable objetivo (como `shift(Ventas, -7)` al predecir `Ventas`),
  pasa antes la tabla por un Constructor con las mismas definiciones, porque
  **Predictions** quita el objetivo y las predicciones saldrían mal sin avisar.
  La ayuda detalla los demás casos.
- **Errores:** cada uno se ve junto a su variable, con el motivo, y las
  demás se calculan.
- **Definiciones en una tabla:** la entrada y la salida *Variable
  Definitions* (columnas `Variable` y `Expression`) permiten guardarlas en
  un fichero y reutilizarlas.

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/captura_constructor.png" alt="Interfaz del widget Constructor de Variables Temporales, con una definición errónea señalada en rojo" width="560">
</p>

## Grafo de Dependencias de Variables

Recibe la tabla *Variable Definitions* del Constructor y dibuja cada
variable con una flecha desde las que usa. La etiqueta dice en qué filas:
`t-1`, `t-1, t-5` o `mean [t-24, t]`.

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/captura_grafo.png" alt="Grafo con una variable elegida: en azul, aquellas de las que depende; en naranja, las que la usan" width="820">
</p>

- Al pinchar una variable se resalta de qué depende (azul) y a qué alimenta
  (naranja), también a través de otras.
- Los retardos de una misma variable se agrupan en un nodo, que se despliega
  con doble clic. Así, cientos de variables siguen siendo legibles.
- Se guarda como imagen y se añade al informe, como otros gráficos de Orange.
- Con [Orange3-Network](https://github.com/biolab/orange3-network)
  instalado hay además una salida *Network*. No es necesario para el resto.

## Predicción vía Regresión

Funciona como los widgets **ARIMA Model** y **VAR Model** (mismas
salidas y controles de horizonte y confianza), pero el algoritmo lo
pones tú: cualquier modelo de regresión del panel *Model* de Orange, con
su configuración.

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/prediccion.svg" alt="Entrenamiento con una ventana de T lags que forma una tabla interna, y pronóstico recursivo donde cada predicción pasa a ser el lag del paso siguiente">
</p>

**Entradas:** *Time series* (serie con variable objetivo continua) y
*Learner* (salida de kNN, Tree, Linear Regression, Random Forest, SVM,
Neural Network…).

**Salidas:** *Time series model* (para *Model Evaluation*), *Forecast*
(predicción con intervalo de confianza), *Fitted values* y *Residuals*.

**Parámetros:**

| Parámetro | Qué controla |
| --- | --- |
| Orden autorregresivo (T) | Cuántos valores anteriores de la serie se usan como atributos. |
| Orden autorregresivo en variables exógenas (Tx) | Opcional (0 = desactivado). Añade los Tx valores anteriores de las demás variables de la tabla. |
| Forecast steps ahead | Cuántos pasos futuros se pronostican. |
| Confidence intervals | Nivel de confianza del intervalo. |

**A tener en cuenta:**

- El pronóstico de varios pasos es **recursivo**: cada predicción se
  reutiliza como dato para el paso siguiente, igual que en ARIMA y VAR.
- El futuro de las variables exógenas no se conoce. A partir del segundo
  paso se mantiene su último valor observado.
- El intervalo de confianza es **aproximado** (desviación de los residuos,
  creciente con √h): un modelo de regresión genérico no tiene una fórmula
  exacta como ARIMA o VAR. Por eso *Model Evaluation* muestra AIC y BIC
  como error para este modelo; el resto de métricas se calculan con
  normalidad.
- Los huecos de la serie se rellenan solo con el valor anterior, nunca con
  el siguiente: ningún valor ajustado usa el propio instante ni los
  posteriores.

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/captura_prediccion.png" alt="Interfaz del widget Predicción vía Regresión" width="440">
</p>

## Ejemplos, manual y ayuda

- **Workflows de ejemplo:** en Orange, menú **Help → Example Workflows**. Son
  cinco, sus títulos empiezan por «Utilidades de Series Temporales» y van de los
  primeros retardos a aplicar un modelo a datos nuevos.
- **Manual de usuario** con ejercicios paso a paso:
  [en la web](https://gualbe.github.io/orange_gualbe_ts/), con buscador, en
  [PDF](https://github.com/gualbe/orange_gualbe_ts/blob/main/manual/Manual_usuario_orange_gualbe_ts.pdf)
  y [Word](https://github.com/gualbe/orange_gualbe_ts/raw/main/manual/Manual_usuario_orange_gualbe_ts.docx).
  Los datos y los flujos resueltos están en
  [`manual/ejercicios`](https://github.com/gualbe/orange_gualbe_ts/tree/main/manual/ejercicios).
- **Ayuda de cada widget:** selecciónalo en el lienzo y pulsa **F1**, o el
  icono **?** de su barra de estado.

## Desarrollo

```bash
git clone https://github.com/gualbe/orange_gualbe_ts.git
cd orange_gualbe_ts
python -m venv .venv && source .venv/bin/activate
pip install Orange3 PyQt5 Orange3-Timeseries sphinx
pip install -e .
python -m Orange.canvas
```

**Ayuda (F1).** Se genera con [Sphinx](https://www.sphinx-doc.org/) desde
`doc/`, dentro del propio paquete, para que funcione también instalada
desde PyPI:

```bash
python -m sphinx -b html doc orangecontrib/orange_gualbe_ts/_help/html
```

Cada widget tiene su página `doc/widgets/<nombre>.rst`, que empieza con
una etiqueta igual al nombre del widget en minúsculas (por ejemplo,
`.. _variables lag/lead:`). Así la encuentra Orange. La carpeta `_help/`
es generada y no se versiona.

**Tests.** Son scripts que se ejecutan con el Python de Orange y salen con
un código distinto de 0 si algo falla:

```bash
python tests/test_timefeatures.py
python tests/test_widgets.py
```

**Imágenes de este README.** Están en `assets/` y se regeneran con:

```bash
python assets/generar_imagenes.py --capturas
```

**Workflows de ejemplo.** Se describen en `assets/generar_ejemplos.py`, que los
monta con los widgets reales y los guarda, con sus datos, en
`orangecontrib/orange_gualbe_ts/tutorials/`:

```bash
python assets/generar_ejemplos.py
```

**Manual.** El Word, el PDF y la web salen del mismo texto,
`manual/fuentes/contenido.py`. Se rehacen con `manual/fuentes/crear.sh`, cuya
cabecera explica los pasos (en macOS, con Orange y LibreOffice). La web se
genera en `docs/`, que publica GitHub Pages: no la edites a mano ni la confundas
con `doc/`, la ayuda de Orange.

## Publicar una versión nueva

La publicación en PyPI es automática mediante
[Trusted Publishing](https://docs.pypi.org/trusted-publishers/). Al
publicar una release en GitHub, el workflow
`.github/workflows/publish.yml` genera la ayuda, construye el paquete,
lo sube a PyPI sin tokens y adjunta los ficheros a la release. Así
GitHub y PyPI no pueden quedar desincronizados.

1. Sube `version` en `pyproject.toml` y haz commit y push a `main`.
2. Crea la release con una etiqueta `v` + la misma versión:

   ```bash
   gh release create v0.2.3 --title "v0.2.3" --notes "Cambios de esta versión"
   ```

El workflow rechaza la publicación si la etiqueta no coincide con la
versión de `pyproject.toml`. Para validar la construcción sin publicar,
lánzalo a mano desde la pestaña *Actions* o con
`gh workflow run publish.yml`.

## Licencia y autoría

**Autor:** Gualberto Asencio Cortés · Copyright © 2026.

`orange_gualbe_ts` es software libre bajo la licencia
[GPL-3.0-or-later](https://github.com/gualbe/orange_gualbe_ts/blob/main/LICENSE)
(GNU GPL versión 3 o posterior), la misma familia de licencia que Orange y
Orange3-Timeseries, de los que el add-on importa y hereda clases.

Además, al amparo del artículo 7 de la GPL-3, el fichero
[`NOTICE`](https://github.com/gualbe/orange_gualbe_ts/blob/main/NOTICE) añade
unos términos adicionales que se aplican al material del autor:

- **Atribución (7 b):** toda copia o versión modificada, completa o parcial, debe
  conservar el aviso de copyright y la atribución de autoría a Gualberto Asencio
  Cortés en los ficheros fuente, en la documentación y en `NOTICE`.
- **Origen y versiones modificadas (7 c):** no se puede falsear el origen del
  material; las versiones modificadas deben marcarse como distintas del original
  y no pueden presentarse como el add-on original ni como publicadas o
  respaldadas por su autor.
- **Nombres (7 e):** no se concede ningún derecho sobre los nombres
  «orange_gualbe», «Orange Gualbe» ni «Gualbe».

**Forks y versiones derivadas.** Puedes estudiar, modificar y redistribuir el
código en los términos de la GPL-3, pero si distribuyes una versión modificada
debes publicarla con otro nombre de paquete y de proyecto (que no contenga esos
nombres), indicar que es una versión modificada de `orange_gualbe_ts` y no
presentarla como oficial ni como obra del autor.

**Cómo citar.** Cita el add-on con su DOI general de Zenodo,
[10.5281/zenodo.24144734](https://doi.org/10.5281/zenodo.24144734), que remite siempre a la última versión (cada
release tiene además su propio DOI en Zenodo). Si usas el add-on en un trabajo
académico, puedes tomar los metadatos de
[`CITATION.cff`](https://github.com/gualbe/orange_gualbe_ts/blob/main/CITATION.cff)
(GitHub ofrece «Cite this repository» con el formato APA o BibTeX), por ejemplo:

> Asencio Cortés, G. (2026). *orange_gualbe_ts: utilidades de series temporales
> para Orange Data Mining* (versión 0.4.0) [Software]. Zenodo.
> https://doi.org/10.5281/zenodo.24144734

**Componentes de terceros.** El add-on depende de Orange Data Mining y de
Orange3-Timeseries (ambos GPL-3.0 o posterior, Bioinformatics Laboratory,
Universidad de Liubliana) y de NumPy y SciPy (BSD-3-Clause), que se instalan
aparte. El método `update_learner()` del widget Predicción vía Regresión es una
versión breve modificada del de `OWBaseModel` de Orange3-Timeseries. El
Constructor de Variables Temporales y el Grafo de Dependencias de Variables son
una reescritura de los widgets *Time Features Constructor* y *Variable Dependency
Graph* del add-on
[TimeFeatures](https://github.com/gualbe/TimeFeatures-Orange), de Alejandro Rivas
García y Francesc Rodríguez Díaz (GPL-3.0 o posterior); el primero deriva a su
vez del *Feature Constructor* de Orange. Orange3-Network (GPL-3.0 o posterior) es
opcional. No se ha copiado más código de otros proyectos. Los
iconos de Orange y Orange3-Timeseries que aparecen en los esquemas de este README
pertenecen a sus autores y se distribuyen bajo GPL-3.0 o posterior como parte de
esos proyectos.
