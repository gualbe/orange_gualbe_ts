.. _licencia y autoría:

Licencia y autoría
==================

**Autor:** Gualberto Asencio Cortés. Copyright © 2026.

``orange_gualbe_ts`` es software libre bajo la licencia GNU GPL versión 3 o
posterior (GPL-3.0-or-later). El texto completo está en el fichero ``LICENSE``
que acompaña al paquete y en https://www.gnu.org/licenses/.

Al amparo del artículo 7 de la GPL-3, el fichero ``NOTICE`` añade estos términos
adicionales, que se aplican al material del autor:

- **Atribución (7 b):** toda copia o versión modificada debe conservar el aviso
  de copyright y la atribución de autoría al autor en los ficheros fuente, en la
  documentación y en ``NOTICE``.
- **Origen y versiones modificadas (7 c):** las versiones modificadas deben
  marcarse como distintas del original y no pueden presentarse como el add-on
  original ni como publicadas por su autor.
- **Nombres (7 e):** no se concede ningún derecho sobre los nombres
  «orange_gualbe», «Orange Gualbe» ni «Gualbe»; quien distribuya una versión
  modificada debe usar otro nombre de paquete y de proyecto.

Para citar el add-on en un trabajo académico, usa los metadatos del fichero
``CITATION.cff`` del repositorio: https://github.com/gualbe/orange_gualbe_ts

El add-on depende de Orange Data Mining y de Orange3-Timeseries (ambos GPL-3.0 o
posterior, Bioinformatics Laboratory, Universidad de Liubliana) y de NumPy y
SciPy (BSD-3-Clause), que se instalan aparte. El método ``update_learner()`` del
widget Predicción vía Regresión es una versión breve modificada del de
``OWBaseModel`` de Orange3-Timeseries.

Los widgets Constructor de Variables Temporales y Grafo de Dependencias de
Variables son una reescritura de los del add-on TimeFeatures, de Alejandro Rivas
García y Francesc Rodríguez Díaz (GPL-3.0 o posterior,
https://github.com/gualbe/TimeFeatures-Orange), el primero derivado a su vez del
widget Feature Constructor de Orange.
