from __future__ import annotations

# Opciones (ui/options_page.ui): menú de secciones a la izquierda, una página por sección.
#   Idioma, Apariencia, Colores → se guardan en el .env (idioma, modo) o en las preferencias (densidad, colores)
#   Audio                       → salida de audio (SONGSCANNER_AUDIO_OUTPUT)
#   Componentes                 → descargar / borrar lo que se descarga bajo demanda (app/core/downloads.py) y
#                                 desinstalar SongScanner (app/core/uninstall.py)
#   Avanzado (.env)             → formulario generado a partir del .env.example; Guardar / Descartar / Restablecer
#   Acerca de                   → versión, licencia, licencias de terceros y qué incluye esta versión
#
# Las filas del formulario y los botones de color se crean en código porque dependen de datos
# (las variables del .env.example y los colores de theme_config.py), igual que los docks de pista.

import os
import sys
from typing import Optional

from PySide6.QtCore import QProcess, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (QApplication, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout, QWidget)

from app.config import about, distribution
from app.core import downloads, uninstall
from app.gui import catalog_ui, dialogs, env_editor, i18n, icons, theme_config
from app.gui.i18n import Retranslatable, translate
from app.gui.theme import align_forms, theme_manager
from app.gui.ui.ui_options_page import Ui_OptionsPage
from app.gui.widgets import particles


def _theme_text(text: str) -> str:
    """Los nombres de theme_config.py están marcados con QT_TRANSLATE_NOOP("Theme", …): se traducen aquí."""
    return translate("Theme", text)


OUTPUT_ENV_KEY = "SONGSCANNER_AUDIO_OUTPUT"


class OptionsPage(Retranslatable, QWidget):
    background_changed = Signal(bool)                      # fondo animado sí / no
    output_device_changed = Signal(str)                    # salida de audio elegida ("" = la predeterminada)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_OptionsPage()
        self.ui.setupUi(self)
        icons.apply_label_icons(self)
        align_forms(self)
        self.theme = theme_manager()
        self._swatches: dict[str, QPushButton] = {}
        self._color_labels: dict[str, QLabel] = {}
        self._editors: dict[str, QWidget] = {}
        self._loaded: dict[str, str] = {}
        ui = self.ui

        # ---- idioma y apariencia
        self._fill_combos()
        self._build_color_grid()
        self._sync_appearance()
        ui.languageCombo.currentIndexChanged.connect(lambda _i: self._on_language(ui.languageCombo.currentData()))
        ui.modeCombo.currentIndexChanged.connect(lambda _i: self._on_mode(ui.modeCombo.currentData()))
        ui.densityCombo.currentIndexChanged.connect(lambda _i: self.theme.set_density(ui.densityCombo.currentData()))
        ui.resetColorsButton.clicked.connect(self.theme.reset_colors)
        ui.backgroundCheck.setChecked(particles.background_mode() == particles.PARTICLES)
        ui.backgroundCheck.toggled.connect(self._on_background)
        self.theme.changed.connect(self._sync_appearance)
        self.theme.changed.connect(lambda: icons.apply_label_icons(self))
        # ---- menú de secciones (botones de la izquierda, en el mismo orden que las páginas de sectionStack)
        for index, button in enumerate(ui.sectionGroup.buttons()):
            ui.sectionGroup.setId(button, index)
        ui.sectionGroup.idClicked.connect(ui.sectionStack.setCurrentIndex)
        ui.sectionStack.setCurrentIndex(0)

        # ---- audio
        self._fill_outputs()
        ui.outputCombo.activated.connect(lambda _i: self._on_output(ui.outputCombo.currentData()))
        ui.refreshOutputsButton.clicked.connect(self._fill_outputs)

        # ---- componentes (las descargas y la desinstalación usan la cola de trabajos: ver setup)
        self.jobs = None
        self._measured: set[str] = set()                # descargas cuyo tamaño ya se ha preguntado (una vez)
        ui.uninstallButton.clicked.connect(self.uninstall)
        self._fill_components()

        # ---- .env
        ui.saveEnvButton.clicked.connect(self.save_env)
        ui.reloadEnvButton.clicked.connect(self.load_env)
        ui.resetEnvButton.clicked.connect(self.reset_env)
        ui.openEnvFolderButton.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(env_editor.env_target_path().parent))))
        self.load_env()

        # ---- acerca de
        self._doc_dialog: Optional[QDialog] = None
        ui.thirdPartyButton.clicked.connect(
            lambda: self.show_document(about.license_file("THIRD_PARTY_LICENSES.md"), self.tr("Licencias de terceros")))
        ui.licenseButton.clicked.connect(
            lambda: self.show_document(about.license_file("LICENSE"), self.tr("Licencia de SongScanner")))
        ui.openLicensesButton.clicked.connect(self._open_licenses)
        self._fill_about()

    def setup(self, jobs) -> None:
        """La ventana principal le da la cola de trabajos: las descargas van en segundo plano, como en Procesar."""
        self.jobs = jobs
        jobs.busy_changed.connect(lambda _busy: self._fill_components())
        self._fill_components()

    def retranslate(self) -> None:
        # Todo lo que esta página crea por código: desplegables, etiquetas de color y el formulario del .env
        self._fill_combos()
        self._fill_components()
        for key, label in self._color_labels.items():
            label.setText(_theme_text(theme_config.COLOR_LABELS[key]))
        self._sync_appearance()
        self._fill_outputs()
        self.load_env()
        self._fill_about()

    # =============================================================================== idioma y modo

    def _fill_combos(self) -> None:
        ui = self.ui
        combos = (
            (ui.languageCombo, [("", self.tr("Automático (idioma del sistema)"))]
             + [(code, name) for code, name in i18n.LANGUAGES.items()], i18n.configured()),
            (ui.modeCombo, [(m, _theme_text(t)) for m, t in theme_config.MODE_LABELS.items()], self.theme.mode),
            (ui.densityCombo, [(v, _theme_text(t)) for t, v in theme_config.DENSITIES.items()], self.theme.density),
        )
        for combo, items, current in combos:
            combo.blockSignals(True)              # rellenar no debe disparar «ha cambiado»
            combo.clear()
            for data, text in items:
                combo.addItem(text, data)
            combo.setCurrentIndex(max(0, combo.findData(current)))
            combo.blockSignals(False)
        if not self.theme.enabled:
            ui.colorsBox.setEnabled(False)
            ui.modeCombo.setEnabled(False)
            ui.colorsHelp.setText(self.tr("El tema está desactivado (SONGSCANNER_THEME=none en el .env)."))

    def _on_language(self, code: str) -> None:
        i18n.set_language(code)                   # cambia en caliente y lo guarda en el .env
        self._set_editor_value(i18n.ENV_KEY, code)

    def _on_background(self, on: bool) -> None:
        value = particles.PARTICLES if on else particles.NONE
        env_editor.set_env_value(particles.ENV_KEY, value)       # se guarda en el .env, como el tema y el idioma
        os.environ[particles.ENV_KEY] = value
        self._set_editor_value(particles.ENV_KEY, value)
        self.background_changed.emit(on)                          # la ventana principal enciende / apaga el fondo

    def go_to_section(self, index: int) -> None:
        button = self.ui.sectionGroup.button(index)
        if button is not None:
            button.setChecked(True)
        self.ui.sectionStack.setCurrentIndex(index)

    # =============================================================================== acerca de

    def _component_names(self) -> dict[str, str]:
        # Los separadores salen con el nombre que declara su clase (display_name): no hace falta listarlos aquí.
        return {
            "basic_pitch": "Basic Pitch", "drums_dsp": self.tr("Transcriptor de batería"),
            "score": self.tr("Partituras"), "synth": self.tr("Sonido sintetizado (FluidSynth)"),
            "museval": "museval",
        }

    def _fill_about(self) -> None:
        """Versión y lo que incluye. Solo se nombra lo incluido: lo que esta versión no lleva ni se menciona."""
        ui = self.ui
        ui.versionLabel.setText(self.tr("Versión {0} · {1}").format(about.VERSION, about.COPYRIGHT))
        names = self._component_names()
        groups = ((self.tr("Separadores"), "separator"), (self.tr("Transcripción"), "transcriber"),
                  (self.tr("Extras"), "feature"))
        lines = []
        for title, kind in groups:
            included = [names.get(cid, c.name) for cid, c in distribution.components().items()
                        if c.kind == kind and distribution.is_enabled(cid)]
            if included:
                lines.append(f"<b>{title}:</b> {', '.join(included)}")
        ui.componentsLabel.setText("<br>".join(lines))

    def show_document(self, path, title: str) -> Optional[QDialog]:
        """Enseña un archivo de licencia en una ventana (los .md con índice, el resto como texto)."""
        from pathlib import Path
        path = Path(path)
        if not path.is_file():
            dialogs.warn(self, title, self.tr("No se encuentra {0}.").format(str(path)))
            return None
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.resize(900, 680)
        layout = QVBoxLayout(dialog)
        if path.suffix.lower() == ".md":
            from app.gui.widgets.doc_viewer import DocViewer
            viewer = DocViewer(dialog)
            viewer.ui.tocTitleLabel.setText(self.tr("Apartados"))
            viewer.ui.tocSearchEdit.setPlaceholderText(self.tr("Buscar…"))
            viewer.load_file(path)
        else:
            viewer = QPlainTextEdit(dialog)
            viewer.setReadOnly(True)
            viewer.setPlainText(path.read_text(encoding="utf-8", errors="replace"))
            viewer.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(viewer)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, dialog)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        self._doc_dialog = dialog
        dialog.show()
        return dialog

    def _open_licenses(self) -> None:
        folder = about.licenses_folder()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder if folder.is_dir() else about.license_root())))

    # =============================================================================== componentes

    def _fill_components(self) -> None:
        """Una fila por descarga (nombre, estado, Descargar / Eliminar). Se rehace al terminar cada trabajo."""
        grid = self.ui.downloadsGrid
        while grid.count():
            widget = grid.takeAt(0).widget()
            if widget is not None:
                widget.setParent(None)                 # fuera ya (deleteLater tarda): sin botones viejos colgando
                widget.deleteLater()
        busy = self.jobs is None or self.jobs.is_busy          # sin cola (o con un trabajo en marcha) no se toca nada
        titles = {downloads.SEPARATOR: self.tr("Modelos de separación"), downloads.SYNTH: self.tr("Sonido sintetizado")}
        row, kind, unknown = 0, None, []
        for item in downloads.catalog():
            if item.kind != kind:
                kind = item.kind
                grid.addWidget(QLabel(f"<b>{titles[kind]}</b>"), row, 0, 1, 3)
                row += 1
            ready = item.downloaded()
            if not ready and not item.size and item.measure and item.id not in self._measured:
                unknown.append(item)
            state = QLabel(catalog_ui.state_text(catalog_ui.Readiness(True, ready, 0 if ready else item.size)))
            state.setProperty("role", "muted")
            button = QPushButton(icons.icon("trash-2" if ready else "download"),
                                 self.tr("Eliminar") if ready else self.tr("Descargar"))
            button.setEnabled(not busy)
            button.clicked.connect(lambda _c=False, it=item, r=ready: self.remove_download(it) if r
                                   else self.start_download(it))
            grid.addWidget(QLabel(item.name), row, 0)
            grid.addWidget(state, row, 1)
            grid.addWidget(button, row, 2)
            row += 1
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(row, 1)
        if unknown and self.jobs is not None:            # tamaños que no se saben: se preguntan en segundo plano
            self._measured.update(item.id for item in unknown)
            self.jobs.light.run(lambda: [item.measure() for item in unknown], lambda _sizes: self._fill_components())
        installed = uninstall.install_root() is not None
        self.ui.uninstallButton.setEnabled(installed)
        self.ui.uninstallButton.setToolTip("" if installed else self.tr(
            "Solo se puede desinstalar la versión instalada (en desarrollo borraría el proyecto)."))

    def start_download(self, item: downloads.Download) -> None:
        if self.jobs is None:
            return
        if not self.jobs.run_setup(self.tr("Descargando {0}").format(item.name),
                                   catalog_ui.cancellable_work(item.fetch, item.id),
                                   on_success=lambda _r: self._fill_components()):
            catalog_ui._busy(self)

    def remove_download(self, item: downloads.Download) -> None:
        if self.jobs is not None and self.jobs.is_busy:      # podría estar usándolo
            catalog_ui._busy(self)
            return
        if not dialogs.ask(self, self.tr("Eliminar"), self.tr("¿Borrar «{0}» del disco?").format(item.name),
                           self.tr("Se volverá a pedir descargarlo la próxima vez que haga falta.")):
            return
        try:
            item.remove()
        except OSError as exc:
            dialogs.warn(self, self.tr("No se pudo eliminar"),
                         self.tr("«{0}» está en uso. Reinicia SongScanner y vuelve a intentarlo.\n\n{1}")
                         .format(item.name, exc))
        self._fill_components()

    def uninstall(self) -> None:
        """Confirmar escribiendo «SongScanner» → ¿exportar las canciones? → cerrar y borrar la carpeta."""
        root = uninstall.install_root()
        if root is None:
            return
        if self.jobs is not None and self.jobs.is_busy:
            catalog_ui._busy(self)
            return
        title = self.tr("Desinstalar SongScanner")
        text = dialogs.ask_text(
            self, title, self.tr("Se borrará {0} con todo lo que contiene.\n\nPara confirmarlo, escribe {1}:")
            .format(root, uninstall.CONFIRM_WORD))
        if text is None:
            return
        if text.strip() != uninstall.CONFIRM_WORD:
            dialogs.warn(self, title, self.tr("No has escrito {0}: no se ha desinstalado nada.")
                         .format(uninstall.CONFIRM_WORD))
            return
        answer = dialogs.choose(
            self, title, self.tr("¿Exportar tus canciones antes de desinstalar?"),
            [("no", self.tr("No exportar")), ("yes", self.tr("Exportar"))],
            self.tr("Se copian a la carpeta que elijas: una carpeta por canción, con su nombre, "
                    "sus pistas y sus transcripciones."))
        if answer is None:
            return
        if answer == "no":
            self._finish_uninstall(root, None)
            return
        folder = dialogs.choose_folder(self, self.tr("Carpeta donde exportar las canciones"), "last_export_folder")
        if folder is None:
            return
        if uninstall.is_inside(folder, root):
            dialogs.warn(self, title, self.tr("Elige una carpeta fuera de {0}: esa se va a borrar.").format(root))
            return
        if self.jobs is None:
            self._finish_uninstall(root, uninstall.export_library(folder))
        elif not self.jobs.run_setup(self.tr("Exportando las canciones"),
                                     lambda progress, _cancelled: uninstall.export_library(folder, progress=progress),
                                     on_success=lambda target: self._finish_uninstall(root, target)):
            catalog_ui._busy(self)

    def _finish_uninstall(self, root, exported) -> None:
        from app.config.settings import settings
        message = self.tr("SongScanner se cerrará y se borrará {0}.").format(root)
        message += "\n\n" + self.tr("Mientras se borra verás una ventana de progreso y, al terminar, "
                                     "un aviso confirmando que se ha borrado todo.")
        if exported:
            message += "\n\n" + self.tr("Tus canciones están en {0}.").format(exported)
        if not uninstall.is_inside(settings.DATA_DIR, root):
            message += "\n\n" + self.tr("Tus datos están fuera de esa carpeta ({0}) y no se borran.").format(
                settings.DATA_DIR)
        dialogs.info(self, self.tr("Desinstalar SongScanner"), message)
        if not self.window().close():                  # se ha cancelado (resultados sin guardar, trabajo en curso)
            return
        texts = uninstall.RemovalTexts(              # los ve el proceso que borra, ya con SongScanner cerrado
            title=self.tr("Desinstalar SongScanner"),
            removing=self.tr("Borrando SongScanner…\n\n{0}\n\nNo apagues el equipo hasta que termine."),
            done=self.tr("SongScanner se ha desinstalado correctamente.\n\nSe ha borrado todo {0}."),
            failed=self.tr("No se ha podido borrar todo {0}.\n\nPuede que algún programa esté usando esa "
                           "carpeta: ciérralo y bórrala a mano."),
            open_folder=self.tr("¿Abrir la carpeta para borrarla a mano?"))
        try:
            uninstall.schedule_removal(root, texts)
        except OSError as exc:                         # no se ha podido lanzar el proceso que borra
            dialogs.warn(None, self.tr("Desinstalar SongScanner"),
                         self.tr("No se ha podido borrar {0} automáticamente: bórrala a mano cuando se cierre "
                                 "SongScanner.\n\n{1}").format(root, exc))
        QApplication.quit()

    # =============================================================================== audio

    def _fill_outputs(self) -> None:
        """Salidas de audio del sistema; la primera opción sigue a la predeterminada (cambia si la cambias en Windows)."""
        from app.core.audio.audio_engine import AudioEngine
        combo = self.ui.outputCombo
        current = os.getenv(OUTPUT_ENV_KEY, "")
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(self.tr("Predeterminada del sistema"), "")
        for device_id, name in AudioEngine.output_devices():
            combo.addItem(name, device_id)
        index = combo.findData(current)
        if index < 0 and current:                  # la elegida no está conectada ahora: se enseña igual
            combo.addItem(self.tr("{0} (no conectada)").format(current), current)
            index = combo.count() - 1
        combo.setCurrentIndex(max(0, index))
        combo.blockSignals(False)

    def _on_output(self, device_id: str) -> None:
        env_editor.set_env_value(OUTPUT_ENV_KEY, device_id)
        os.environ[OUTPUT_ENV_KEY] = device_id
        self._set_editor_value(OUTPUT_ENV_KEY, device_id)
        self.output_device_changed.emit(device_id)                # la ventana principal se lo pasa al motor

    def _on_mode(self, mode: str) -> None:
        self.theme.set_mode(mode)                 # aplica el tema y lo guarda en el .env
        self._set_editor_value("SONGSCANNER_THEME", mode)

    # =============================================================================== colores

    def _build_color_grid(self) -> None:
        grid = self.ui.colorsGrid
        for index, (key, text) in enumerate(theme_config.COLOR_LABELS.items()):
            row, col = divmod(index, 2)
            label = QLabel(_theme_text(text))
            swatch = QPushButton()
            swatch.setProperty("colorSwatch", True)
            swatch.clicked.connect(lambda _c=False, k=key: self._pick_color(k))
            grid.addWidget(label, row, col * 2)
            grid.addWidget(swatch, row, col * 2 + 1)
            self._swatches[key] = swatch
            self._color_labels[key] = label

    def _sync_appearance(self) -> None:
        ui = self.ui
        for combo, value in ((ui.modeCombo, self.theme.mode), (ui.densityCombo, self.theme.density)):
            combo.blockSignals(True)
            combo.setCurrentIndex(max(0, combo.findData(value)))
            combo.blockSignals(False)
        mode_name = _theme_text(theme_config.MODE_LABELS[self.theme.mode]).lower()
        ui.colorsBox.setTitle(self.tr("Colores del modo {0}").format(mode_name))
        palette = self.theme.palette()
        changed = self.theme.overrides()
        for key, swatch in self._swatches.items():
            color = getattr(palette, key)
            # el estilo propio del botón gana a la hoja global: así cada uno muestra su color
            swatch.setStyleSheet(f"background: {color}; color: {self._readable(color)};")
            swatch.setText(color.upper() + (" •" if key in changed else ""))
            swatch.setToolTip(self.tr("Cambiar «{0}»").format(_theme_text(theme_config.COLOR_LABELS[key])))

    @staticmethod
    def _readable(color: str) -> str:
        c = QColor(color)
        return "#000000" if (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) > 150 else "#FFFFFF"

    def _pick_color(self, key: str) -> None:
        current = QColor(self.theme.color(key))
        title = self.tr("Color: {0}").format(_theme_text(theme_config.COLOR_LABELS[key]))
        color = QColorDialog.getColor(current, self, title)            # modal
        if color.isValid():
            self.theme.set_color(key, color.name().upper())

    # =============================================================================== .env

    def load_env(self) -> None:
        """(Re)construye el formulario con los valores actuales del .env."""
        layout = self.ui.envLayout
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._editors.clear()
        path = env_editor.env_target_path()
        self._loaded = env_editor.read_env(path)
        status = "" if path.is_file() else self.tr("  (todavía no existe: se creará al guardar)")
        self.ui.envPathLabel.setText(
            self.tr("Archivo: {0}").format(path) + status + "\n"
            + self.tr("Los cambios se aplican al reiniciar SongScanner. Deja un campo vacío para usar el valor por defecto."))
        text = env_editor.example_text()
        if not text:
            layout.addWidget(QLabel(self.tr("No se encuentra el .env.example.")))
            return
        for section in env_editor.parse_example(text):
            # Títulos y descripciones salen del .env.example (no se traducen: es un archivo de configuración)
            box = QGroupBox(section.title)
            form = QFormLayout(box)
            for entry in section.entries:
                editor = self._make_editor(entry, self._loaded.get(entry.key, "" if entry.optional else entry.example))
                label = QLabel(entry.key)
                label.setToolTip(entry.description or entry.key)
                editor.setToolTip(entry.description or entry.key)
                form.addRow(label, editor)
            layout.addWidget(box)
        layout.addStretch(1)
        align_forms(self.ui.envContents)

    def _make_editor(self, entry: env_editor.EnvEntry, value: str) -> QWidget:
        if entry.kind == "choice":
            combo = QComboBox()
            choices = env_editor.choices_for(entry.key)
            for choice in choices:
                default = self.tr("(por defecto: {0})").format(entry.example) if entry.example else self.tr("(por defecto)")
                combo.addItem(choice or default, choice)
            if value and value not in choices:
                combo.addItem(value, value)
            combo.setCurrentIndex(max(0, combo.findData(value)))
            self._editors[entry.key] = combo
            return combo
        edit = QLineEdit(value)
        edit.setPlaceholderText(entry.example or self.tr("(vacío = valor por defecto)"))
        edit.setClearButtonEnabled(True)
        self._editors[entry.key] = edit
        if entry.kind == "text":
            return edit
        row = QWidget()
        row.setObjectName("envRow")              # transparente en el QSS
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        browse = QToolButton()
        browse.setIcon(icons.icon("folder-open"))
        browse.setToolTip(self.tr("Elegir carpeta") if entry.kind == "folder" else self.tr("Elegir archivo"))
        browse.clicked.connect(lambda _c=False, e=edit, k=entry.kind: self._browse(e, k))
        h.addWidget(edit, 1)
        h.addWidget(browse)
        return row

    def _set_editor_value(self, key: str, value: str) -> None:
        """Refleja en el formulario un valor que se ha guardado desde otra parte (idioma, modo)."""
        self._loaded[key] = value
        editor = self._editors.get(key)
        if isinstance(editor, QComboBox):
            index = editor.findData(value)
            if index < 0:
                editor.addItem(value, value)
                index = editor.count() - 1
            editor.setCurrentIndex(index)
        elif isinstance(editor, QLineEdit):
            editor.setText(value)

    def _browse(self, edit: QLineEdit, kind: str) -> None:
        start = edit.text() or str(env_editor.env_target_path().parent)
        if kind == "folder":
            path = QFileDialog.getExistingDirectory(self, self.tr("Elegir carpeta"), start)
        else:
            path, _ = QFileDialog.getOpenFileName(self, self.tr("Elegir archivo"), start)
        if path:
            edit.setText(path)

    def _values(self) -> dict[str, str]:
        values = dict(self._loaded)                      # conserva las variables que no salen en el formulario
        for key, editor in self._editors.items():
            values[key] = (editor.currentData() if isinstance(editor, QComboBox) else editor.text()).strip()
        return values

    def save_env(self) -> None:
        path = env_editor.env_target_path()
        values = self._values()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(env_editor.render_env(env_editor.example_text(), values), encoding="utf-8")
        except OSError as exc:
            dialogs.warn(self, self.tr("No se pudo guardar"), f"{path}\n\n{exc}")
            return
        language = values.get(i18n.ENV_KEY, "")
        if i18n.resolve(language) != i18n.current():
            i18n.set_language(language, persist=False)    # el idioma se puede aplicar ya, sin reiniciar
        self.load_env()
        self._offer_restart(self.tr("Configuración guardada."))

    def reset_env(self) -> None:
        path = env_editor.env_target_path()
        if not dialogs.ask(self, self.tr("Restablecer configuración"),
                           self.tr("¿Sustituir el .env por una copia de .env.example?"),
                           self.tr("Se perderán los valores actuales de:\n{0}").format(path)):
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(env_editor.example_text(), encoding="utf-8")
        except OSError as exc:
            dialogs.warn(self, self.tr("No se pudo restablecer"), str(exc))
            return
        self.load_env()
        self._offer_restart(self.tr("Se ha restablecido el .env a partir de .env.example."))

    def _offer_restart(self, message: str) -> None:
        if dialogs.ask(self, self.tr("Reiniciar"),
                       message + "\n\n" + self.tr("¿Reiniciar SongScanner ahora para aplicar los cambios?")):
            self.restart_app()

    def restart_app(self) -> None:
        from app.config.settings import PROJECT_ROOT
        from app.config.runtime import is_frozen
        window = self.window()
        if not window.close():                           # puede cancelarse (hay un trabajo en curso)
            return
        if is_frozen():
            QProcess.startDetached(sys.executable, sys.argv[1:])
        else:
            QProcess.startDetached(sys.executable, ["-m", "app"], str(PROJECT_ROOT))
