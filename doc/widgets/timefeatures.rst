.. _constructor de variables temporales:

Constructor de Variables Temporales
===================================

Crea variables nuevas a partir de **expresiones** que, además de los valores
de cada fila, pueden usar los de las filas anteriores o posteriores: retardos,
adelantos y medias, sumas, extremos o desviaciones en una ventana.

Descripción
-----------

Cada variable nueva se define con un nombre y una expresión, por ejemplo
``mean(Ventas, -6, 0)`` (media de las últimas siete filas) o
``Ventas / shift(Ventas, -7) - 1`` (cambio respecto a hace siete filas). Las
definiciones se acumulan en una lista y se calculan juntas al pulsar
**"Aplicar"** o cuando llegan datos nuevos.

Los desplazamientos se cuentan en **filas**, no en unidades de tiempo: la tabla
debe estar ordenada y, si faltan instantes, conviene completarlos antes.

Entradas
--------

- **Data**: cualquier tabla. Si es una serie temporal (la salida de **Form
  Timeseries**, por ejemplo), la salida también lo es y conserva su variable
  temporal.
- **Variable Definitions** (opcional): tabla con las columnas ``Variable`` y
  ``Expression``; vale una leída de un fichero. Sus definiciones se añaden a la
  lista, en cursiva y sin poder editarse, mientras la tabla esté conectada. Para
  modificar una, duplícala. Las filas sin expresión (o con ``nan``) son
  variables originales y no se calculan.

Salidas
-------

- **Data**: los datos de entrada con las variables nuevas detrás de los
  atributos (o en los metadatos, si se marca **"Guardar como meta"**). Se
  conservan la variable objetivo y los metadatos.
- **Variable Definitions**: tabla con las variables originales y la expresión de
  las nuevas. Si alguna se guarda como meta, lleva además una columna ``Meta`` que
  lo dice (``sí`` o ``no``) y que la entrada del mismo nombre entiende. Se conecta al **Grafo de Dependencias de Variables**, o se guarda
  en un fichero para usarla en otro Constructor.

Las variables nuevas saben recalcularse: si se aplica un modelo a una tabla que no
las tiene (con **Predictions**, por ejemplo), se calculan con las filas de esa tabla,
también si entre medias hay una PCA, una imputación u otro Constructor. Hay tres
casos en los que conviene pasar antes la tabla nueva por un Constructor con las
mismas definiciones (guarda la salida *Variable Definitions* y conéctala a su
entrada del mismo nombre):

- **Variables que usan el objetivo** (por ejemplo, ``shift(Ventas, -7)`` si se
  predice ``Ventas``), con **Predictions**. Ese widget quita la variable objetivo
  de la tabla antes de aplicar el modelo, así que esas variables se quedan sin
  datos y las predicciones salen casi iguales en todas las filas, **sin ningún
  aviso**. Si la tabla ya llega con ellas calculadas, no ocurre.
- **Filas sueltas.** La tabla tiene que llegar entera y en orden. Al predecir una
  sola fila no hay filas anteriores de las que tomar los retardos, y faltan o se
  calculan sin ellas.
- **Filas repetidas** (una muestra con reemplazo de **Data Sampler**, o tablas que
  se solapan unidas con **Concatenate**), si además el modelo imputa los datos que
  faltan con otro modelo. A veces no se puede saber cuáles son las vecinas de cada
  copia: entonces sale un error que lo explica, en vez de un valor dudoso.

La lista de definiciones
------------------------

- **"Nueva"**, **"Duplicar"**, **"Eliminar"** y **"Vaciar lista"** cambian la
  lista. Al elegir una definición se puede editar debajo.
- **"Insertar"** escribe en la expresión una variable o una función. Si hay
  texto seleccionado, la función lo toma como primer argumento.
- La columna **Estado** dice qué variables usa la definición y en qué filas, o
  por qué no se puede calcular.

Una variable con errores no impide calcular las demás. El widget avisa también
de las que salen sin ningún valor, y del motivo.

Una definición puede usar otras de la lista, **en cualquier orden**. No puede
depender de sí misma, ni directamente ni a través de otras.

Expresiones
-----------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Elemento
     - Qué admite
   * - **Operadores**
     - ``+``, ``-``, ``*``, ``/``, ``//`` (división entera), ``%`` (resto) y
       ``**`` (potencia), con paréntesis y las mismas prioridades que en Python.
   * - **Comparaciones**
     - ``<``, ``<=``, ``>``, ``>=``, ``==``, ``!=``, ``and``, ``or``, ``not``.
       El resultado es 1 o 0. También ``a if condición else b``.
   * - **Funciones**
     - ``abs``, ``int``, ``float``, ``pow``, ``round``, ``sqrt``, ``exp``,
       ``log`` (natural, o ``log(x, base)``), ``log2``, ``log10``, ``log1p``,
       ``expm1``, ``sin``, ``cos``, ``tan``, ``asin``, ``acos``, ``atan``,
       ``atan2``, ``sinh``, ``cosh``, ``tanh``, ``hypot``, ``floor``, ``ceil``,
       ``degrees``, ``radians``, y ``min(x, y)`` y ``max(x, y)`` para comparar
       valores de la misma fila.
   * - **Constantes**
     - Números con punto decimal, ``pi`` y ``e``.

Una expresión solo puede contener estos elementos: no ejecuta código, aunque
venga en un flujo o en una tabla de otra persona.

**Nombres de las variables.** Los caracteres que no sean letras, dígitos o
``_`` se escriben como ``_``: ``PM2.5`` es ``PM2_5``, y un nombre que empieza
por un dígito lleva ``_`` delante. También vale el nombre exacto entre acentos
graves (```PM2.5```). Hace falta si dos variables quedarían con el mismo nombre.

**Variables categóricas.** Si todos sus valores son números, se usan como tales.
Las demás, y las de texto, se pueden comparar con un texto entre comillas
(``turno == "tarde"``) o contar.

Funciones temporales
--------------------

Los desplazamientos **negativos son pasado** y los **positivos, futuro**:
``shift(x, -1)`` es el valor de la fila anterior y ``shift(x, 1)``, el de la
siguiente.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Función
     - Resultado en la fila *t*
   * - ``shift(x, k)``
     - Valor de ``x`` en la fila *t + k*.
   * - ``sum(x, inf, sup)``
     - Suma de ``x`` en la ventana [*t + inf*, *t + sup*].
   * - ``mean(x, inf, sup)``
     - Media en la ventana.
   * - ``min``, ``max``
     - Mínimo y máximo en la ventana.
   * - ``sd(x, inf, sup)``
     - Desviación típica **poblacional** (divide entre *n*) en la ventana.
   * - ``count(x, inf, sup)``
     - Cuántos valores hay en la ventana.
   * - ``shiftBatch(x, n)``
     - Genera *n* variables: de ``shift(x, -1)`` a ``shift(x, -n)``. Tiene que
       ser toda la expresión. Con el nombre ``lag``, las variables son
       ``lag_x_t-1`` … ``lag_x_t-n``.

La ventana incluye **los dos extremos**: ``mean(x, -2, 0)`` es la media de tres
filas y ``sum(x, -1, -1)`` es el valor de la fila anterior. ``inf`` no puede ser
mayor que ``sup``, y los dos tienen que ser números enteros.

El primer argumento puede ser cualquier expresión, incluida otra función
temporal: ``shift(mean(x, -6, 0), -7)`` es la media de la semana anterior.

Datos que faltan
----------------

- En las ventanas **no cuentan**: ``mean`` es la media de los valores que haya.
  Al principio y al final de la tabla se calcula con las filas disponibles. Si
  no hay ningún valor, el resultado es un dato que falta, también en ``count``.
- En el resto de operaciones, si falta un operando falta el resultado, también
  al comparar (``x > 3`` no es 0: falta). Como en Python, hay tres casos en los que
  el operando que falta no cuenta, porque el resultado no depende de él:

  - ``and`` y ``or`` se leen **de izquierda a derecha** y se paran en cuanto se
    sabe el resultado: si ``x`` es 1 y falta ``y``, ``x or y`` es 1, pero
    ``y or x`` falta.
  - En ``a if condición else b`` solo cuentan la condición y la rama elegida.
  - ``x ** 0`` y ``1 ** x`` son 1, aunque falte ``x``.
- Una operación sin resultado (dividir entre cero, el logaritmo de un número
  negativo, un número demasiado grande) da un dato que falta.

Notas importantes
-----------------

- Una variable con desplazamientos positivos usa el **futuro**. Como atributo de
  un modelo de pronóstico daría resultados engañosos.
- El cálculo se hace en segundo plano: mientras dura, el botón pasa a
  **"Cancelar"**. El tiempo no depende del tamaño de las ventanas.
- Para generar retardos de muchas variables a la vez también está
  **Variables Lag/Lead**.

Flujos del add-on TimeFeatures
------------------------------

Este widget sustituye al *Time Features Constructor* del add-on TimeFeatures y
entiende sus expresiones y sus tablas de definiciones. Un flujo hecho con aquel
se abre con este widget, ya conectado, si TimeFeatures no está instalado, pero
**con la lista de definiciones vacía**: se guardaron en un formato que solo puede
leer el add-on original. **No lo guardes encima del original**, o se perderán. El
widget avisa si lo reconoce, pero solo puede hacerlo por el título: no lo hará si
le habías cambiado el nombre en el flujo. Para recuperarlas, abre el flujo con TimeFeatures,
guarda la salida *Variable Definitions* en un fichero y conéctalo a la entrada
del mismo nombre.

Los resultados coinciden, con dos excepciones:

- Donde el original se equivocaba: espacios tras las comas, ventanas de una sola
  fila, valores futuros cada 5000 filas y variables aplicadas a otra tabla.
- Al comparar un dato que falta. Para el original ``x > 0`` era 0, así que
  ``x if x > 0 else y`` daba ``y``; aquí el resultado falta. Con ``min(x, y)`` y
  ``max(x, y)`` dependía del orden de los argumentos; aquí también falta.
