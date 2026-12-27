# orange_gualbe_ts

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/banner.svg" alt="orange_gualbe_ts" width="860">
</p>

<p align="center">
  <a href="https://pypi.org/project/orange-gualbe-ts/"><img src="https://img.shields.io/pypi/v/orange-gualbe-ts?label=PyPI&color=blue" alt="PyPI"></a>
  <a href="https://github.com/gualbe/orange_gualbe_ts/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue" alt="License: GPL-3.0-or-later"></a>
  <a href="https://orangedatamining.com/"><img src="https://img.shields.io/badge/Orange3-add--on-F7941D" alt="Orange3 add-on"></a>
  <a href="https://doi.org/10.5281/zenodo.24144734"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.24144734.svg" alt="DOI"></a>
</p>

**[English](#english)** · **[Español](#español)**

## English

Add-on for [Orange Data Mining](https://orangedatamining.com/) to prepare time series, create variables from them and
forecast them with any regression model in Orange. It adds the **Utilidades de Series Temporales** (time series
utilities) category, with four widgets that work on the time series of the
[Orange3-Timeseries](https://orange3-timeseries.readthedocs.io/) add-on.

The interface and the help of the widgets are in Spanish only, so their names are given here as they appear in Orange.

### Widgets

| Widget | What it does |
|---|---|
| **Variables Lag/Lead** (lag/lead variables) | Adds shifted copies of the variables you choose: their values at *t-1 … t-T* (past) and *t+1 … t+T* (future). |
| **Constructor de Variables Temporales** (time features constructor) | Creates variables with expressions that use other rows: `mean(Sales, -6, 0)`, `Sales / shift(Sales, -7) - 1`… |
| **Grafo de Dependencias de Variables** (variable dependency graph) | Draws which variables each created variable depends on, and at which instants. |
| **Predicción vía Regresión** (forecasting via regression) | Forecasts the series with kNN, Tree, Linear Regression, Random Forest… from its own lags. It can be compared with ARIMA and VAR in *Model Evaluation*. |

### Installation

In Orange: **Options → Add-ons… → Add more…**, type `orange_gualbe_ts`, and restart Orange. Or with `pip`, in the same
Python environment as Orange:

```bash
pip install orange_gualbe_ts
```

It needs Orange 3.32 or later and the **Orange3-Timeseries** add-on, 0.5.0 or later, which is installed with it.
[Orange3-Network](https://github.com/biolab/orange3-network) is optional: with it, the dependency graph also has a
*Network* output. Tested on macOS with Orange 3.40 and 3.41 and Orange3-Timeseries 0.6.3; not yet on Windows or Linux.

### Example workflows

In Orange, **Help → Example Workflows**: five workflows ready to open, whose titles start with “Utilidades de Series
Temporales”. Their notes are in Spanish, and they come with their own simulated data:

1. Lags and leads of ten days of sales.
2. Indicators for an ice cream shop, and what each one depends on.
3. A 14-day forecast, and how much the size of the window matters.
4. Which model is more accurate, with and without exogenous variables, against ARIMA.
5. How to apply a model to new data.

### User manual

In Orange, **Help → Add-on User Manuals → Utilidades de Series Temporales**. It is a practical guide in Spanish, with
nine solved exercises, their data and ready-to-copy expressions. The help of each widget (F1) is also in Spanish.

- [Manual on the web (Spanish)](https://gualbe.github.io/orange_gualbe_ts/), with a search box and the workflows to download
- [Manual in PDF (Spanish)](https://github.com/gualbe/orange_gualbe_ts/blob/main/manual/Manual_usuario_orange_gualbe_ts.pdf)

### Typical workflow

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/flujo.svg" alt="Workflow on the Orange canvas: File, Form Timeseries, Constructor de Variables Temporales with its dependency graph, Variables Lag/Lead, Predicción vía Regresión with a kNN learner, ARIMA and Model Evaluation" width="860">
</p>

1. **Form Timeseries** turns the table into a time series. *Variables Lag/Lead* and *Predicción vía Regresión* only
   accept time series; the *Constructor* accepts any table.
2. **Constructor de Variables Temporales** adds variables calculated with expressions. Connect its *Variable
   Definitions* output to the **Grafo de Dependencias de Variables** to see where each one comes from.
3. **Variables Lag/Lead** adds variables shifted in time, for example to use them later as attributes of any model.
4. **Predicción vía Regresión** takes the series and, in its *Learner* input, a model from the *Model* panel. Connect
   its *Time series model* output to **Model Evaluation**, together with ARIMA or VAR, to compare errors. *Model
   Evaluation* also needs the series, from Form Timeseries (the upper link in the diagram).

### Development

How to build, test and publish it: [`DESARROLLO.md`](https://github.com/gualbe/orange_gualbe_ts/blob/main/DESARROLLO.md) (in Spanish). What changed in each version:
[`CHANGELOG.md`](https://github.com/gualbe/orange_gualbe_ts/blob/main/CHANGELOG.md) (in Spanish).

### License and authorship

**Author:** Gualberto Asencio Cortés · Copyright © 2026.

Free software under the [GPL-3.0-or-later](https://github.com/gualbe/orange_gualbe_ts/blob/main/LICENSE), with the additional terms in [`NOTICE`](https://github.com/gualbe/orange_gualbe_ts/blob/main/NOTICE): keep the
attribution to the author, mark modified versions as such, and publish them under another name.

It depends on Orange Data Mining and Orange3-Timeseries (both GPL-3.0 or later, Bioinformatics Laboratory, University
of Ljubljana) and on NumPy and SciPy (BSD-3-Clause), which are installed separately. *Constructor de Variables
Temporales* and *Grafo de Dependencias de Variables* are a rewrite of two widgets of the
[TimeFeatures](https://github.com/gualbe/TimeFeatures-Orange) add-on, by Alejandro Rivas García and Francesc Rodríguez
Díaz (GPL-3.0 or later). One method of *Predicción vía Regresión* is a modified version of the one in
Orange3-Timeseries. The Orange and Orange3-Timeseries icons in the diagrams belong to their authors and are
distributed under GPL-3.0 or later as part of those projects. `NOTICE` has the details.

### Citing

With its general Zenodo DOI, which always leads to the latest version:

> Asencio Cortés, G. (2026). *orange_gualbe_ts: utilidades de series temporales para Orange Data Mining* [Software].
> Zenodo. https://doi.org/10.5281/zenodo.24144734

The metadata are in [`CITATION.cff`](https://github.com/gualbe/orange_gualbe_ts/blob/main/CITATION.cff); GitHub gives them in APA or BibTeX format with “Cite this
repository”. Each release also has its own DOI on Zenodo.

## Español

Add-on para [Orange Data Mining](https://orangedatamining.com/) con el que preparar series temporales, crear variables
a partir de ellas y pronosticarlas con cualquier modelo de regresión de Orange. Añade la categoría **Utilidades de
Series Temporales**, con cuatro widgets que trabajan sobre las series temporales del add-on
[Orange3-Timeseries](https://orange3-timeseries.readthedocs.io/).

La interfaz y la ayuda de los widgets están en español.

### Widgets

| Widget | Qué hace |
|---|---|
| **Variables Lag/Lead** | Añade a la tabla copias desplazadas de las variables elegidas: sus valores en *t-1 … t-T* (pasado) y *t+1 … t+T* (futuro). |
| **Constructor de Variables Temporales** | Crea variables con expresiones que usan otras filas: `mean(Ventas, -6, 0)`, `Ventas / shift(Ventas, -7) - 1`… |
| **Grafo de Dependencias de Variables** | Dibuja de qué variables depende cada variable creada, y en qué instantes. |
| **Predicción vía Regresión** | Pronostica la serie con kNN, Árbol, Regresión Lineal, Bosque Aleatorio… a partir de sus propios retardos. Se compara con ARIMA y VAR en *Model Evaluation*. |

### Instalación

En Orange: **Options → Add-ons… → Add more…**, escribe `orange_gualbe_ts` y reinicia Orange. O con `pip`, en el mismo
entorno de Python que Orange:

```bash
pip install orange_gualbe_ts
```

Necesita Orange 3.32 o posterior y el add-on **Orange3-Timeseries**, 0.5.0 o posterior, que se instala con él.
[Orange3-Network](https://github.com/biolab/orange3-network) es opcional: con él, el grafo de dependencias tiene además
una salida *Network*. Probado en macOS con Orange 3.40 y 3.41 y Orange3-Timeseries 0.6.3; en Windows y Linux, todavía no.

### Workflows de ejemplo

En Orange, **Help → Example Workflows**: cinco flujos listos para abrir, cuyo título empieza por «Utilidades de Series
Temporales». Llevan sus propios datos, simulados:

1. Retardos y adelantos de diez días de ventas.
2. Indicadores de una heladería, y de qué depende cada uno.
3. Un pronóstico a 14 días, y cuánto importa el tamaño de la ventana.
4. Qué modelo acierta más, con y sin variables exógenas y frente a un ARIMA.
5. Cómo aplicar un modelo a datos nuevos.

### Manual de usuario

En Orange, **Help → Add-on User Manuals → Utilidades de Series Temporales**. Es una guía práctica con nueve ejercicios
resueltos, sus datos y expresiones listas para copiar. La ayuda de cada widget se abre con F1.

- [Manual en la web](https://gualbe.github.io/orange_gualbe_ts/), con buscador y los flujos para descargar
- [Manual en PDF](https://github.com/gualbe/orange_gualbe_ts/blob/main/manual/Manual_usuario_orange_gualbe_ts.pdf)

### Flujo de trabajo típico

<p align="center">
  <img src="https://raw.githubusercontent.com/gualbe/orange_gualbe_ts/main/assets/flujo.svg" alt="Flujo en el lienzo de Orange: File, Form Timeseries, Constructor de Variables Temporales con su Grafo de Dependencias, Variables Lag/Lead, Predicción vía Regresión con un learner kNN, ARIMA y Model Evaluation" width="860">
</p>

1. **Form Timeseries** convierte la tabla en serie temporal. *Variables Lag/Lead* y *Predicción vía Regresión* solo
   aceptan series temporales; el *Constructor* acepta cualquier tabla.
2. **Constructor de Variables Temporales** añade variables calculadas con expresiones. Conecta su salida *Variable
   Definitions* al **Grafo de Dependencias de Variables** para ver de dónde sale cada una.
3. **Variables Lag/Lead** añade variables desplazadas en el tiempo, por ejemplo para usarlas después como atributos de
   cualquier modelo.
4. **Predicción vía Regresión** recibe la serie y, por su entrada *Learner*, un modelo del panel *Model*. Conecta su
   salida *Time series model* a **Model Evaluation**, junto con ARIMA o VAR, para comparar errores. *Model Evaluation*
   también necesita la serie, desde Form Timeseries (enlace superior del esquema).

### Desarrollo

Cómo se construye, se prueba y se publica: [`DESARROLLO.md`](https://github.com/gualbe/orange_gualbe_ts/blob/main/DESARROLLO.md). Qué cambió en cada versión:
[`CHANGELOG.md`](https://github.com/gualbe/orange_gualbe_ts/blob/main/CHANGELOG.md).

### Licencia y autoría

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

### Cómo citar

Con su DOI general de Zenodo, que remite siempre a la última versión:

> Asencio Cortés, G. (2026). *orange_gualbe_ts: utilidades de series temporales para Orange Data Mining* [Software].
> Zenodo. https://doi.org/10.5281/zenodo.24144734

Los metadatos están en [`CITATION.cff`](https://github.com/gualbe/orange_gualbe_ts/blob/main/CITATION.cff); GitHub los da en formato APA o BibTeX con «Cite this
repository». Cada release tiene además su propio DOI en Zenodo.
