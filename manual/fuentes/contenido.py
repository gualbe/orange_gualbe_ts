# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
"""Texto del manual de usuario, común al Word y a la web. Las cifras salen de los
ejN.json que deja ejercicios.py.

``contenido(m, imagenes)`` lo escribe entero, sin portada ni índice. ``m`` pone las piezas
(``h1``, ``parrafo``, ``tabla``…): el módulo maqueta, para el Word, o ManualWeb, de
manual_web.py, para la web."""
import json
import os

from recetas import RECETAS

VERSION, FECHA = "0.5.0", "Diciembre de 2026"
TITULO = "Manual de usuario de orange_gualbe_ts"


def n(x, d=1):
    """Número con coma decimal; quita los ceros que sobran a los enteros."""
    if x in ("?", "err"):
        return x
    return f"{float(x):.{d}f}".replace(".", ",").replace("-", "−")


def corto(x, d=2):
    t = n(x, d)
    return t.rstrip("0").rstrip(",") if "," in t else t


def dia(iso):
    a, m, d = iso.split("-")
    return f"{int(d)}/{int(m)}/{a}"


def contenido(m, imagenes):
    h1, h2, h3, parrafo, lista, pasos = m.h1, m.h2, m.h3, m.parrafo, m.lista, m.pasos
    tabla, aviso, figura, leyenda = m.tabla, m.aviso, m.figura, m.leyenda
    codigo, fichas, datos_ejercicio, GRIS = m.codigo, m.fichas, m.datos_ejercicio, m.GRIS

    def img(nombre):
        return os.path.join(imagenes, nombre + ".png")

    def ej(numero):
        with open(os.path.join(imagenes, f"ej{numero}.json")) as f:
            return json.load(f)

    def ejercicio(numero, titulo, minutos, nivel, datos, aprendes):
        h2(f"Ejercicio {numero}. {titulo}" if numero else titulo, pagina=True)
        datos_ejercicio(("Nivel", nivel), ("Tiempo", minutos), ("Datos", datos),
                        ("Resuelto", f"ejercicio{numero}.ows" if numero
                         else "ejercicio9_reto.ows"))
        aviso("objetivo", aprendes)

    E1, E2, E3, E4, E5, E6, E7, E8, E9 = (ej(i) for i in range(1, 10))

    # --- 1 -------------------------------------------------------------------------
    h1("1. Qué puedes hacer con este add-on")
    parrafo("**orange_gualbe_ts** añade a Orange cuatro widgets para trabajar con datos que "
            "cambian en el tiempo: ventas diarias, consumo eléctrico, visitantes, medidas "
            "de un sensor… Los encontrarás en la categoría «Utilidades de Series "
            "Temporales».")
    fichas([
        (img("icono_owlagvariables"), "Variables Lag/Lead",
         "Pone al lado de cada fila los valores anteriores o posteriores de una variable. Es "
         "el primer paso para que cualquier modelo de Orange aprenda del pasado."),
        (img("icono_owtimefeatures"), "Constructor de Variables Temporales",
         "Crea variables escribiendo expresiones: medias móviles, cambios, máximos, "
         "recuentos, alertas… sin programar."),
        (img("icono_owdependencygraph"), "Grafo de Dependencias de Variables",
         "Dibuja de qué depende cada variable que has creado y en qué instantes. Sirve para "
         "revisar tu trabajo y para explicarlo."),
        (img("icono_owregressionmodel"), "Predicción vía Regresión",
         "Pronostica el futuro de una serie con el modelo de regresión que tú elijas, y te "
         "deja compararlo con ARIMA y VAR.")])
    h2("Cómo encajan entre sí")
    figura(img("flujo"), 13.2, "Un flujo con los cuatro widgets (rodeados con línea "
           "discontinua) junto a los de Orange y Orange3-Timeseries.")
    parrafo("Hay dos caminos, y en los ejercicios recorrerás los dos:")
    lista("**Preparar variables y usar los modelos de siempre.** Creas retardos, medias o "
          "indicadores con «Variables Lag/Lead» o con el «Constructor de Variables "
          "Temporales» y entrenas cualquier modelo de Orange (ejercicios 2 a 6).",
          "**Pronosticar directamente la serie.** Conectas la serie y un modelo a "
          "«Predicción vía Regresión» y obtienes los próximos valores (ejercicios 7 a 9).")
    h2("Qué camino te conviene")
    tabla(["Quieres…", "Usa", "Ejercicio"], [
        ["Ver el valor de ayer al lado del de hoy", "«Variables Lag/Lead»", "2"],
        ["Predecir el valor de mañana con un modelo de Orange",
         "«Variables Lag/Lead» y «Test and Score»", "3"],
        ["Medias móviles, cambios, alertas", "«Constructor de Variables Temporales»",
         "4 y 5"],
        ["Entender o explicar unas variables ya creadas",
         "«Grafo de Dependencias de Variables»", "5"],
        ["Aplicar las mismas variables a otros datos",
         "«Constructor…» y «Variable Definitions»", "6"],
        ["Saber cómo seguirá la serie varios días", "«Predicción vía Regresión»", "7"],
        ["Elegir el mejor modelo de pronóstico",
         "«Predicción vía Regresión» y «Model Evaluation»", "8 y 9"]],
        [7.0, 7.4, 2.2], centradas=(2,))

    # --- 2 -------------------------------------------------------------------------
    h1("2. Instalación y primeros pasos")
    h2("Instalar el add-on")
    parrafo("Necesitas **Orange 3.32 o posterior**. El add-on **Orange3-Timeseries** es "
            "obligatorio, pero se instala solo.", seguido=True)
    pasos("En Orange, abre el menú «Options» → «Add-ons…».",
          "Pulsa «Add more…», escribe `orange_gualbe_ts` y acepta.",
          "Marca su casilla en la lista y pulsa «OK».",
          "Cuando termine, **reinicia Orange**. Verás la categoría «Utilidades de Series "
          "Temporales» en el panel de widgets.")
    parrafo("Si prefieres la línea de comandos, usa el Python con el que se ejecuta "
            "Orange:", seguido=True)
    codigo("pip install Orange3-Timeseries orange_gualbe_ts")
    aviso("consejo", "Para actualizarlo más adelante, vuelve a «Options» → «Add-ons…»: si hay "
          "una versión nueva, aparece junto a la instalada.")
    h2("La carpeta de ejercicios")
    parrafo("Con el manual viene la carpeta `ejercicios`. Cópiala entera donde quieras, sin "
            "separar los ficheros: los flujos resueltos buscan los datos **en su misma "
            "carpeta**.")
    tabla(["Fichero", "Qué contiene"], [
        ["`heladeria.csv`", f"{E1['filas']} días (2024 y 2025) de una heladería: "
         "temperatura, euros de publicidad, si es festivo y ventas."],
        ["`heladeria_playa.csv`", f"{E6['filas']} días de otra tienda, desde el 1/6/2025, con "
         "las mismas columnas."],
        ["`mini.csv`", "Diez días de ventas, uno sin dato. Cabe en la pantalla y las cuentas "
         "se pueden hacer a mano."],
        ["`turistas.csv`", "168 meses (2012 a 2025) de turistas en una ciudad, en miles, con cuatro "
         "meses sin dato."],
        ["`definiciones.tab`", "Las variables del ejercicio 6, guardadas para reutilizarlas."],
        ["`ejercicio1.ows` … `ejercicio9_reto.ows`", "Los flujos ya resueltos. Se abren con "
         "«File» → «Open»."]], [5.2, 11.4])
    aviso("nota", "Todos los datos son **simulados** para este manual: la heladería y la "
          "ciudad no existen. A cambio, sabemos qué hay dentro de ellos y podemos comprobar "
          "si los modelos lo encuentran.")
    aviso("consejo", "Al abrir los flujos resueltos de los ejercicios **2 y 3**, abre «Variables "
          "Lag/Lead» y pulsa «Aplicar»: hasta entonces no hay resultados. El **8** y el "
          "**reto** se calculan solos, pero tardan unos segundos.")
    h2("Los flujos de ejemplo del add-on")
    parrafo("Desde la versión 0.4.0, el add-on trae **cinco flujos de ejemplo**. No hay que "
            "copiar nada: en Orange, abre el menú «Help» → «Example Workflows» y busca los que "
            "empiezan por «Utilidades de Series Temporales». Llevan sus datos dentro y notas en "
            "el lienzo que dicen qué mirar.", seguido=True)
    tabla(["N.º", "Ejemplo", "Qué enseña", "En este manual"], [
        ["1", "Retardos y adelantos", "Las ventas de ayer y de mañana, en cada fila",
         "Ejercicio 2: mismos datos y operaciones"],
        ["2", "Indicadores y su grafo", "Una alerta de ventas flojas y de qué depende",
         "Ejercicio 5: mismos datos, con cuatro de sus variables"],
        ["3", "Pronóstico a 14 días", "Cuánto cambia el pronóstico con T = 7 y con T = 1",
         "Ejercicio 7, solo con los datos desde septiembre de 2025"],
        ["4", "¿Qué modelo acierta más?", "Una regresión con y sin exógenas, y un ARIMA",
         "Ejercicio 8: mismos datos, con 20 pruebas en vez de 50"],
        ["5", "Aplicar a datos nuevos", "Un modelo ajustado con 2024 predice 2025",
         "Ejercicio 6: la misma trampa, con una sola tienda"]],
        [1.1, 4.4, 5.6, 5.5], cuerpo=9, centradas=(0,))
    aviso("nota", "En los ejemplos 3, 4 y 5 las cifras no coinciden con las de los ejercicios, "
          "porque cambian los datos o el número de pruebas. En el 1, empieza por pulsar "
          "«Aplicar» en «Variables Lag/Lead».")
    h2("Cómo leer este manual")
    lista("Orange está en inglés y este add-on en español: los nombres aparecen **tal como "
          "los verás en pantalla**, en «este color».",
          "Lo que tienes que escribir va `en esta letra`. Cópialo igual, con comas y "
          "paréntesis; las mayúsculas cuentan.",
          "“Conecta A → B” significa arrastrar desde el borde derecho del widget A hasta el "
          "borde izquierdo de B.",
          "Para **abrir un widget**, haz doble clic en él. Para ver su ayuda, pulsa **F1** o "
          "el botón «?» de su esquina inferior izquierda.",
          "**Este manual** se abre también desde Orange: menú «Help» → «Add-on User Manuals» → "
          "«Utilidades de Series Temporales». Es la versión web, así que hace falta conexión.",
          "Los decimales llevan coma en el texto, pero Orange usa **punto**: en las "
          "expresiones escribe `0.7`, no 0,7.")
    aviso("consejo", "Todo cambio en un widget de Orange se propaga a los que van detrás. En "
          "«Variables Lag/Lead» y en el «Constructor de Variables Temporales», en cambio, "
          "**lo que edites no sale hasta que pulses «Aplicar»**: así puedes preparar varias "
          "variables con calma.")

    # --- 3 -------------------------------------------------------------------------
    h1("3. Siete ideas para entenderlo todo")
    parrafo("Con estas siete ideas se entiende el resto del manual. Si ya trabajas con series "
            "temporales, pasa al capítulo 4.")
    h3("Serie temporal")
    parrafo("Una tabla en la que **el orden de las filas importa**, porque cada una es un "
            "instante: un día, una hora, un mes. En Orange, una tabla se convierte en serie "
            "cuando pasa por el widget «Form Timeseries», que apunta cuál es la columna de "
            "la fecha.")
    h3("La fila t")
    parrafo("Llamamos `t` a la fila que estamos mirando. `t-1` es la anterior y `t+1`, la "
            "siguiente. Todo se cuenta **en filas**: si tus datos son diarios, `t-7` es hace "
            "una semana; si son mensuales, hace siete meses.")
    h3("Retardo (lag) y adelanto (lead)")
    parrafo("Un _retardo_ trae a la fila actual un valor del pasado; un _adelanto_, uno del "
            "futuro. Sirven para que un modelo, que solo ve una fila cada vez, pueda "
            "relacionar unos días con otros.", seguido=True)
    figura(img("lag_lead"), 13.6, "El mismo valor (15) se desplaza en diagonal al crear "
           "retardos y adelantos.")
    h3("Ventana")
    parrafo("Un grupo de filas seguidas alrededor de `t`. La ventana de −6 a 0 son los "
            "últimos siete días, **con hoy incluido**; la de −7 a −1, los siete anteriores, "
            "sin hoy. Los números negativos son pasado y los positivos, futuro.")
    h3("Horizonte")
    parrafo("Cuántos pasos por delante quieres pronosticar. Predecir mañana (un paso) es más "
            "fácil que predecir dentro de dos semanas (catorce pasos).")
    h3("Variable exógena")
    parrafo("Una variable distinta de la que quieres predecir, pero que puede ayudar: la "
            "temperatura o la publicidad, si lo que predices son las ventas.")
    h3("Fuga temporal: el error más común")
    parrafo("Ocurre cuando el modelo aprende con información **que no tendrías en el momento "
            "de predecir**. El resultado parece estupendo y luego falla en la realidad. Hay "
            "dos formas de caer en ella:")
    lista("**Usar un adelanto como atributo.** Si quieres predecir las ventas de mañana, "
          "ninguna columna puede contener ya el valor de mañana (salvo que se conozca hoy, "
          "como un festivo del calendario).",
          "**Repartir los datos al azar** entre entrenamiento y prueba, como hace la "
          "validación cruzada. Con series, reparte **por fechas**.")
    figura(img("g_evaluacion"), 15.0, "Con series temporales, el reparto entre entrenamiento "
           "y prueba se hace por fechas.")

    # --- 4 -------------------------------------------------------------------------
    h1("4. Los cuatro widgets, uno a uno")
    parrafo("Este capítulo es la referencia de cada pantalla. Puedes leerlo ahora o ir "
            "directamente a los ejercicios y volver cuando te haga falta.")
    h2("Variables Lag/Lead")
    parrafo("**Entra** una serie temporal (la salida de «Form Timeseries») y **sale** la "
            "misma serie con las variables desplazadas añadidas. No borra ninguna columna.",
            seguido=True)
    figura(img("ej2_widget"), 8.8, "El widget Variables Lag/Lead con dos operaciones "
           "aplicadas.")
    leyenda("**Variables a considerar.** Elige una o varias. La fecha no aparece, porque es "
            "la que marca el orden.",
            "**Tamaño de la ventana (T).** Cuántas variables genera por cada una elegida: con "
            "T = 3 salen tres.",
            "**Dirección.** «Pasado (LAG)» crea `Ventas_t-1`, `Ventas_t-2`…; «Futuro (LEAD)» "
            "crea `Ventas_t+1`, `Ventas_t+2`…",
            "**Añadir operación a la lista.** Guarda la combinación y te deja preparar otra.",
            "**Lista de operaciones.** Todo lo que se va a generar.",
            "**Aplicar.** Hasta que no lo pulses, la salida no cambia.")
    parrafo("Ten en cuenta:", seguido=True)
    lista("Donde no hay dato (las primeras filas de un retardo, las últimas de un adelanto) "
          "queda un valor ausente, que Orange muestra como `?`.",
          "La variable **objetivo pasa a ser un atributo** más. Si después entrenas un "
          "modelo, vuelve a elegir el objetivo con «Select Columns».",
          "Dos operaciones con la misma variable y dirección se unen, y vale la T mayor.",
          "El desplazamiento sigue **el orden del tiempo**, aunque las filas lleguen "
          "desordenadas.")

    h2("Constructor de Variables Temporales", pagina=True)
    parrafo("**Entra** cualquier tabla, sea o no una serie, y **sale** con las variables que "
            "definas. Cada variable es un nombre y una expresión.", seguido=True)
    figura(img("ej4_widget"), 11.4, "El Constructor con cinco variables definidas.")
    leyenda("**Definiciones de variables.** La lista. La columna «Estado» dice qué usa cada "
            "una y en qué filas, o por qué no se puede calcular.",
            "**Nueva**, «Duplicar», «Eliminar» y «Vaciar lista».",
            "**Nombre** de la variable elegida. Con «Guardar como meta» se guarda aparte y "
            "los modelos no la usan.",
            "**Expresión.** Se comprueba mientras escribes.",
            "**Insertar.** Escribe por ti una variable o una función.",
            "**Detalle.** Lo que hace la expresión o, en rojo, el error.",
            "**Aplicar.** Mientras calcula, el botón pasa a «Cancelar».")
    h3("Funciones temporales")
    parrafo("Miran a otras filas. `inf` y `sup` son los dos extremos de la ventana, y los "
            "dos cuentan.", seguido=True)
    tabla(["Función", "Resultado en la fila t"], [
        ["`shift(x, k)`", "El valor de x en la fila t + k. Con k = −1, el de ayer."],
        ["`mean(x, inf, sup)`", "La media de la ventana."],
        ["`sum(x, inf, sup)`", "La suma."],
        ["`min(x, inf, sup)`, `max(x, inf, sup)`", "El mínimo y el máximo."],
        ["`sd(x, inf, sup)`", "La desviación típica poblacional: cuánto varía."],
        ["`count(x, inf, sup)`", "Cuántos valores hay, sin contar los que faltan."],
        ["`shiftBatch(x, n)`", "Genera n variables de una vez: de t−1 a t−n. Tiene que ser "
         "toda la expresión."]], [6.4, 10.2])
    figura(img("ventanas"), 13.4, "Qué filas usa cada función. Las que faltan (?) no cuentan "
           "en las ventanas.")
    h3("Todo lo demás que puedes escribir")
    tabla(["Elemento", "Ejemplos"], [
        ["Operaciones", "`+` `-` `*` `/`, `//` (división entera), `%` (resto), `**` "
         "(potencia) y paréntesis"],
        ["Comparaciones", "`Ventas > 100`, `Festivo == \"sí\"`, con `and`, `or` y `not`. Dan "
         "1 o 0"],
        ["Condición", "`1 if Ventas > 100 else 0`"],
        ["Funciones de fila", "`round(x, 1)`, `abs(x)`, `sqrt(x)`, `log(x)`, `exp(x)`, "
         "`max(x, y)`, `sin(x)`…"]], [4.0, 12.6])
    lista("Una definición puede **usar otras de la lista**, en cualquier orden.",
          "Si el nombre de una columna tiene espacios o signos, se escriben como `_`: "
          "PM2.5 es `PM2_5`. También lo puedes insertar desde «Variable…».",
          "Fuera de las ventanas, si falta un dato falta el resultado.",
          "Las expresiones solo calculan: **no ejecutan código**, aunque vengan en un flujo de "
          "otra persona.")

    h2("Grafo de Dependencias de Variables", pagina=True)
    parrafo("**Entra** la salida «Variable Definitions» del Constructor. Dibuja las variables "
            "originales a la izquierda y las tuyas a la derecha; cada flecha va **de la que "
            "se usa a la que se calcula**.", seguido=True)
    figura(img("ej5_grafo_sel"), 15.6, "El grafo con la variable alerta elegida.")
    leyenda("**Variable.** Escribe un nombre para buscarla, o pínchala en el dibujo.",
            "**Detalle.** Su expresión, de qué depende y a qué alimenta. Los nombres son "
            "enlaces.",
            "**Vista.** Agrupa los retardos y muestra u oculta las etiquetas de las flechas.",
            "**El dibujo.** Amplía con la rueda, muévete arrastrando y vuelve al conjunto con "
            "«Ajustar» o con doble clic en el fondo.")
    tabla(["Verás", "Significa"], [
        ["`t`", "Usa el valor de la misma fila"],
        ["`t-1, t-2`", "Usa esas dos filas anteriores"],
        ["`mean [t-7, t-1]`", "Usa la media de esa ventana"],
        ["Azul", "De qué depende la variable elegida"],
        ["Naranja", "A qué alimenta la variable elegida"],
        ["Borde rojo discontinuo", "La definición tiene un error"]], [6.0, 10.6])
    aviso("consejo", "El botón del disquete, en la barra inferior, guarda el grafo completo "
          "como imagen. Es una buena figura para un informe.")

    h2("Predicción vía Regresión", pagina=True)
    parrafo("**Entran** una serie con variable objetivo y un modelo de regresión (por su "
            "salida «Learner»). **Salen** el pronóstico, los valores ajustados, los residuos y "
            "el modelo, para compararlo en «Model Evaluation».", seguido=True)
    figura(img("ej7_widget"), 7.0, "Predicción vía Regresión con siete retardos y catorce "
           "pasos.")
    leyenda("**Name.** El nombre con el que aparecerá en las comparaciones. Si lo dejas "
            "vacío, se pone solo.",
            "**Orden autorregresivo (número de lags).** Cuántos valores anteriores de la "
            "serie ve el modelo. Lo llamaremos T.",
            "**Orden autorregresivo en variables exógenas.** Cuántos valores anteriores ve de "
            "las **demás** columnas. Con 0 no las usa. Lo llamaremos Tx.",
            "**Learner conectado.** El modelo que está usando.",
            "**Forecast steps ahead.** El horizonte: cuántos pasos pronostica.",
            "**Confidence intervals.** El nivel de confianza de la banda (95 % por defecto).")
    figura(img("prediccion"), 10.8, "Aprende de los T valores anteriores y pronostica paso "
           "a paso, apoyándose en cada predicción.")
    lista("**El intervalo es aproximado.** Se calcula con los errores del ajuste y se "
          "ensancha con la raíz del horizonte. Tómalo como una orientación.",
          "**Las exógenas se congelan.** Como nadie sabe la temperatura futura, a partir del "
          "segundo paso cada exógena mantiene su último valor. Ayudan sobre todo a un paso.",
          "**Si faltan datos**, se rellenan solo con el último valor anterior, nunca con los "
          "posteriores, para que no haya fuga temporal.")

    # --- 5 -------------------------------------------------------------------------
    h1("5. Ejercicios paso a paso")
    parrafo("Los ejercicios van de menos a más y cada uno usa lo aprendido en los anteriores. "
            "Todos acaban con un cuadro para **comprobar tu resultado**: si tus números "
            "coinciden, vas bien. Si te atascas, abre el flujo resuelto y compáralo con el "
            "tuyo.")
    tabla(["N.º", "Ejercicio", "Widgets del add-on", "Tiempo"], [
        ["1", "Cargar una serie y verla", "— (preparación)", "5 min"],
        ["2", "Retardos y adelantos", "Lag/Lead", "10 min"],
        ["3", "Un modelo para mañana", "Lag/Lead", "20 min"],
        ["4", "Primeras expresiones", "Constructor", "15 min"],
        ["5", "Indicadores de negocio y su grafo", "Constructor y Grafo", "20 min"],
        ["6", "Reutilizar variables y modelos", "Constructor", "20 min"],
        ["7", "Tu primer pronóstico", "Predicción", "10 min"],
        ["8", "¿Ayuda la publicidad? Comparar modelos", "Predicción", "25 min"],
        ["Reto", "Los turistas del próximo año", "Predicción", "20 min"]],
        [1.4, 7.6, 5.2, 2.4], centradas=(0, 3))
    aviso("nota", "Los tiempos son orientativos. Las cifras se obtuvieron con Orange 3.40 y "
          "Orange3-Timeseries 0.6.3; con otras versiones puede variar algún decimal, sobre "
          "todo en los modelos con azar, como «Random Forest».")

    # 5.1
    ejercicio(1, "Cargar una serie y verla", "5 min", "Inicial", "heladeria.csv",
              "Preparar una tabla para que Orange la trate como serie temporal y mirarla antes "
              "de hacer nada con ella. Es el arranque de casi todos los ejercicios.")
    figura(img("ej1_flujo"), 9.4, "El flujo del ejercicio 1.")
    pasos("Arrastra al lienzo el widget «File», ábrelo y elige `heladeria.csv` con el botón "
          "de la carpeta (1 en la figura siguiente).",
          "En la tabla de columnas, haz doble clic en la casilla «Role» de Ventas y elige "
          "«target» (2). Así dices qué quieres predecir.",
          "Pulsa «Apply» (3).",
          "Añade «Form Timeseries» y conéctalo: «File» → «Form Timeseries». Ábrelo y "
          "comprueba que está marcado «Select the column with date» y que la variable es "
          "Fecha.",
          "Conecta «Form Timeseries» → «Line Chart». Elige Ventas; pulsa «Add plot» y, en la "
          "gráfica nueva, elige Temperatura.",
          "Conecta también «Form Timeseries» → «Data Table» para ver los números.")
    figura(img("ej1_file"), 8.4, "El widget File con Ventas como objetivo (target).")
    figura(img("ej1_linea"), 15.6, "Ventas y temperatura suben en verano y bajan en invierno.")
    aviso("comprueba", [
        f"«Data Table» indica **{E1['filas']}** filas, del 1/1/2024 al 31/12/2025.",
        f"Las ventas van de **{n(E1['minimo'], 0)}** a **{n(E1['maximo'], 0)}**, con una media "
        f"de **{n(E1['media'])}**.",
        "Se ven dos patrones: uno anual, con el calor, y picos muy frecuentes que son los "
        "fines de semana."])
    aviso("mas", "Amplía el gráfico con la rueda del ratón hasta ver un solo mes. ¿Qué días se "
          "vende más? Lo aprovecharás en el ejercicio 7.")

    # 5.2
    ejercicio(2, "Retardos y adelantos", "10 min", "Inicial", "mini.csv",
              "Qué hace exactamente un retardo, por qué aparecen datos que faltan y cómo se "
              "acumulan operaciones. Con diez filas, lo puedes comprobar a ojo.")
    figura(img("ej2_flujo"), 12.6, "El flujo del ejercicio 2.")
    pasos("Carga `mini.csv` con «File» y conecta «File» → «Form Timeseries» → «Variables "
          "Lag/Lead» → «Data Table».",
          "Abre «Variables Lag/Lead» y elige Ventas en la lista.",
          "Pon «Tamaño de la ventana (T)» en **2**, deja «Pasado (LAG)» y pulsa «Añadir "
          "operación a la lista».",
          "Ahora pon T en **1**, elige «Futuro (LEAD)» y vuelve a pulsar «Añadir operación a "
          "la lista».",
          "Fíjate en el aviso amarillo de abajo: la salida aún no está al día. Pulsa "
          "«Aplicar».",
          "Abre «Data Table» y busca la fila del 4 de marzo.")
    figura(img("ej2_pendiente"), 7.6, "Antes de pulsar Aplicar, el widget avisa de que hay "
           "cambios pendientes.")
    parrafo("Este es el resultado completo. Sigue el valor 11, del 4 de marzo: aparece como "
            "“mañana” en la fila de arriba y como “ayer” en la de abajo.", seguido=True)
    tabla(["Fecha", "Ventas_t-2", "Ventas_t-1", "Ventas", "Ventas_t+1"],
          [[dia(f[0])] + [("**%s**" % v if v == "11" else v) for v in f[1:]]
           for f in E2["tabla"][1:]], [3.6, 3.0, 3.0, 3.0, 3.0], centradas=(0, 1, 2, 3, 4))
    aviso("comprueba", [
        "El widget dice “Aplicado: 3 variable(s) lag/lead generada(s)”.",
        "El 4/3/2026 vale **12, 15, 11, 18**: anteayer, ayer, hoy y mañana.",
        "El dato que falta el 8/3/2026 aparece también en las filas vecinas: por eso hay más "
        "interrogaciones de las que esperabas."])
    aviso("mas", "Añade otra operación de pasado con T = 4 y aplica. No salen seis retardos, "
          "sino cuatro: las operaciones iguales se unen y vale la T mayor.")

    # 5.3
    L, B, K = (E3["base"][k] for k in ("Linear Regression", "Random Forest", "Constant"))
    L2 = E3["festivo"]["Linear Regression"]
    ejercicio(3, "Un modelo para mañana", "20 min", "Medio", "heladeria.csv",
              "Convertir una serie en una tabla con la que aprende cualquier modelo de Orange, "
              "y evaluarlo **por fechas**, sin hacerte trampas.")
    parrafo("La pregunta es: _con lo que sé hoy al cerrar, ¿cuánto venderé mañana?_ El "
            "objetivo será `Ventas_t+1` y los atributos, lo de hoy y lo de días anteriores.",
            seguido=True)
    figura(img("ej3_flujo"), 15.6, "El flujo del ejercicio 3.")
    h3("Prepara las variables")
    pasos("Carga `heladeria.csv` y conecta «File» → «Form Timeseries» → «Variables "
          "Lag/Lead».",
          ["Añade estas tres operaciones y pulsa «Aplicar»:",
           "Ventas, T = 6, «Pasado (LAG)»: los seis días anteriores; con hoy, una semana.",
           "Publicidad, T = 1, «Pasado (LAG)»: el anuncio de ayer.",
           "Ventas, T = 1, «Futuro (LEAD)»: lo que queremos predecir."],
          "Conecta «Select Columns». Lleva `Ventas_t+1` a «Target» y Fecha a «Metas». El "
          "resto se queda en «Features».")
    figura(img("ej3_columnas"), 8.6, "Select Columns: el objetivo es el valor de mañana y la "
           "fecha no se usa para aprender.")
    h3("Separa el pasado del futuro")
    pasos("Conecta «Select Rows», pulsa «Add Condition» y escribe la condición: Fecha, «is "
          "below», 2025-07-01.",
          "Conecta «Select Rows» → «Test and Score». Esa línea lleva «Matching Data» a "
          "«Data»: el entrenamiento.",
          "Conecta otra vez los dos widgets. En la ventana de enlaces, une «Unmatched Data» "
          "con «Test Data»: la prueba.",
          "Conecta a «Test and Score» tres modelos: «Constant», «Linear Regression» y «Random "
          "Forest». En este último marca «Replicable training» para obtener siempre lo mismo.",
          "En «Test and Score» elige «Test on test data».", desde=4)
    figura(img("ej3_filas"), 9.6, "Select Rows reparte los datos por fecha.")
    figura(img("ej3_test"), 14.6, "Test and Score con los tres modelos sobre los datos de "
           "prueba.")
    tabla(["Modelo", "RMSE", "MAE", "R²"], [
        ["Constant (siempre la media)", n(K[0]), n(K[1]), n(K[2], 2)],
        ["Linear Regression", f"**{n(L[0])}**", f"**{n(L[1])}**", f"**{n(L[2], 2)}**"],
        ["Random Forest", n(B[0]), n(B[1]), n(B[2], 2)]], [7.0, 3.0, 3.0, 3.0],
        centradas=(1, 2, 3))
    parrafo(f"**Cómo leerlo.** «Constant» predice siempre la media: es lo mínimo que hay que "
            f"superar. La regresión lineal se equivoca, de media, en {n(L[1])} unidades al "
            f"día (MAE), y explica el {n(100 * L[2], 0)} % de la variación (R²).")
    aviso("comprueba", [
        f"«Test and Score» entrena con **{E3['filas'][0]}** filas y prueba con "
        f"**{E3['filas'][1]}**. Descarta el último día, porque no tiene mañana.",
        f"El RMSE de «Linear Regression» es **{n(L[0], 3)}**."])
    aviso("mas", "¿Y si mañana es festivo? El calendario se conoce de antemano, así que aquí "
          "un adelanto sí es un atributo legítimo. Añade la operación Festivo, T = 1, «Futuro "
          "(LEAD)», aplica y lleva `Festivo_t+1` a «Features». El RMSE de la regresión baja "
          f"de {n(L[0])} a **{n(L2[0])}** y el R² sube a **{n(L2[2], 2)}**.")
    aviso("atencion", "No evalúes este flujo con «Cross validation»: mezcla las fechas, y el "
          "modelo aprendería de días posteriores a los que predice. Es la fuga temporal del "
          "capítulo 3.")

    # 5.4
    ejercicio(4, "Primeras expresiones", "15 min", "Inicial", "mini.csv",
              "Escribir expresiones, leer la columna Estado y entender qué pasa con los datos "
              "que faltan. Volvemos a la tabla de diez filas.")
    figura(img("ej4_flujo"), 11.4, "El flujo del ejercicio 4. Aquí no hace falta Form "
           "Timeseries: las filas ya están en orden.")
    pasos("Conecta «File» (`mini.csv`) → «Constructor de Variables Temporales» → «Data "
          "Table».",
          "Abre el Constructor y pulsa «Nueva». Escribe el nombre `ayer` y la expresión "
          "`shift(Ventas, -1)`.",
          "Repite con las otras cuatro variables de la tabla siguiente.",
          "Mira la columna «Estado»: te dice en palabras qué usa cada una.",
          "Pulsa «Aplicar» y abre «Data Table».")
    tabla(["Nombre", "Expresión", "Qué es"], [
        ["`ayer`", "`shift(Ventas, -1)`", "Las ventas del día anterior"],
        ["`media3`", "`mean(Ventas, -2, 0)`", "La media de hoy y los dos días anteriores"],
        ["`cuantos`", "`count(Ventas, -2, 0)`", "Con cuántos datos se hizo esa media"],
        ["`cambio`", "`round(100 * (Ventas / ayer - 1), 1)`",
         "Subida o bajada en %. Usa `ayer`, que ya está definida"],
        ["`sube`", "`1 if Ventas > ayer else 0`", "1 si hoy se vendió más que ayer"]],
        [2.4, 7.6, 6.6])
    parrafo("El resultado:", seguido=True)
    tabla(["Fecha"] + E4["tabla"][0][1:],
          [[dia(f[0]), f[1]] + [corto(v) for v in f[2:]] for f in E4["tabla"][1:]],
          [3.0, 2.2, 2.2, 2.4, 2.4, 2.2, 2.2], centradas=range(7))
    parrafo("**Haz la cuenta.** El 4 de marzo, la media es (12 + 15 + 11) / 3 = 12,67 y el "
            "cambio, 100 × (11 / 15 − 1) = −26,7 %. Coinciden.")
    aviso("comprueba", [
        "El 2 de marzo `media3` vale 12, con `cuantos` igual a 1: al principio se calcula con "
        "las filas que haya.",
        "El 8 de marzo falta la venta, pero `media3` sale (**18,5**, con 2 datos): en las "
        "ventanas, lo que falta no cuenta.",
        "Ese día `cambio` y `sube` faltan: fuera de las ventanas, si falta un dato, falta el "
        "resultado."])
    aviso("mas", "Escribe `media_centrada` como `mean(Ventas, -1, 1)`. Suaviza mejor el "
          "gráfico, pero usa el día siguiente: vale para describir, no para predecir.")

    # 5.5
    al = E5["alertas"]
    ejercicio(5, "Indicadores de negocio y su grafo", "20 min", "Medio", "heladeria.csv",
              "Encadenar variables, corregir un error y revisar lo que has construido con el "
              "grafo. Al final tendrás una alerta de ventas flojas.")
    figura(img("ej5_flujo"), 11.0, "El flujo del ejercicio 5.")
    pasos("Parte del ejercicio 1 («File», con Ventas como objetivo, → «Form Timeseries») y "
          "conecta el «Constructor de Variables Temporales».",
          "Crea las ocho variables de la tabla. En `calor` escribe **a propósito** mal el "
          "nombre: `max(Temperatra, -2, 0)`.",
          "Pulsa «Aplicar».")
    tabla(["Nombre", "Expresión", "Para qué"], [
        ["`media_semana`", "`mean(Ventas, -7, -1)`", "Lo normal en los siete días anteriores"],
        ["`ritmo`", "`Ventas / media_semana`", "Hoy frente a lo normal: 1 es igual"],
        ["`efecto_pub`", "`(2 * shift(Publicidad, -1) + shift(Publicidad, -2)) / 3`",
         "La publicidad de ayer pesa el doble que la de anteayer"],
        ["`calor`", "`max(Temperatura, -2, 0)`", "La máxima de los tres últimos días"],
        ["`es_festivo`", "`1 if Festivo == \"sí\" else 0`", "Una categoría hecha número"],
        ["`puente`", "`max(es_festivo, -1, 1)`", "¿Hay festivo ayer, hoy o mañana?"],
        ["`alerta`", "`1 if ritmo < 0.7 and efecto_pub == 0 else 0`",
         "Ventas flojas sin publicidad reciente"],
        ["`lag`", "`shiftBatch(Ventas, 14)`", "Catorce retardos de una vez"]],
        [2.9, 7.4, 6.3], cuerpo=9)
    figura(img("ej5_error"), 8.2, "El error aparece en la lista, en el detalle y en la barra "
           "inferior. Las otras variables sí se calculan.")
    pasos(f"Lee el mensaje: “{E5['error']}”. Una variable con errores no impide calcular las "
          "demás.",
          "Corrige el nombre (`Temperatura`) y vuelve a «Aplicar».",
          "Conecta el Constructor → «Grafo de Dependencias de Variables». La línea une las "
          "dos «Variable Definitions».",
          "Abre el grafo y pincha en `alerta`.", desde=4)
    figura(img("ej5_grafo"), 15.0, "En azul, todo aquello de lo que depende alerta: las ventas "
           "y la publicidad, pero no la temperatura.")
    parrafo("**Qué te cuenta el grafo.** La alerta usa las ventas de hoy y de los siete días "
            "anteriores, y la publicidad de ayer y anteayer. Ninguna flecha que llega a ella "
            "lleva `t+1`: la puedes calcular cada noche. En cambio, `puente` sí mira a mañana, "
            "algo aceptable porque el calendario se conoce.")
    aviso("comprueba", [
        f"Tras corregir el error hay **{E5['nuevas']}** variables nuevas: siete más los "
        "catorce retardos.",
        f"La alerta salta **{len(al)}** días; el primero, el {dia(al[0])}, y el último, el "
        f"{dia(al[-1])}. Para verlos, usa «Select Rows» con alerta igual a 1.",
        "En el grafo, los catorce retardos forman un solo nodo. Doble clic para desplegarlo."])
    aviso("mas", f"Cambia el umbral 0.7 por 0.8 y aplica: las alertas pasan de {len(al)} a "
          f"**{E5['alertas_08']}**. ¿Son demasiadas para resultar útiles? Un buen umbral avisa "
          "de lo raro, no de lo habitual.")

    # 5.6
    bien, mal = E6["bien"], E6["directo"]
    ejercicio(6, "Reutilizar variables y modelos", "20 min", "Avanzado",
              "heladeria.csv y heladeria_playa.csv",
              "Entrenar en una tienda y aplicar el modelo a otra, con las mismas variables y "
              "sin volver a escribirlas.")
    figura(img("ej6_flujo"), 16.0, "Arriba se entrena con la primera tienda; abajo se aplica a "
           "la de la playa.")
    h3("Entrena y guarda las definiciones")
    pasos("Carga `heladeria.csv`, con Ventas como objetivo, y conecta «Form Timeseries» → "
          "«Constructor de Variables Temporales».",
          ["Crea estas cuatro variables y pulsa «Aplicar»:",
           "`media_semana` = `mean(Ventas, -7, -1)`",
           "`mismo_dia` = `shift(Ventas, -7)`",
           "`efecto_pub` = `(2 * shift(Publicidad, -1) + shift(Publicidad, -2)) / 3`",
           "`es_festivo` = `1 if Festivo == \"sí\" else 0`"],
          "Con «Select Columns», deja en «Features» solo esas cuatro, Ventas en «Target» y "
          "Fecha en «Metas». Conecta «Linear Regression».",
          "Conecta el Constructor → «Save Data». Haz doble clic en la línea y une **«Variable "
          "Definitions»** con «Data». Guárdalo como `mis_definiciones.tab`.")
    h3("Aplícalo a la otra tienda")
    pasos("Carga `heladeria_playa.csv` con otro «File», con Ventas como objetivo, y conéctalo "
          "a otro «Form Timeseries».",
          "Carga `mis_definiciones.tab` con un tercer «File».",
          "Añade un **segundo Constructor**. Conéctale la serie de la playa a «Data» y las "
          "definiciones a «Variable Definitions». Las cuatro variables aparecen en cursiva: "
          "vienen de fuera y no se editan aquí.",
          "Conecta a «Predictions» este Constructor y el modelo de «Linear Regression».",
          desde=5)
    figura(img("ej6_reutiliza"), 9.4, "Las definiciones recibidas del fichero, en cursiva.")
    figura(img("ej6_pred"), 15.6, "Predictions con la tienda de la playa.")
    aviso("comprueba", [
        f"Abajo, en «Predictions»: RMSE **{n(bien[0], 3)}**, MAE **{n(bien[1], 3)}** y R² "
        f"**{n(bien[2], 3)}**, en una tienda que el modelo no había visto.",
        "La primera semana sale peor: aún no hay siete días anteriores."])
    aviso("atencion", "**No conectes la tabla de la playa directamente a «Predictions».** "
          "Orange quita la columna objetivo antes de predecir, y estas variables necesitan "
          f"las ventas pasadas. Se quedan sin datos y el pronóstico sale casi constante, sin "
          f"ningún aviso: aquí el RMSE pasaría de {n(bien[0])} a **{n(mal[0])}**. Con el "
          "segundo Constructor, las variables ya llegan calculadas.",
          "Si tus variables no usan el objetivo, sí se recalculan solas en «Predictions».",
          titulo="La trampa de este ejercicio")
    aviso("mas", "Abre `definiciones.tab` con un editor de texto: es una tabla con el nombre y "
          "la expresión de cada variable. Puedes compartirla con otras personas o "
          "documentarla.")

    # 5.7
    t7, t1 = E7["t7"][1:], E7["t1"][1:]
    ejercicio(7, "Tu primer pronóstico", "10 min", "Inicial", "heladeria.csv",
              "Pronosticar dos semanas y ver por qué importa tanto cuántos retardos usa el "
              "modelo.")
    figura(img("ej7_flujo"), 11.0, "El flujo del ejercicio 7.")
    pasos("Parte del ejercicio 1: «File», con Ventas como objetivo, → «Form Timeseries».",
          "Conecta «Form Timeseries» → «Predicción vía Regresión» y también «Linear "
          "Regression» → «Predicción vía Regresión».",
          "Ábrelo: pon **7** en «Orden autorregresivo (número de lags)» y **14** en «Forecast "
          "steps ahead».",
          "Conecta a «Line Chart» la serie («Form Timeseries») y el pronóstico («Predicción "
          "vía Regresión», salida «Forecast»).",
          "En «Line Chart» elige Ventas y amplía el final con la rueda del ratón.",
          "Conecta «Predicción vía Regresión» → «Data Table» para ver las cifras.")
    figura(img("ej7_t7"), 15.6, "Las últimas semanas y el pronóstico, con su intervalo del "
           "95 %.")
    parrafo("**Ahora cambia T a 1** y mira el gráfico. Con un solo retardo, el modelo no sabe "
            "en qué día de la semana está: sube suavemente hacia la media. Con siete, repite "
            "el ritmo semanal.", seguido=True)
    figura(img("g_ordenes"), 15.2, "El mismo modelo con 1 y con 7 retardos.")
    tabla(["Día", "T = 7", "Intervalo del 95 %", "T = 1"],
          [[str(i + 1), n(t7[i][0]), f"{n(t7[i][1])} a {n(t7[i][2])}", n(t1[i][0])]
           for i in (0, 1, 2, 3, 6, 13)], [2.4, 3.6, 5.6, 3.6], centradas=(0, 1, 2, 3))
    aviso("comprueba", [
        f"Con T = 7, los cuatro primeros valores son **{'; '.join(n(f[0]) for f in t7[:4])}**.",
        f"Con T = 1, el pronóstico sube sin parar hasta **{n(t1[-1][0])}**."])
    aviso("nota", "El intervalo es muy ancho y llega a incluir ventas negativas, que no "
          "existen. Es una aproximación que crece con el horizonte: a dos semanas vista, "
          "fíjate en la línea central y toma la banda como una advertencia.")
    aviso("mas", "Cambia «Linear Regression» por «kNN» o «Random Forest»: no hay que tocar "
          "nada más. ¿Se parecen los pronósticos?")

    # 5.8
    uno = {f[0]: f for f in E8["uno"][1:]}
    siete = {f[0]: f for f in E8["siete"][1:]}
    filas8 = [("Lineal, solo ventas",) * 2, ("Lineal, exógenas 2",) * 2,
              ("Lineal, exógenas 7",) * 2, ("Bosque, exógenas 7",) * 2,
              ("ARMA(1,0,0)", "ARIMA (1, 0, 0)"), ("VAR(7,n)", "VAR, 7 retardos")]
    bi = uno["Bosque, exógenas 7 (in-sample)"][1]
    ejercicio(8, "¿Ayuda la publicidad? Comparar modelos", "25 min", "Avanzado",
              "heladeria.csv",
              "Aprovechar otras variables para pronosticar y elegir modelo con pruebas, no por "
              "intuición.")
    pasos("Con la serie del ejercicio 1 y los modelos «Linear Regression» y «Random Forest» "
          "(marca «Replicable training»), añade **cuatro** «Predicción vía Regresión» como en "
          "la tabla. Escribe el nombre en «Name».",
          "Añade «ARIMA Model», con sus valores de fábrica, y «VAR Model», con «Maximum "
          "auto-regression order» en 7.",
          "Conecta la serie a los seis modelos y a «Model Evaluation». Conecta también la "
          "salida «Time series model» de cada modelo a «Model Evaluation».",
          "En «Model Evaluation» pon «Number of folds» en **50** y «Forecast steps» en **1**, "
          "y pulsa «Apply».")
    tabla(["Name", "Modelo", "Lags de ventas (T)", "Lags de exógenas (Tx)"], [
        ["Lineal, solo ventas", "Linear Regression", "7", "0"],
        ["Lineal, exógenas 2", "Linear Regression", "7", "2"],
        ["Lineal, exógenas 7", "Linear Regression", "7", "7"],
        ["Bosque, exógenas 7", "Random Forest", "7", "7"]], [5.0, 4.6, 3.4, 3.6],
        centradas=(2, 3))
    aviso("nota", "«Model Evaluation» hace lo mismo muchas veces: esconde los últimos datos, "
          "pronostica y compara con lo que pasó. Son 50 pruebas de un día cada una. Con seis "
          "modelos, puede tardar un rato.")
    figura(img("ej8_flujo"), 10.4, "El flujo del ejercicio 8.")
    figura(img("ej8_eval"), 15.0, "Las filas in-sample miden el ajuste a datos ya vistos; "
           "para elegir, mira las otras.")
    parrafo("Ahora cambia a **10** pruebas y **7** pasos, pulsa «Apply» y compara:",
            seguido=True)
    figura(img("g_comparacion"), 15.4, "Error de cada modelo a un día y a siete días vista.")
    tabla(["Modelo", "RMSE a 1 día", "R² a 1 día", "RMSE a 7 días", "R² a 7 días"],
          [[t, n(uno[k][1]), n(uno[k][5], 2), n(siete[k][1]), n(siete[k][5], 2)]
           for k, t in filas8], [5.0, 2.9, 2.9, 2.9, 2.9], centradas=(1, 2, 3, 4))
    h3("Qué hemos aprendido")
    lista(f"**La publicidad ayuda, y mucho, a un día.** El error de la regresión baja de "
          f"{n(uno['Lineal, solo ventas'][1])} a {n(uno['Lineal, exógenas 2'][1])} con dos "
          f"retardos de las demás variables, y a {n(uno['Lineal, exógenas 7'][1])} con siete.",
          "**A siete días, la ventaja casi desaparece.** El widget no conoce la publicidad ni "
          "la temperatura futuras y las congela. VAR aguanta mejor porque pronostica también "
          "esas variables.",
          f"**Ajustar bien no es predecir bien.** El bosque tiene un error de {n(bi)} en lo "
          f"que ya vio y de {n(uno['Bosque, exógenas 7'][1])} en lo nuevo: eso es "
          "_sobreajuste_.",
          "**Lo sencillo puede ganar.** Aquí la regresión lineal supera al bosque a un día, "
          "porque los datos se crearon con efectos casi lineales. Con los tuyos, compruébalo.")
    aviso("comprueba", [
        f"A un paso, RMSE de “Lineal, exógenas 7”: **{n(uno['Lineal, exógenas 7'][1])}**; de "
        f"VAR: **{n(uno['VAR(7,n)'][1])}**. Son casi iguales porque, a un paso, hacen casi la "
        "misma cuenta.",
        "Las columnas AIC y BIC de tus modelos dicen `err`. Es lo esperado: esos criterios no "
        "existen para un modelo de regresión cualquiera."])

    # reto
    ev = {f[0]: f for f in E9["evaluacion"][1:]}
    A, C, D = ev["Lineal, T = 12"], ev["Lineal, T = 3"], ev["ARIMA(12,1,0)"]
    ejercicio(0, "Reto final. Los turistas del próximo año", "20 min", "Medio",
              "turistas.csv",
              "Hazlo sin ayuda: elegir los retardos adecuados a otros datos (mensuales y con "
              "huecos) y justificar qué modelo usarías.")
    parrafo("Una ciudad quiere saber cuántos turistas recibirá **en los próximos 12 meses**. "
            "Tienes catorce años de datos mensuales, con cuatro meses sin registrar.")
    pasos("Carga `turistas.csv`, con Turistas como objetivo, y mira la serie en «Line Chart».",
          "Piensa: si los datos son mensuales, ¿cuántos retardos hacen falta para ver un año?",
          "Prepara dos «Predicción vía Regresión» con «Linear Regression»: una con esos "
          "retardos y otra con solo 3.",
          "Compáralas con «ARIMA Model» (p = 12, d = 1, q = 0) en «Model Evaluation», con 20 "
          "pruebas de 3 pasos.",
          "Con la mejor, pronostica 12 meses y dibújalos.")
    parrafo("_Inténtalo antes de pasar la página._", centro=True, color=GRIS)
    h2("Solución del reto", pagina=True)
    figura(img("ej9_flujo"), 8.4, "El flujo resuelto.")
    tabla(["Modelo", "RMSE", "MAPE", "R²"],
          [[t, n(f[1]), n(100 * f[3]) + " %", n(f[5], 2)] for t, f in (
              ("**Lineal, T = 12**", A), ("ARIMA (12, 1, 0)", D), ("Lineal, T = 3", C))],
          [6.0, 3.4, 3.4, 3.4], centradas=(1, 2, 3))
    figura(img("ej9_linea"), 13.6, "Pronóstico de 12 meses con la regresión de 12 retardos.")
    lista("**Un año son 12 retardos.** Con ellos, el modelo ve el mismo mes del año anterior; "
          f"con 3, el error es más de cuatro veces mayor ({n(C[1])} frente a {n(A[1])}).",
          f"La regresión gana a ARIMA en esta serie, por poco. Se equivoca en torno a un "
          f"{n(100 * A[3])} % de media (MAPE).",
          "El pronóstico repite la forma de cada año y sigue la tendencia de subida.")
    aviso("nota", "Las filas _in-sample_ de tus modelos dicen `err` y «Model Evaluation» avisa "
          "de que algún modelo ha fallado. Es por los cuatro meses que faltan: no sabe "
          "puntuar ese ajuste. **Las filas del pronóstico sí son válidas.**")

    # --- 6 -------------------------------------------------------------------------
    h1("6. Recetario de expresiones")
    parrafo("Expresiones listas para copiar en el «Constructor de Variables Temporales». Usan "
            "las columnas de `heladeria.csv` y suponen una fila por día; cambia los nombres y "
            "los números por los tuyos. Están todas comprobadas.")
    for grupo, recetas in RECETAS:
        h3(grupo)
        tabla(["Para obtener…", "Escribe"], [[t, f"`{e}`"] for t, e in recetas], [6.8, 9.8])
    aviso("atencion", "Un número **positivo** en `shift` o en el final de una ventana mira al "
          "futuro. Antes de usar esa variable como atributo de un modelo, pregúntate: ¿la "
          "conocería yo en el momento de predecir?")
    h2("Cuántas filas poner")
    tabla(["Tus datos son…", "Un ciclo típico", "Media del último ciclo", "Mismo momento, "
           "ciclo anterior"], [
        ["Horarios", "24 (un día)", "`mean(x, -23, 0)`", "`shift(x, -24)`"],
        ["Diarios", "7 (una semana)", "`mean(x, -6, 0)`", "`shift(x, -7)`"],
        ["Semanales", "52 (un año)", "`mean(x, -51, 0)`", "`shift(x, -52)`"],
        ["Mensuales", "12 (un año)", "`mean(x, -11, 0)`", "`shift(x, -12)`"]],
        [3.4, 3.8, 4.7, 4.7])

    # --- 7 -------------------------------------------------------------------------
    h1("7. Cómo leer los resultados")
    h2("Las medidas de error")
    tabla(["Medida", "Qué dice", "Mejor"], [
        ["**RMSE**", "Error típico, en las unidades de tus datos. Castiga mucho los fallos "
         "grandes.", "Bajo"],
        ["**MAE**", "Error medio, en las unidades de tus datos. La más fácil de explicar.",
         "Bajo"],
        ["**MAPE**", "Error medio en proporción: 0,05 es un 5 %. No sirve si hay valores "
         "cercanos a cero.", "Bajo"],
        ["**POCID**", "Porcentaje de veces que acierta si sube o baja.", "Alto"],
        ["**R²**", "Parte de la variación que explica. 1 es perfecto; 0, igual que decir la "
         "media; negativo, peor que la media.", "Alto"],
        ["**AIC y BIC**", "Equilibrio entre ajuste y sencillez. Solo para comparar modelos "
         "del mismo tipo. En «Predicción vía Regresión» salen como `err`.", "Bajo"]],
        [2.8, 11.6, 2.2], centradas=(2,))
    aviso("nota", "«Test and Score» y «Predictions» muestran el MAPE en tanto por ciento (6,8); "
          "«Model Evaluation», en tanto por uno (0,068).")
    h2("Cinco preguntas antes de fiarte de un modelo")
    pasos("**¿Lo he evaluado por fechas?** Si no, repite la prueba.",
          "**¿Gana a algo muy simple?** Compara con «Constant» o con el valor de la semana "
          "pasada.",
          "**¿El horizonte es el que necesito?** Un modelo bueno a un día puede ser malo a "
          "siete.",
          "**¿Hay mucha diferencia entre la fila in-sample y la otra?** Es señal de "
          "sobreajuste: prueba con menos retardos o un modelo más sencillo.",
          "**¿Alguna variable conoce el futuro?** Míralo en el grafo: busca etiquetas con "
          "`t+`.")
    h2("Cuántos retardos usar")
    lista("Empieza por **un ciclo completo**: 7 en datos diarios, 12 en mensuales, 24 en "
          "horarios.",
          "Prueba la mitad y el doble en «Model Evaluation» y quédate con el menor que "
          "funcione igual de bien.",
          "Más retardos significan más columnas y menos filas para aprender. Con pocos datos, "
          "sé prudente.")

    # --- 8 -------------------------------------------------------------------------
    h1("8. Mensajes y problemas frecuentes")
    h2("Mensajes de los widgets")
    tabla(["Mensaje", "Qué ha pasado", "Qué hacer"], [
        ["Los datos de entrada o la lista de operaciones han cambiado",
         "Hay cambios sin aplicar en «Variables Lag/Lead»", "Pulsa «Aplicar»"],
        ["La salida no está al día", "Has editado una definición en el Constructor",
         "Pulsa «Aplicar»"],
        ["Hay instantes repetidos", "Dos filas tienen la misma fecha, quizá porque hay varias "
         "series juntas", "Separa cada serie con «Select Rows»"],
        ["Los datos no tienen… sus operaciones no generan nada",
         "Has conectado otra tabla sin esa columna", "Revisa los datos o la lista"],
        ["No existe la variable…", "Un nombre mal escrito en la expresión",
         "Insértala desde «Variable…»"],
        ["Variables sin calcular", "Alguna definición tiene un error",
         "Mira su «Estado» en la lista"],
        ["Variables sin ningún valor", "El cálculo no da resultado en ninguna fila",
         "Revisa la ventana y los datos que faltan"],
        ["Conecta un widget de aprendizaje (Learner)",
         "«Predicción vía Regresión» no tiene modelo",
         "Conecta «Linear Regression», «kNN»…"],
        ["El orden autorregresivo en variables exógenas no tiene efecto",
         "La tabla solo tiene la fecha y el objetivo", "Pon ese valor en 0 o añade columnas"]],
        [5.8, 5.6, 5.2], cuerpo=9)
    h2("Preguntas habituales", pagina=True)
    for pregunta, respuesta in (
        ("No me deja conectar File a Variables Lag/Lead",
         "Ese widget solo acepta series temporales. Pon «Form Timeseries» en medio."),
        ("Predicción vía Regresión no pronostica nada",
         "Comprueba que la serie tiene una variable objetivo numérica («target» en «File» o "
         "«Target» en «Select Columns») y que hay un modelo conectado. Recuerda que «Variables "
         "Lag/Lead» convierte el objetivo en atributo."),
        ("Mis retardos no corresponden al día que esperaba",
         "Los desplazamientos cuentan filas. Si faltan días en la tabla, `t-7` no es hace una "
         "semana. Añade antes las filas que faltan. En el Constructor, además, la tabla tiene "
         "que estar ordenada por fecha."),
        ("Las predicciones salen casi todas iguales",
         "Puede ser la trampa del ejercicio 6: el modelo usa variables calculadas con el "
         "pasado del objetivo. Pasa la tabla nueva por un Constructor con las mismas "
         "definiciones antes de «Predictions»."),
        ("El pronóstico es una línea casi plana",
         "Usas pocos retardos. Prueba con un ciclo completo."),
        ("Model Evaluation muestra err",
         "En AIC y BIC es normal con este add-on. En una fila _in-sample_, es porque faltan "
         "datos en el objetivo. Si pasa en la fila del pronóstico, reduce las pruebas o los "
         "retardos: quizá no hay filas suficientes."),
        ("No veo la salida Network en el grafo",
         "Solo aparece si tienes instalado el add-on Orange3-Network. Lo demás funciona igual "
         "sin él."),
        ("Abro un flujo del antiguo add-on TimeFeatures y no hay definiciones",
         "Estaban en un formato que solo lee el original. No guardes el flujo encima: ábrelo "
         "con TimeFeatures, guarda «Variable Definitions» en un fichero y conéctalo a la "
         "entrada del mismo nombre.")):
        h3(pregunta)
        parrafo(respuesta)

    # --- apéndices -------------------------------------------------------------------
    h1("Apéndice A. Referencia rápida")
    h2("Entradas y salidas")
    tabla(["Widget", "Entradas", "Salidas"], [
        ["Variables Lag/Lead", "Time series", "Time series"],
        ["Constructor de Variables Temporales", "Data; Variable Definitions (opcional)",
         "Data; Variable Definitions"],
        ["Grafo de Dependencias de Variables", "Variable Definitions",
         "Network (con Orange3-Network)"],
        ["Predicción vía Regresión", "Time series; Learner",
         "Time series model; Forecast; Fitted values; Residuals"]], [5.8, 5.2, 5.6])
    h2("Las reglas de oro")
    lista("Negativo es pasado; positivo, futuro.",
          "Las ventanas incluyen los dos extremos: de −6 a 0 son siete filas.",
          "Se cuentan filas, no días.",
          "Nada cambia hasta pulsar «Aplicar».",
          "Con series, se evalúa por fechas.",
          "Empieza con tantos retardos como dure un ciclo.")
    h2("¿Lag/Lead o Constructor?")
    tabla(["", "Variables Lag/Lead", "Constructor"], [
        ["Retardos de muchas variables", "Lo más rápido", "Una línea por variable"],
        ["Medias, cambios, condiciones", "No", "Sí"],
        ["Necesita Form Timeseries", "Sí", "No"],
        ["Orden de las filas", "Usa la fecha", "Tal como llegan"],
        ["Conserva la variable objetivo", "No: pasa a atributo", "Sí"],
        ["Guardar y compartir las definiciones", "Solo dentro del flujo", "Sí, en un "
         "fichero"]], [5.8, 5.4, 5.4])
    h1("Apéndice B. Glosario")
    tabla(["Término", "Significado"], [
        ["Adelanto (lead)", "Valor de una fila posterior, traído a la actual"],
        ["ARIMA, VAR", "Modelos estadísticos clásicos de series. VAR trata varias variables a "
         "la vez"],
        ["Atributo (feature)", "Columna con la que aprende el modelo"],
        ["Autorregresivo", "Que predice una variable a partir de sus propios valores "
         "anteriores"],
        ["Exógena", "Variable distinta del objetivo que ayuda a predecirlo"],
        ["Fuga temporal", "Usar al entrenar información que no se tendría al predecir"],
        ["Horizonte", "Número de pasos que se pronostican"],
        ["In-sample", "Medido sobre los mismos datos con los que se entrenó"],
        ["Learner", "Un algoritmo aún sin entrenar. Es lo que se conecta a «Predicción vía "
         "Regresión»"],
        ["Meta", "Columna que acompaña a los datos, pero que el modelo no usa"],
        ["Objetivo (target)", "Columna que se quiere predecir"],
        ["Residuo", "Valor real menos valor ajustado"],
        ["Retardo (lag)", "Valor de una fila anterior, traído a la actual"],
        ["Sobreajuste", "Aprender de memoria los datos vistos y fallar con los nuevos"],
        ["Ventana", "Grupo de filas seguidas sobre el que se calcula"]], [4.4, 12.2],
        entera=False)
    h1("Apéndice C. Créditos, licencia y cita")
    parrafo("**orange_gualbe_ts** es software libre, con licencia GNU GPL 3 o posterior y las "
            "condiciones adicionales de su fichero NOTICE. Copyright © 2026 Gualberto Asencio "
            "Cortés.")
    parrafo("El Constructor y el Grafo son versiones reescritas de los widgets del add-on "
            "TimeFeatures, de Alejandro Rivas García y Francesc Rodríguez Díaz. El add-on se "
            "apoya en Orange y en Orange3-Timeseries, del Laboratorio de Bioinformática de la "
            "Universidad de Liubliana, a quien pertenecen también los iconos de los widgets de "
            "Orange que aparecen en las figuras.")
    h2("Cómo citarlo")
    aviso("nota", "Asencio Cortés, G. (2026). **orange_gualbe_ts: utilidades de series "
          f"temporales para Orange Data Mining** (versión {VERSION}) [Software]. "
          "https://doi.org/10.5281/zenodo.24144734", titulo="Referencia")
    h2("Dónde seguir")
    lista("Código, novedades y avisos de errores: https://github.com/gualbe/orange_gualbe_ts",
          "Paquete: https://pypi.org/project/orange-gualbe-ts/",
          "Orange: https://orangedatamining.com",
          "Ayuda de cada widget, dentro de Orange: tecla **F1**.",
          "Este manual, dentro de Orange: «Help» → «Add-on User Manuals» → «Utilidades de "
          "Series Temporales».",
          "Flujos de ejemplo, dentro de Orange: «Help» → «Example Workflows».")
