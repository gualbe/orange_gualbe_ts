# Cambios

Cada versión se publica a la vez en GitHub (release `vX.Y.Z`) y en
[PyPI](https://pypi.org/project/orange-gualbe-ts/).

## 0.5.0 (2026-12-27)

- Nuevo: el manual de usuario se abre desde Orange, en **Help → Add-on User
  Manuals → Utilidades de Series Temporales**. En ese submenú aparecen los
  manuales de todos los add-ons `orange_gualbe` instalados que ya incluyan esta
  novedad.
- La página del add-on en GitHub y en PyPI está ahora en inglés y en español. El
  detalle de cada widget está en su ayuda (F1) y en el manual.
- Ayuda de **Variables Lag/Lead**: dice que se pueden desplazar variables de
  cualquier tipo.
- El manual se publica en PDF y en la web; ya no en Word.
- Los cuatro widgets no cambian: no hay que repetir nada.

## 0.4.0 (2026-12-23)

- Nuevo: cinco workflows de ejemplo en **Help → Example Workflows**, con datos
  simulados que van en el add-on y notas que dicen qué mirar:
  1. retardos y adelantos de diez días de ventas, con **Variables Lag/Lead**;
  2. indicadores de una heladería con el **Constructor de Variables
     Temporales**, y de qué depende cada uno en el **Grafo de Dependencias de
     Variables**;
  3. un pronóstico a 14 días con **Predicción vía Regresión**, y cuánto importa
     el tamaño de la ventana;
  4. qué modelo acierta más, con y sin variables exógenas y frente a un ARIMA;
  5. cómo aplicar a datos nuevos un modelo con variables del Constructor.
- El **manual de usuario** explica los cinco ejemplos y con qué ejercicio se
  corresponde cada uno, y tiene una nueva
  [versión web](https://gualbe.github.io/orange_gualbe_ts/) con buscador, la
  ayuda completa de cada widget y todos los flujos para descargar con sus datos.

## 0.3.2 (2026-12-23)

- La ayuda del **Constructor de Variables Temporales** explica un caso que
  faltaba: si una variable usa el objetivo (por ejemplo, `shift(Ventas, -7)` al
  predecir `Ventas`) y se aplica el modelo a una tabla nueva con **Predictions**,
  hay que pasar antes la tabla por un Constructor con las mismas definiciones.
  Predictions quita el objetivo antes de predecir, y las predicciones salen casi
  iguales en todas las filas, sin ningún aviso. **Revisa** los flujos que
  conecten la tabla nueva directamente a Predictions. El cálculo no cambia.
- Nuevo **manual de usuario** en
  [PDF](https://github.com/gualbe/orange_gualbe_ts/blob/main/manual/Manual_usuario_orange_gualbe_ts.pdf)
  y Word, con ejercicios paso a paso, sus datos y los flujos resueltos.

## 0.3.1 (2026-12-15)

- Corregido: **Variables Lag/Lead** desplazaba por el orden de las filas, no por
  el del tiempo. Con una serie desordenada, por ejemplo tras **Data Sampler**,
  los retardos y adelantos tomaban filas que no eran las anteriores ni las
  siguientes en el tiempo. **Repite** los flujos en los que una serie pasa por
  Data Sampler (u otro widget que cambie el orden) antes de Variables Lag/Lead:
  si la columna de tiempo de su entrada no está en orden creciente, el resultado
  cambia. La salida conserva el orden, los identificadores y los pesos de las
  filas de entrada (antes salía ordenada por tiempo y con identificadores nuevos).
- **Variables Lag/Lead** avisa si hay instantes repetidos (varias series en la
  misma tabla) y si a los datos les falta alguna variable de sus operaciones,
  que antes se saltaba sin decir nada. Ahora cabe en una pantalla de portátil.
- Corregido: **Predicción vía Regresión** rellenaba los huecos del objetivo
  interpolando con el valor siguiente, así que el valor ajustado de un instante
  podía usar ese mismo valor. Ahora rellena solo con el valor anterior.
  **Repite** los flujos con huecos en el objetivo: cambian los valores ajustados,
  los residuos y las métricas de pronóstico de **Model Evaluation** para este
  modelo. En Model Evaluation, con huecos, su fila *in-sample* sale como *err*,
  en vez de detener el cálculo de todos los modelos con un error. Los modelos
  ARIMA y VAR no cambian: siguen interpolando.
- El **Constructor de Variables Temporales** libera la memoria de cada cálculo
  con el mecanismo común a los demás add-ons.

## 0.3.0 (2026-12-14)

- Nuevo widget **Constructor de Variables Temporales**: crea variables con
  expresiones que pueden usar otras filas: `shift`, `sum`, `mean`, `count`,
  `min`, `max` y `sd` en ventanas, y `shiftBatch` para generar varios retardos.
  - Operadores, comparaciones y funciones matemáticas. Las definiciones pueden
    usar otras de la lista, en cualquier orden, y las ventanas se pueden anidar.
  - Cada error se ve junto a su variable, con el motivo; las demás se calculan.
  - Acepta cualquier tabla. Si entra una serie temporal, sale una serie temporal.
  - Las definiciones también pueden llegar en una tabla, y salen en otra que se
    puede guardar y reutilizar.
  - Las variables se recalculan al aplicar un modelo a una tabla nueva, también
    detrás de una PCA, una imputación u otro Constructor. Si la tabla tiene filas
    repetidas y no se pueden distinguir sus vecinas, sale un error que dice qué
    hacer, no un valor equivocado.
  - Calcula en segundo plano y se puede cancelar. Con 50 000 filas, 120 retardos
    tardan unas centésimas de segundo.
- Nuevo widget **Grafo de Dependencias de Variables**: dibuja de qué variables
  depende cada una y en qué filas. Agrupa los retardos, resalta las dependencias
  de la variable elegida y se guarda como imagen o en el informe. Las flechas
  nunca pasan por detrás de otra variable. Con
  Orange3-Network instalado ofrece además una salida **Network**.
- Los dos parten de los widgets *Time Features Constructor* y *Variable
  Dependency Graph* del add-on TimeFeatures, de Alejandro Rivas García y Francesc
  Rodríguez Díaz, rehechos por completo. Leen sus tablas de definiciones, y los
  flujos hechos con aquel add-on se abren con los widgets nuevos (las
  definiciones guardadas en el flujo hay que pasarlas en una tabla: lo explica
  la ayuda).

## 0.2.5 (2026-11-11)

- Metadatos para Zenodo (`.zenodo.json`): cada release se archiva con DOI.
- Sin cambios funcionales en los widgets.

## 0.2.4 (2026-11-11)

- Autoría y licencia reforzadas, sin cambiar de licencia (sigue siendo
  GPL-3.0-or-later):
  - Cabecera SPDX con el copyright de Gualberto Asencio Cortés en todos los
    ficheros `.py`.
  - Nuevo fichero `NOTICE` con la autoría, la licencia y los términos adicionales
    del artículo 7 de la GPL-3 (atribución, marcado de las versiones modificadas
    y nombres «orange_gualbe», «Orange Gualbe» y «Gualbe» reservados), y los
    componentes de terceros (Orange3, Orange3-Timeseries, NumPy y SciPy; el
    método `update_learner()` adaptado de Orange3-Timeseries y los iconos de los
    esquemas del README).
  - Nuevo fichero `CITATION.cff` para citar el add-on.
  - El paquete declara la licencia con la sintaxis SPDX (PEP 639) e incluye
    `LICENSE` y `NOTICE` en el wheel y en el sdist; el autor figura con su
    nombre completo.
  - README: la sección «Licencia» pasa a «Licencia y autoría», con la política
    de nombres para forks y cómo citar.
  - Ayuda (F1): página «Licencia y autoría» y copyright del autor en el pie.
- Sin cambios funcionales en los widgets.

## 0.2.3 (2026-11-06)

- README renovado, también en PyPI: encabezado con insignias, tabla resumen,
  esquema del flujo típico en el lienzo de Orange, esquemas de cómo funciona cada
  widget y capturas reales de su interfaz.
- Se añade `assets/generar_imagenes.py` para regenerar esas imágenes.
- Sin cambios funcionales en los widgets.

## 0.2.2 (2026-11-06)

- La publicación en PyPI pasa a ser automática con Trusted Publishing: cada
  release de GitHub construye el paquete, lo sube a PyPI y adjunta los ficheros a
  la release.
- Sin cambios funcionales en los widgets.

## 0.2.1 (2026-11-06)

- Añadido el fichero `LICENSE` (GPL-3.0-or-later), incluido también en el
  paquete de PyPI.
- Sin cambios funcionales respecto a la 0.2.0.

## 0.2.0 (2026-11-06)

- Nuevo widget **Predicción vía Regresión**: pronostica una serie temporal con
  cualquier learner de regresión del panel Model de Orange sobre los lags de la
  serie y, opcionalmente, de las variables exógenas. Compatible con *Model
  Evaluation* de Orange3-Timeseries para compararlo con ARIMA y VAR.

## 0.1.0

Primera versión (solo en PyPI, anterior al repositorio), con el widget
**Variables Lag/Lead**: genera variables desplazadas hacia el pasado o el futuro a
partir de una serie temporal de Orange3-Timeseries.
