# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Gualberto Asencio Cortés
# Part of orange_gualbe_ts. See the LICENSE and NOTICE files for details.
#
# Rewritten from the Time Features Constructor widget of TimeFeatures-Orange,
# by Alejandro Rivas García and Francesc Rodríguez Díaz (GPL-3.0-or-later),
# itself derived from the Feature Constructor widget of Orange, Copyright (C)
# Bioinformatics Laboratory, University of Ljubljana (GPL-3.0-or-later).

import re
from concurrent.futures import CancelledError
from html import escape

from AnyQt.QtCore import QAbstractTableModel, QItemSelectionModel, \
    QModelIndex, QSize, Qt
from AnyQt.QtGui import QColor, QKeySequence
from AnyQt.QtWidgets import QAbstractItemView, QCheckBox, QComboBox, \
    QGridLayout, QHeaderView, QLabel, QLineEdit, QShortcut, QSizePolicy, \
    QTableView, QWidget

from orangewidget.utils.combobox import ComboBoxSearch

from Orange.data import Table
from Orange.data.util import get_unique_names
from Orange.widgets import gui
from Orange.widgets.settings import Setting
from Orange.widgets.utils.concurrent import ConcurrentWidgetMixin
from Orange.widgets.utils.itemmodels import VariableListModel
from Orange.widgets.utils.sql import check_sql_input
from Orange.widgets.utils.widgetpreview import WidgetPreview
from Orange.widgets.widget import OWWidget, Input, Output, Msg

from orangecontrib.orange_gualbe_ts.expressions import (
    ELEMENTWISE, TEMPORAL, ExpressionError, Names, expand_batch, uses_text)
from orangecontrib.orange_gualbe_ts.timefeatures import (
    add_features, build, definitions_table, read_definitions, read_metas,
    why_empty)

ERROR_COLOR = QColor("#D9534F")
#: título que conserva un widget al abrir un flujo del add-on TimeFeatures
ORIGINAL_TITLE = "Time Features Constructor"
MAX_SHOWN = 5       # variables que se detallan en un mensaje

#: lo que se escribe tras el primer argumento al insertar una función
ARGUMENTS = {"shift": ", -1", "shiftBatch": ", 3", "pow": ", 2",
             **dict.fromkeys(("sum", "mean", "count", "min", "max", "sd"),
                             ", -2, 0"),
             **dict.fromkeys(("atan2", "hypot"), ", ")}


def calculate(data, definitions, order, state):
    """Tarea del hilo de cálculo."""
    def check():
        if state.is_interruption_requested():
            raise CancelledError

    check()
    return add_features(data, definitions, order, check,
                        lambda done: state.set_progress_value(100 * done))


class DefinitionsModel(QAbstractTableModel):
    """Definiciones del widget, editables, y detrás las de la tabla de
    entrada, de solo lectura."""

    HEADERS = ("Variable", "Expresión", "Estado")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []          # (nombre, expresión, ¿viene de la tabla?)
        self.states = []        # (texto, ¿es un error?)

    def set_rows(self, rows, states):
        if len(rows) == len(self.rows):
            self.rows, self.states = rows, states
            if rows:
                self.dataChanged.emit(self.index(0, 0),
                                      self.index(len(rows) - 1, 2))
        else:
            self.beginResetModel()
            self.rows, self.states = rows, states
            self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.HEADERS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.HEADERS[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        name, expression, from_table = self.rows[index.row()]
        state, is_error = self.states[index.row()]
        if role == Qt.DisplayRole:
            return (name, expression, state)[index.column()]
        if role == Qt.ToolTipRole:
            lines = [f"{name} := {expression}", state]
            if from_table:
                lines.append("(de la tabla de definiciones de entrada)")
            return "<br>".join(map(escape, lines))
        if role == Qt.ForegroundRole and is_error:
            return ERROR_COLOR
        if role == Qt.FontRole and from_table:
            font = self.parent().font()
            font.setItalic(True)
            return font
        return None


class OWTimeFeatures(OWWidget, ConcurrentWidgetMixin):
    name = "Constructor de Variables Temporales"
    description = ("Crea variables nuevas con expresiones que pueden usar "
                   "valores de otras filas: retardos, adelantos y medias, "
                   "sumas, extremos o desviaciones en ventanas temporales.")
    icon = "icons/owtimefeatures.svg"
    priority = 12
    keywords = ("time features constructor, feature constructor, expresión, "
                "fórmula, ventana, media móvil, retardo, shift, rolling, "
                "series temporales")
    replaces = ["timefeatures.widgets.owtimefeaturesconstructor."
                "owtimefeaturesconstructor"]
    want_main_area = False
    resizing_enabled = True

    class Inputs:
        data = Input("Data", Table, default=True)
        definitions = Input("Variable Definitions", Table)

    class Outputs:
        data = Output("Data", Table, default=True)
        definitions = Output("Variable Definitions", Table)

    class Error(OWWidget.Error):
        invalid_definitions = Msg("Variables sin calcular: {}")
        definitions_table = Msg("{}")
        calculation = Msg("No se han podido calcular las variables: {}")

    class Warning(OWWidget.Warning):
        empty_variables = Msg("Variables sin ningún valor: {}")
        stale_output = Msg(
            "La salida no está al día. Pulsa 'Aplicar' para actualizarla.")
        original_workflow = Msg(
            "Este flujo es del add-on TimeFeatures y sus definiciones no se "
            "han podido leer. No lo guardes encima.\n"
            "Las definiciones solo se pueden leer con TimeFeatures instalado. "
            "Para recuperarlas, abre el flujo con él, guarda la salida "
            "'Variable Definitions' en un fichero y conéctalo a la entrada del "
            "mismo nombre. Si guardas este flujo encima del original, se "
            "perderán.")

    #: [{"name": str, "expression": str, "meta": bool}]
    definitions = Setting([], schema_only=True)
    # el widget original guardaba hasta la versión 3
    settings_version = 4

    def __init__(self):
        super().__init__()
        ConcurrentWidgetMixin.__init__(self)
        self.definitions = clean_definitions(self.definitions)
        self.data = None
        self.table_definitions = []     # las de la tabla de entrada
        self.analysis = []              # Definition de todas las variables
        self.order = []
        self._calculated = []           # las de la salida actual
        self._cancelled = []            # tareas canceladas aún en marcha
        self._caption = ""
        self.names = Names([])

        # --- Lista de definiciones ----------------------------------------
        box = gui.vBox(self.controlArea, "Definiciones de variables")
        self.model = DefinitionsModel(self)
        self.view = QTableView(
            selectionBehavior=QAbstractItemView.SelectRows,
            selectionMode=QAbstractItemView.SingleSelection,
            editTriggers=QAbstractItemView.NoEditTriggers,
            showGrid=False, wordWrap=False)
        self.view.setModel(self.model)
        self.view.verticalHeader().hide()
        self.view.verticalHeader().setDefaultSectionSize(
            self.fontMetrics().height() + 8)
        header = self.view.horizontalHeader()
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.resizeSection(0, 150)
        header.resizeSection(1, 260)
        self.view.setSizePolicy(
            QSizePolicy.MinimumExpanding, QSizePolicy.MinimumExpanding)
        self.view.setMinimumHeight(110)
        self.view.selectionModel().selectionChanged.connect(
            self._on_selection_changed)
        box.layout().addWidget(self.view)

        buttons = gui.hBox(box)
        gui.button(buttons, self, "Nueva", callback=self._add_definition,
                   autoDefault=False)
        self.duplicate_button = gui.button(
            buttons, self, "Duplicar", callback=self._duplicate_definition,
            autoDefault=False)
        self.remove_button = gui.button(
            buttons, self, "Eliminar", callback=self._remove_definition,
            autoDefault=False)
        self.clear_button = gui.button(
            buttons, self, "Vaciar lista", callback=self._clear_definitions,
            autoDefault=False)
        for key in (QKeySequence.Delete, Qt.Key_Backspace):
            QShortcut(QKeySequence(key), self.view, self._remove_definition,
                      context=Qt.WidgetShortcut)

        # --- Definición seleccionada --------------------------------------
        box = gui.vBox(self.controlArea, "Definición seleccionada")
        self.editor = QWidget()
        box.layout().addWidget(self.editor)
        grid = QGridLayout(self.editor)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        grid.setColumnStretch(3, 1)
        self.name_edit = QLineEdit(placeholderText="Nombre de la variable")
        self.name_edit.textEdited.connect(self._on_edited)
        self.meta_check = QCheckBox(
            "Guardar como meta",
            toolTip="La variable se añade a los metadatos: los modelos no la "
                    "usan como atributo.")
        self.meta_check.clicked.connect(self._on_edited)
        self.expression_edit = QLineEdit(
            placeholderText="Por ejemplo: mean(Ventas, -6, 0) / "
                            "shift(Ventas, -7)",
            toolTip="Operadores: + - * / // % ** y comparaciones.\n"
                    "Desplazamientos en filas: negativo es pasado y positivo, "
                    "futuro.\nLos caracteres especiales de un nombre se "
                    "escriben «_»: PM2.5 es PM2_5.")
        self.expression_edit.textEdited.connect(self._on_edited)
        grid.addWidget(QLabel("Nombre:"), 0, 0)
        grid.addWidget(self.name_edit, 0, 1, 1, 2)
        grid.addWidget(self.meta_check, 0, 3)
        grid.addWidget(QLabel("Expresión:"), 1, 0)
        grid.addWidget(self.expression_edit, 1, 1, 1, 3)
        grid.addWidget(QLabel("Insertar:"), 2, 0)

        self.variable_model = VariableListModel(parent=self)
        self.variable_combo = self._insert_combo(ComboBoxSearch())
        self.variable_combo.setModel(self.variable_model)
        self.variable_combo.activated.connect(self._insert_variable)
        self.temporal_combo = self._function_combo("Función temporal…", TEMPORAL)
        self.function_combo = self._function_combo("Función…", ELEMENTWISE)
        grid.addWidget(self.variable_combo, 2, 1)
        grid.addWidget(self.temporal_combo, 2, 2)
        grid.addWidget(self.function_combo, 2, 3)

        self.detail_label = QLabel(wordWrap=True, textFormat=Qt.PlainText)
        self.detail_label.setMinimumHeight(2 * self.fontMetrics().height() + 4)
        self.detail_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        grid.addWidget(self.detail_label, 3, 1, 1, 3)

        # --- Aplicar ------------------------------------------------------
        apply_box = gui.vBox(self.controlArea)
        self.status_label = gui.widgetLabel(apply_box, "Sin datos de entrada.")
        self.apply_button = gui.button(
            apply_box, self, "Aplicar", callback=self._apply_or_cancel,
            autoDefault=True)

        self._refresh()
        self._select_row(0)

    def sizeHint(self):
        return QSize(680, 560)

    def _insert_combo(self, combo):
        combo.setMinimumContentsLength(12)
        combo.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        return combo

    def _function_combo(self, title, functions):
        combo = self._insert_combo(QComboBox())
        combo.addItem(title)
        for function in functions.values():
            combo.addItem(function.signature, function.name)
            combo.setItemData(combo.count() - 1, function.help, Qt.ToolTipRole)
        combo.activated.connect(
            lambda index: self._insert_function(combo, index))
        return combo

    # ------------------------------------------------------------------
    # Entradas
    # ------------------------------------------------------------------
    @Inputs.data
    @check_sql_input
    def set_data(self, data):
        self.data = data

    @Inputs.definitions
    def set_definitions(self, table):
        self.Error.definitions_table.clear()
        self.table_definitions = []
        if table is not None:
            try:
                metas = read_metas(table)
                self.table_definitions = [
                    {"name": name, "expression": expression,
                     "meta": name in metas}
                    for name, expression in read_definitions(table)
                    if expression]
            except ValueError as ex:
                self.Error.definitions_table(str(ex))

    def handleNewSignals(self):
        # la lista puede cambiar de tamaño y perder la selección: se vuelve a
        # elegir la misma definición, para que el editor siga siendo el suyo
        row, rows = self._current_row(), self.model.rows
        selected = rows[row] if 0 <= row < len(rows) else None
        self._refresh()
        if selected is not None and selected[2]:
            names = [r[0] for r in self.model.rows]
            own = len(self.definitions)
            row = names.index(selected[0], own) \
                if selected[0] in names[own:] else min(row, len(names) - 1)
        self._select_row(max(row, 0))
        self._apply()

    # ------------------------------------------------------------------
    # Lista de definiciones
    # ------------------------------------------------------------------
    def _current_row(self):
        rows = self.view.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def _select_row(self, row):
        row = min(row, self.model.rowCount() - 1)
        if row >= 0:
            self.view.selectionModel().setCurrentIndex(
                self.model.index(row, 0),
                QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)
            self.view.scrollTo(self.model.index(row, 0))
        self._load_editor()

    def _on_selection_changed(self):
        self._load_editor()

    def _all_definitions(self):
        return self.definitions + self.table_definitions

    def _change_definitions(self, definitions, row):
        self.definitions = definitions
        self._refresh()
        self._select_row(row)
        self._mark_stale()

    def _new_name(self, proposed=None):
        taken = {d["name"] for d in self._all_definitions()}
        if self.data is not None:
            domain = self.data.domain
            taken |= {v.name for v in domain.variables + domain.metas}
        if proposed is not None:
            return get_unique_names(taken, proposed)
        used = (re.fullmatch(r"X([0-9]{1,9})", name) for name in taken)
        return f"X{max((int(m.group(1)) for m in used if m), default=0) + 1}"

    def _add_definition(self):
        self._insert_definition(
            {"name": self._new_name(), "expression": "", "meta": False})
        self.name_edit.setFocus()
        self.name_edit.selectAll()

    def _duplicate_definition(self):
        row = self._current_row()
        if row >= 0:
            original = self._all_definitions()[row]
            self._insert_definition(
                {**original, "name": self._new_name(original["name"])})

    def _insert_definition(self, definition):
        row = len(self.definitions)
        self._change_definitions(self.definitions + [definition], row)

    def _remove_definition(self):
        row = self._current_row()
        if 0 <= row < len(self.definitions):
            self._change_definitions(
                self.definitions[:row] + self.definitions[row + 1:], row)

    def _clear_definitions(self):
        if self.definitions:
            self._change_definitions([], 0)

    # ------------------------------------------------------------------
    # Editor
    # ------------------------------------------------------------------
    def _load_editor(self):
        row = self._current_row()
        own = 0 <= row < len(self.definitions)
        definition = self._all_definitions()[row] if row >= 0 \
            else {"name": "", "expression": "", "meta": False}
        for edit, text in ((self.name_edit, definition["name"]),
                           (self.expression_edit, definition["expression"])):
            if edit.text() != text:
                edit.setText(text)
        self.meta_check.setChecked(definition["meta"])
        self.editor.setEnabled(own)
        self.duplicate_button.setEnabled(row >= 0)
        self.remove_button.setEnabled(own)
        self._show_detail()

    def _show_detail(self):
        row = self._current_row()
        text, is_error = "", False
        if row >= len(self.definitions):
            text = "Viene de la tabla de definiciones de entrada. " \
                   "Duplícala para modificarla."
        elif row >= 0:
            text, is_error = self.model.states[row]
        elif not self.definitions:
            text = "Pulsa 'Nueva' para definir una variable."
        self.detail_label.setText(text)
        self.detail_label.setStyleSheet(
            f"color: {ERROR_COLOR.name()}" if is_error else "")

    def _on_edited(self):
        row = self._current_row()
        if not 0 <= row < len(self.definitions):
            return
        definition = {"name": self.name_edit.text(),
                      "expression": self.expression_edit.text(),
                      "meta": self.meta_check.isChecked()}
        if definition != self.definitions[row]:
            self.definitions = [*self.definitions[:row], definition,
                                *self.definitions[row + 1:]]
            self._refresh()
            self._show_detail()
            self._mark_stale()

    def _insert_text(self, before, after=""):
        """Inserta en la expresión, alrededor de lo que haya seleccionado."""
        edit = self.expression_edit
        selected = edit.selectedText()
        edit.insert(before + selected + after)
        if after and not selected:
            edit.setCursorPosition(edit.cursorPosition() - len(after))
        edit.setFocus()
        self._on_edited()

    def _insert_variable(self, index):
        if index > 0:
            item = self.variable_model[index]
            self.expression_edit.deselect()
            self._insert_text(self.names.reference(getattr(item, "name", item)))
        self.variable_combo.setCurrentIndex(0)

    def _insert_function(self, combo, index):
        if index > 0:
            name = combo.itemData(index)
            self._insert_text(f"{name}(", ARGUMENTS.get(name, "") + ")")
        combo.setCurrentIndex(0)

    # ------------------------------------------------------------------
    # Análisis
    # ------------------------------------------------------------------
    def _refresh(self):
        """Vuelve a analizar las definiciones y actualiza la lista."""
        definitions = self._all_definitions()
        variables = []
        if self.data is None:
            self.analysis, self.order = [], []
            states = [("", False)] * len(definitions)
        else:
            domain = self.data.domain
            variables = domain.variables + domain.metas
            self.analysis, self.order = build(
                [(d["name"], d["expression"], d["meta"]) for d in definitions],
                domain)
            found = [[] for _ in definitions]
            for item in self.analysis:
                found[item.source].append(item)
            states = [self._state(items) for items in found]
        own = len(self.definitions)
        self.model.set_rows(
            [(d["name"], d["expression"], i >= own)
             for i, d in enumerate(definitions)], states)
        self.clear_button.setEnabled(bool(self.definitions))
        self._check_original()

        new = list(dict.fromkeys(
            d.name for d in self.analysis if d.error is None and not d.present))
        self.names = Names([*(v.name for v in variables), *new])
        items = ["Variable…", *variables, *new]
        if list(self.variable_model) != items:
            self.variable_model[:] = items
            self.variable_combo.setCurrentIndex(0)

    def setCaption(self, caption):
        # un flujo del add-on original llega sin sus ajustes, que solo aquel
        # sabe leer; lo único que lo delata es el título del widget
        super().setCaption(caption)
        self._caption = caption
        self._check_original()

    def _check_original(self):
        self.Warning.original_workflow(
            shown=self._caption.startswith(ORIGINAL_TITLE)
            and not self.definitions and not self.table_definitions)

    @staticmethod
    def _state(items):
        failed = next((d for d in items if d.error), None)
        if failed is not None:
            text = failed.error
            if len(items) > 1:
                text = f"{failed.name}: {text}"
            return text[:1].upper() + text[1:], True
        if items[0].present:
            return "Ya está calculada en los datos de entrada", False
        if len(items) > 1:
            return f"Genera {len(items)} variables: {items[0].name} … " \
                   f"{items[-1].name}", False
        uses = [f"{name}: {uses_text(found)}"
                for name, found in items[0].uses.items()]
        return "Usa " + "; ".join(uses) if uses else "Constante", False

    # ------------------------------------------------------------------
    # Aplicar
    # ------------------------------------------------------------------
    def _mark_stale(self):
        if self.data is not None:
            self.Warning.stale_output()
            self._show_status("Pendiente de aplicar ({} en la lista).".format(
                plural(len(self.definitions) + len(self.table_definitions),
                       "definición", "definiciones")))

    def _show_status(self, text):
        self.status_label.setText(text)
        self.apply_button.setText(
            "Cancelar" if self._can_cancel() else "Aplicar")

    def _can_cancel(self):
        return self.task is not None and not self.Warning.stale_output.is_shown()

    def _apply_or_cancel(self):
        if not self._can_cancel():
            self._apply()
        else:
            self.cancel()
            self.Warning.stale_output()
            self._show_status("Cálculo cancelado: la salida no ha cambiado.")

    def _apply(self):
        self.cancel()
        self.Error.calculation.clear()
        self.Error.invalid_definitions.clear()
        self.Warning.empty_variables.clear()
        self.Warning.stale_output.clear()
        if self.data is None:
            self.Outputs.data.send(None)
            self.Outputs.definitions.send(None)
            self._show_status("Sin datos de entrada.")
            return

        failed = [d for d in self.analysis if d.error]
        if failed:
            self.Error.invalid_definitions(summary_of(
                failed, lambda d: d.error))
        # lo que se edite mientras se calcula es para el cálculo siguiente
        self._calculated = [d for d in self.analysis if d.valid]
        if self.order:
            self.start(calculate, self.data, self.analysis, self.order)
            self._show_status("Calculando…")
        else:
            self._send(self.data, [])

    def _send(self, result, empty):
        if empty:
            rows = len(self.data)
            self.Warning.empty_variables(summary_of(
                empty, lambda d: why_empty(d, rows)))
        self.Outputs.data.send(result)
        self.Outputs.definitions.send(
            definitions_table(self.data.domain, self._calculated))
        count = len(self._calculated)
        if not self.Warning.stale_output.is_shown():
            self._show_status(
                "Aplicado: {} a la tabla.".format(
                    plural(count, "variable nueva añadida",
                           "variables nuevas añadidas")) if count
                else "Aplicado: sin variables nuevas, tabla original sin cambios.")
        else:
            self._show_status(self.status_label.text())

    # Cada tarea es un objeto Qt hijo del widget, con su resultado dentro, y
    # ConcurrentWidgetMixin no las borra: sin esto, el widget guardaría la
    # salida de todos los cálculos
    def _on_task_done(self, future):
        task = self.task
        super()._on_task_done(future)
        self._discard(task)

    def cancel(self):
        task = self.task
        super().cancel()
        self._discard(task)

    def _discard(self, task):
        if task is not None:
            self._cancelled.append(task)
        running = []
        for old in self._cancelled:
            if old.future is None or old.future.done():
                old.setParent(None)
                old.deleteLater()
            else:       # el hilo todavía la usa: se borrará la próxima vez
                running.append(old)
        self._cancelled = running

    def on_done(self, result):
        self._send(*result)

    def on_exception(self, ex):
        if isinstance(ex, CancelledError):
            return
        self.Outputs.data.send(None)
        self.Outputs.definitions.send(None)
        if isinstance(ex, MemoryError):
            self.Error.calculation("no hay memoria suficiente")
        else:
            self.Error.calculation(str(ex) or type(ex).__name__, exc_info=ex)
        self._show_status("No se han podido calcular las variables.")

    def on_partial_result(self, _):
        pass

    def onDeleteWidget(self):
        self.shutdown()
        self._discard(None)
        super().onDeleteWidget()

    # ------------------------------------------------------------------
    # Informe y ajustes
    # ------------------------------------------------------------------
    def send_report(self):
        definitions = self._all_definitions()
        if not definitions:
            self.report_items("Definiciones de variables", [("Lista", "vacía")])
            return
        rows = [("Variable", "Expresión", "Estado")]
        rows += [tuple(map(escape, (name, expression, state)))
                 for (name, expression, _), (state, _)
                 in zip(self.model.rows, self.model.states)]
        self.report_table("Definiciones de variables", rows, header_rows=1)

    @classmethod
    def migrate_settings(cls, settings, version):
        """Ajustes del Time Features Constructor de TimeFeatures-Orange."""
        if "descriptors" not in settings:
            return
        descriptors = settings.pop("descriptors")
        if not isinstance(descriptors, (list, tuple)):
            return
        definitions = clean_definitions([
            {key: getattr(d, key, None) for key in ("name", "expression", "meta")}
            for d in descriptors])
        # guardaba el shiftBatch y, además, las variables que había generado
        generated = set()
        for definition in definitions:
            try:
                generated.update(expand_batch(
                    definition["name"], definition["expression"]) or ())
            except ExpressionError:
                pass
        settings["definitions"] = [
            d for d in definitions
            if (d["name"], d["expression"].replace(" ", "")) not in generated]


def clean_definitions(value):
    """Definiciones guardadas en el formato actual; lo demás se descarta."""
    if not isinstance(value, (list, tuple)):
        return []
    return [{"name": d["name"], "expression": d["expression"],
             "meta": bool(d.get("meta"))}
            for d in value
            if isinstance(d, dict) and isinstance(d.get("name"), str)
            and isinstance(d.get("expression"), str)]


def plural(count, one, many):
    return f"{count} {one if count == 1 else many}"


def summary_of(definitions, reason):
    """Los nombres en la primera línea, que es la que se ve en el widget, y
    detrás el motivo de cada una."""
    shown = definitions[:MAX_SHOWN]
    names = ", ".join(d.name or "(sin nombre)" for d in shown)
    lines = [f"{d.name or '(sin nombre)'}: {reason(d)}" for d in shown]
    if len(definitions) > MAX_SHOWN:
        names += f" y {len(definitions) - MAX_SHOWN} más"
        lines.append(f"… y {len(definitions) - MAX_SHOWN} más")
    return "\n".join([names, *lines])


if __name__ == "__main__":  # pragma: no cover
    WidgetPreview(OWTimeFeatures).run(set_data=Table("iris"))
