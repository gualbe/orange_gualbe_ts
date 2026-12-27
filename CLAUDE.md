# orange_gualbe_ts — Utilidades de Series Temporales

Add-on de Orange Data Mining con utilidades para series temporales, construido
sobre Orange3-Timeseries. Responde siempre en español de España. Esta carpeta es
la de la sesión de trabajo `ts-mant`; la coordinadora del grupo vive en
`../orange-hub` y te manda las peticiones.

Antes de tocar widgets, ayuda o empaquetado lee
`../orange-hub/conocimiento/trampas-orange.md`.

## Identidad

- Distribución y namespace: `orange_gualbe_ts` / `orangecontrib.orange_gualbe_ts`
  (en PyPI normalizado como `orange-gualbe-ts`).
- Categoría: «Utilidades de Series Temporales», color `#3EA6A6`.
- Dependencias: `Orange3>=3.32.0`, **`Orange3-Timeseries>=0.5.0`** (dependencia
  dura: usa su clase `Timeseries` y su `OWBaseModel`). Orange3-Network es
  **opcional** (salida del grafo): Orange.app lo tiene y Orange-Gualbe.app no.
- Repo público https://github.com/gualbe/orange_gualbe_ts (rama `main`, fuente de
  verdad) · PyPI https://pypi.org/project/orange-gualbe-ts/
- Ayuda en castellano (`doc/conf.py`: `language = "es"`).

## Widgets

### Variables Lag/Lead (`owlagvariables.py`, `OWLagVariables`)

- Entrada `Input("Time series", Timeseries)`, no `Table`: así el lienzo solo deja
  conectar widgets que producen `Timeseries` (Form Timeseries, Difference…).
- Lista de operaciones (estilo «Select Rows»): variables + tamaño de ventana T +
  dirección (pasado/futuro) → «Añadir operación». Nada se calcula hasta
  «Aplicar»; `Warning.stale_output` avisa de cambios sin aplicar.
- Salida: se CONSERVAN todas las variables originales y se AÑADEN T variables por
  operación (`<v>_t-1..t-T` / `<v>_t+1..t+T`), con `get_unique_names` ante
  colisiones. Operaciones repetidas sobre la misma variable y dirección se
  fusionan con el T máximo. Orden fijo: primero las variables no elegidas, luego
  por cada elegida el bloque `<v>_t-T … <v> … <v>_t+T`. `class_vars=()`: el
  objetivo pasa a ser un atributo (documentado en la ayuda). Lista vacía = paso a
  través. Relleno con `np.nan`.
- Desplaza en el **orden del tiempo** (`time_order`, orden estable), no en el de las
  filas: tras Data Sampler la serie llega desordenada. Las filas salen en el orden
  de entrada, con sus `ids`, pesos y nombre: la tabla se construye sin
  `Timeseries.from_numpy(..., time_attr=…)`, que reordenaría.
- Avisos: `missing_variables` (variables de las operaciones que no están en los
  datos) y `repeated_times` (instantes repetidos: no hay un orden correcto).
- Candidatos: `attributes` + `class_vars` sin la variable temporal; las metas no.
- La variable temporal se compara **por igualdad, nunca con `is`**: tras Data
  Sampler, `time_variable` es igual a la del dominio pero no el mismo objeto. Vale
  también para Predicción vía Regresión.
- Cabe en 700 px de alto (`test_minimum_size` de Orange): las dos listas tienen un
  tamaño mínimo pequeño.
- El `Setting` se llama `window_size` (con `window` revienta: ver trampas).

### Predicción vía Regresión (`owregressionmodel.py`, `OWRegressionModel`; modelo en `models.py`, `RegressionForecaster`)

- Hereda de `orangecontrib.timeseries.widgets._owmodel.OWBaseModel` (como ARIMA y
  VAR): entradas/salidas y controles heredados, y su salida «Time series model» es
  compatible con **Model Evaluation**. Todo widget nuevo que sea un modelo de
  series debe heredar igual.
- `RegressionForecaster` subclasea `_BaseModel` y sobrescribe `fit()`: tabla con
  `ar_order` lags (`lag1..lagT`) y ajuste del `Learner` conectado (cualquiera del
  panel Model). Pronóstico recursivo a varios pasos. Solo sobrescribe
  `_fittedvalues()` y `_predict()`.
- Intervalo de confianza aproximado: σ de residuos × `norm.ppf(1-α/2)` ×
  √horizonte (documentado como aproximación). AIC/BIC no se rellenan a propósito.
- Exógenas: `exog_ar_order` (0 = desactivado) añade `<var>_t-k`; desde el segundo
  paso de pronóstico cada exógena se congela en su último valor («carry
  forward»). Limitación inherente y documentada en
  `doc/widgets/regressionmodel.rst`. `self.order = max(ar_order, exog_ar_order)`.
  `Warning.no_exog_variables` si no hay exógenas.
- `update_learner()` está sobrescrito con guarda `if learner is not None` (el
  heredado revienta sin learner conectado).
- **Sin fuga con huecos**: `fit_model` no usa `interp()` (interpola con el valor
  siguiente) y ordena la serie por tiempo (`in_time_order`). `RegressionForecaster`
  rellena los huecos de la serie y de las exógenas solo hacia delante
  (`fill_forward`); las filas sin objetivo no entrenan y su residuo queda vacío.
- `model_evaluation` de Orange3-Timeseries interpola la serie entera antes de
  ajustar: `_raw_values` busca la serie original en la llamada en curso y, si encaja
  fila a fila, ajusta con ella. Con huecos en el objetivo, `fittedvalues()` lanza un
  error para que la fila *in-sample* salga «err»: los valores ajustados son más
  cortos que la serie y `_score_vector` se detendría con un `IndexError` (a VAR le
  pasa lo mismo, y es de Orange3-Timeseries: no se toca).
- El `RuntimeWarning: subclassing of widget classes is deprecated` viene de
  `OWBaseModel`; no es nuestro.

### Constructor de Variables Temporales (`owtimefeatures.py`, `OWTimeFeatures`)

- Reescritura del *Time Features Constructor* de TimeFeatures-Orange (créditos en
  `NOTICE` y en las cabeceras). Todo el cálculo está fuera del widget, sin Qt:
  - `expressions.py`: analizador propio (nada de `eval` ni `ast`) que traduce el
    texto a una lista cerrada de operaciones; nombres, dependencias, ciclos y
    mensajes de error por variable (`analyze`). Lo usan los dos widgets.
  - `timefeatures.py`: ventanas vectorizadas (van Herk: cada ventana es el final de
    un bloque más el principio del siguiente; sin restar sumas acumuladas, por
    precisión), `add_features`, lectura y escritura de la tabla de definiciones.
- Signo: negativo es pasado. Ventana [t+inf, t+sup] con los dos extremos, sin
  contar los que faltan; sin datos, NaN (también `count`); `sd` poblacional.
- Entradas «Data» y «Variable Definitions»: los nombres son los del original, para
  que sus `.ows` conserven los enlaces (`replaces`). No los cambies.
- Cada variable lleva un `TimeFeature` en `compute_value`: solo texto y variables,
  nunca datos. Orange convierte las tablas por bloques y `compute_value` no ve las
  filas vecinas, así que `_source_table` busca la tabla completa en las llamadas en
  curso (`_ArrayConversion.get_columns`, importada con protección: sin ella se
  calcula con lo que llegue). Si Orange cambia eso, lo detecta
  `prueba_fallos_del_original`.
- Las variables de origen que no están en la tabla (una componente de PCA, otro
  constructor) se calculan para toda la tabla en **otro hilo** y una vez por
  conversión (`_derived_columns`). No lo hagas en el mismo hilo: la caché de Orange
  para `SharedComputeValue` tiene como clave la tabla entera aunque solo guarde un
  bloque, y devuelve valores de otras filas sin avisar.
- Si lo que llega no es el bloque sino otra tabla hecha con sus filas (imputación con
  modelo), `_rows_by_id` las busca en el bloque por `ids`. Con `ids` repetidos decide
  por el orden; si aun así hay varias posibles y no dan el mismo valor,
  `RepeatedRowsError`. Nunca calcules con las que llegan como si fueran la tabla.
- `Graph.reach` incluye siempre la fila 0: los valores intermedios de
  `shift(shift(x,7),-7)` están en otras filas.
- Con datos nuevos calcula solo; al editar, espera a «Aplicar». Calcula en un hilo
  con `ReleasingConcurrentMixin` (`widgets/_concurrent.py`, fichero común: borra cada
  `TaskState` con su resultado cuando acaba su hilo) y el botón pasa a «Cancelar».
- Ajuste `definitions`: lista de diccionarios `{name, expression, meta}`
  (`settings_version = 4`; hasta la 3 son del original, que `migrate_settings`
  convierte). Las que llegan por la tabla no se guardan.

### Grafo de Dependencias de Variables (`owdependencygraph.py`, `OWDependencyGraph`; `dependencies.py`)

- Entrada «Variable Definitions». `dependencies.py` (sin Qt) saca el grafo con
  `analyze`, agrupa los retardos y coloca los nodos en columnas. Ninguna flecha
  pasa por detrás de un nodo ajeno: cruza las columnas por huecos reservados
  (`layout`, `Route`), que comparten las que salen de la misma variable.
- Dibujo propio con `QGraphicsScene`. `graph_name = "export_scene"`: una propiedad
  que dibuja el grafo entero en otra escena, para guardar la imagen y el informe.
- La salida `Network` solo existe si Orange3-Network se importa.

## Estructura

- `orangecontrib/orange_gualbe_ts/`: `models.py`, `expressions.py`,
  `timefeatures.py`, `dependencies.py`, `widgets/` (widgets, `_concurrent.py` e
  `icons/`) y `tutorials/` (los ejemplos, generados).
- `doc/`: fuentes Sphinx; HTML en `orangecontrib/orange_gualbe_ts/_help/html`
  (ignorado en git). No la confundas con `docs/`, la web del manual.
- `_manuales.py` (en el paquete, común): añade el manual al menú Help → Add-on User
  Manuals. Lo llama `widgets/__init__.py` con `registra(NAME)`.
- `README.md`: en inglés y español, con el formato común
  (`../orange-hub/conocimiento/presentacion.md`; lo comprueba `probar.sh`). Lo de
  construir, probar y publicar está en `DESARROLLO.md`; el detalle de cada widget, en su
  ayuda y en el manual.
- `assets/`: la cabecera del README (`python3 assets/cabecera.py`, común), los esquemas y
  las capturas (`python assets/generar_imagenes.py --capturas`) y los scripts de los
  ejemplos. El README solo usa `banner.svg` y `flujo.svg`; los demás esquemas, el manual.
- `manual/` y `docs/`: el manual de usuario (ver abajo). No viajan en el paquete.
- `tests/`: uno por widget o núcleo. Importan primero `comun.py`, que usa el código
  del repo, aísla los ajustes de los widgets y fija los bloques de conversión en
  5000 filas en las dos apps.
  - `test_timefeatures.py`: cálculo del Constructor, frente a implementaciones
    ingenuas.
  - `test_widgets.py`: Constructor y Grafo, y el flujo con Form Timeseries,
    Lag/Lead y Predicción.
  - `test_lagvariables.py`: Lag/Lead frente a `pandas.shift`, orden del tiempo,
    Data Sampler real, avisos y ajustes al reabrir.
  - `test_regressionmodel.py`: Predicción frente a un cálculo a mano, sin fuga
    (también con huecos y dentro de `model_evaluation`), learner, avisos, ajustes y
    Data Sampler real.
  - `test_manuales.py` (común): la entrada del menú Help, con la ventana real de Orange.
  - `test_ejemplos.py`: abre los ejemplos y contrasta lo que dicen sus notas.
    `comprobar_wheel_ejemplos.py <whl>` los abre desde el wheel (no lo pasa `probar.sh`).

## Ejemplos (Help → Example Workflows)

Cinco `.ows` con sus datos en `tutorials/`. No los edites a mano ni desde el lienzo: se
describen en `assets/generar_ejemplos.py` y se rehacen con el Python de **Orange.app**
(los guardados con la 3.41 no valdrían para la 3.40). Sus cifras están en las notas del
lienzo, en `test_ejemplos.py` y en el manual: si cambia una, cambian las tres.

## Manual de usuario (`manual/`: PDF; `docs/`: web)

- El Word solo se queda en este equipo (`*.docx`, en `.gitignore`): de él sale el PDF y con
  él se compara la web. No lo subas ni lo pongas en las descargas.
- Todo el texto está en `manual/fuentes/contenido.py`, junto con `VERSION` y `FECHA`.
  `maqueta.py` lo pasa a Word y `manual_web.py` a HTML. Cada widget añade en la web su
  `.rst` de `doc/`: si cambia la ayuda, rehaz la web.
- Los flujos resueltos de `manual/ejercicios/` y las cifras salen de `ejercicios.py`; los
  gráficos, de `graficos.py`.
- Para rehacerlo, los pasos están en la cabecera de `manual/fuentes/crear.sh`; con `web`
  como segundo argumento solo rehace `docs/`. Después, `comprobar.py` en las dos apps:
  abre cada flujo desde el zip que se descarga y compara sus cifras. `probar.sh` no
  comprueba el manual. Las capturas y los `ejN.json` no se guardan: se rehacen en minuto y
  medio. `ejercicios.py` reescribe además los `.ows` de `manual/ejercicios/`; descártalos
  si solo cambia la posición de las ventanas.
- No edites a mano `docs/` (se borra y se regenera) ni `manual/fuentes/web/`: es el
  generador común, copiado de fs. Los cambios se piden a la sesión de fs y se vuelve a
  copiar la carpeta entera.
- GitHub Pages sirve `docs/` desde `main` en https://gualbe.github.io/orange_gualbe_ts/ y
  lo actualiza con cada push.

## Pruebas

```bash
../orange-hub/scripts/probar.sh .            # humo + tests/test_*.py + ayuda + paquete
../orange-hub/scripts/probar.sh . --rapido   # solo humo y tests, en Orange.app
```

Cada `tests/test_*.py` es un script ejecutable con el Python de Orange que sale con
código distinto de 0 si algo falla. `probar.sh` solo los pasa en Orange.app: pásalos
también con `/Applications/Orange-Gualbe.app/Contents/MacOS/python`. Para el flujo completo, alimentar con la salida
real de «Form Timeseries» y probar `orangecontrib.timeseries.functions.model_evaluation()`
con una mezcla de ARIMA, VAR y `RegressionForecaster`.

## Ficheros comunes con los otros add-ons

Iguales en todos salvo el nombre del paquete: `.github/workflows/publish.yml`,
`.gitignore`, `LICENSE`, `_manuales.py`, `tests/test_manuales.py`, `assets/cabecera.py`,
`doc/conf.py` (salvo idioma y estáticos), la estructura de
`pyproject.toml`, la cabecera de `widgets/__init__.py` (`WIDGET_HELP_PATH`),
`widgets/_concurrent.py` (copia del de toolbox), `assets/ejemplos_lienzo.py`,
`tests/comprobar_wheel_ejemplos.py`, la primera parte de `tests/test_ejemplos.py` y
`manual/fuentes/web/` (copia del de fs). Si un cambio toca uno de ellos, dilo en el
informe a la coordinadora.
`../orange-hub/scripts/comparar.sh <ruta>` muestra cuánto difiere.

## Cierre obligatorio de cada mantenimiento

Skill `orange-release`. En resumen: pruebas en verde → `version` en
`pyproject.toml` (parche para correcciones, menor para funciones nuevas) →
sección `## X.Y.Z (AAAA-MM-DD)` en `CHANGELOG.md` → si cambia un widget, su ayuda, el
README (y las imágenes), los ejemplos y el manual → commit en `main` («Descripción (X.Y.Z)») →
`../orange-hub/scripts/publicar.sh .` (push, release `vX.Y.Z`, CI a PyPI e
instalación en Orange.app y Orange-Gualbe.app). Los cambios que solo afectan al
repo (DESARROLLO.md, CLAUDE.md, CHANGELOG, manual) no necesitan versión nueva. Las notas
de instalación mencionan `pip install Orange3-Timeseries orange_gualbe_ts`.

## Pendientes conocidos

- Falta la comprobación visual del usuario en el lienzo (Form Timeseries + los
  cuatro widgets + Model Evaluation, incluido el orden exógeno).
- Un `.ows` del add-on TimeFeatures se abre con los widgets nuevos, pero sin sus
  definiciones: están en un pickle que solo se puede leer con aquel instalado. El
  widget lo avisa si el título sigue siendo el del original.
- Mejora natural si se pide: entrada «Exogenous data» (como ARIMA) para dar valores
  futuros reales de las exógenas en vez del «carry forward».
- Ideas de widgets: relleno/interpolación de huecos, variables de calendario (día de
  la semana, festivos…).
