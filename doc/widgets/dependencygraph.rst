.. _grafo de dependencias de variables:

Grafo de Dependencias de Variables
==================================

Dibuja **de qué variables depende cada variable** de una tabla de definiciones,
y en qué instantes. Sirve para entender o revisar las variables creadas con el
**Constructor de Variables Temporales**.

Entradas
--------

- **Variable Definitions**: la salida del mismo nombre del **Constructor de
  Variables Temporales**, o cualquier tabla con las columnas ``Variable`` y
  ``Expression`` (por ejemplo, leída de un fichero). Las variables originales no
  llevan expresión, o llevan ``nan``.

Salidas
-------

- **Network**: el grafo completo, como red dirigida, para los widgets del add-on
  **Network**. Solo aparece si Orange3-Network está instalado; el resto del
  widget funciona igual sin él. Si lo instalas después que este add-on y la salida
  no aparece, inicia Orange una vez con la opción ``--force-discovery``.

Cómo leer el grafo
------------------

Las variables originales están a la izquierda, con los extremos redondeados; las
derivadas, a la derecha, en rectángulos con su expresión. Cada flecha va **de la
variable que se usa a la que se calcula**, y su etiqueta dice en qué filas:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Etiqueta
     - Significado
   * - ``t``
     - La misma fila.
   * - ``t-1, t-5``
     - Las filas 1 y 5 anteriores.
   * - ``t-24…t-1``
     - Todas las filas entre esas dos, una a una.
   * - ``mean [t-24, t]``
     - La media de esa ventana.

Las flechas que saltan columnas las cruzan por los huecos entre variables, sin pasar
por detrás de ninguna; las que salen de una misma variable comparten recorrido
hasta separarse.

Un borde rojo discontinuo señala una definición con errores, también las que
dependen de sí mismas. El aviso del widget da el motivo.

Uso
---

- **Pincha una variable** para resaltar, en azul, aquellas de las que depende y,
  en naranja, aquellas a las que alimenta, también a través de otras. El panel
  de la izquierda las enumera; sus nombres son enlaces. Pincha en el fondo para
  quitar la selección.
- **Busca** una variable escribiendo su nombre en el desplegable.
- **Acerca o aleja** con la rueda, un pellizco o los botones, y **arrastra**
  para moverse. Doble clic en el fondo, o **"Ajustar"**, muestra el grafo
  completo.
- **"Agrupar los retardos de cada variable"** reúne en un solo nodo los retardos
  de una misma variable que ninguna otra usa, a partir de cuatro. Doble clic en
  el grupo lo despliega. Así se leen también los grafos con cientos de variables.
- **"Mostrar los retardos en las flechas"** quita o pone las etiquetas.

Los botones de la barra de estado guardan el grafo completo como imagen y lo
añaden al informe, con la selección que haya.
