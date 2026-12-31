from __future__ import annotations

# Selector de separador reutilizable (Procesar y Evaluar lo usan «promocionado» desde Designer):
# separador + modelo + ESTADO (listo / falta descargar / falta instalar) + instrumentos a separar.
# Aspecto: ui/separator_picker.ui. Antes de usar el separador hay que llamar a ensure_ready(): pregunta
# SIEMPRE antes de instalar o descargar algo.
#
# Lista de pistas, cuatro modos (set_instruments_mode):
#   "stems"   (por defecto) las pistas del separador elegido, para quedarte solo con algunas: lo que no marques
#             va a «Otros instrumentos». Si el separador deja elegir sus pistas (selectable_stems, como los 53
#             instrumentos de Mega 53), son esas y se le piden solo las marcadas.
#   "mega53"  solo con los separadores que dejan elegir sus pistas; con los demás no hay lista (nombre antiguo)
#   "custom"  la página da la lista; vale para cualquier separador
#   "hidden"  nunca se muestra

from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from app.gui import catalog_ui, icons
from app.gui.catalog_ui import DISABLED, ITEM_ROLE, NEEDS_DOWNLOAD, NEEDS_INSTALL, Readiness
from app.gui.i18n import Retranslatable, stem_name
from app.gui.theme import repolish, theme_manager
from app.gui.ui.ui_separator_picker import Ui_SeparatorPicker
from app.core.processors.separation.registry import separator_class
from app.core.processors.separation.stem_selection import OTHER, select_stems

@dataclass(frozen=True)
class StepSpec:
    """Un paso de separación como datos: qué separador, qué modelo y qué pistas (ver SeparatorPicker.spec)."""
    separator_id: str
    model_id: Optional[str]
    instruments: Optional[list[str]]                     # los que se le piden (separadores que dejan elegir)
    kept: Optional[list[str]]                            # con las que te quedas (el resto → «otros»)
    selectable: bool

    def make(self):
        """El separador, igual que SeparatorPicker.make()."""
        separator = catalog_ui.make_separator(self.separator_id, self.model_id, self.instruments)
        return separator if self.selectable else select_stems(separator, self.kept)


STATE_STYLE = {catalog_ui.READY: "ready", NEEDS_DOWNLOAD: "busy", NEEDS_INSTALL: "error", DISABLED: "error"}


class SeparatorPicker(Retranslatable, QWidget):
    changed = Signal()                                   # separador, modelo o instrumentos

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_SeparatorPicker()
        self.ui.setupUi(self)
        self._mode = "stems"
        self._preferred: Optional[set[str]] = None       # pistas a marcar por defecto (p. ej. las del dataset)
        self._choices: list[str] = []                    # modo "custom": nombres que ofrece la página
        self._list_for: Optional[str] = None             # para qué se rellenó la lista (no perder las marcas)
        self._custom_label = ""
        ui = self.ui
        ui.separatorCombo.currentIndexChanged.connect(lambda _i: self._on_separator())
        ui.modelCombo.currentIndexChanged.connect(lambda _i: self._on_model())
        ui.instrumentsList.itemChanged.connect(lambda _item: self.changed.emit())
        theme_manager().changed.connect(self.refresh)   # los iconos de estado cambian de color con el tema
        self.refresh()

    # ------------------------------------------------------------------ lo que ha elegido el usuario

    @property
    def separator_id(self) -> Optional[str]:
        item = catalog_ui.selected(self.ui.separatorCombo)
        return item.id if item else None

    @property
    def model_id(self) -> Optional[str]:
        item = catalog_ui.selected(self.ui.modelCombo)
        return item.id if item else None

    def readiness(self) -> Readiness:
        if self.separator_id is None:
            return Readiness(False, False)
        return catalog_ui.separator_readiness(self.separator_id, self.model_id)

    def checked_stems(self) -> list[str]:
        """Nombres marcados en la lista (vacía si la lista no se muestra)."""
        return catalog_ui.checked_instruments(self.ui.instrumentsList) if self._list_visible() else []

    def _selectable(self) -> tuple[str, ...]:
        """Pistas entre las que deja elegir el separador elegido (Mega 53: sus 53 instrumentos); vacío si no."""
        cls = separator_class(self.separator_id)
        return cls.selectable_stems() if cls else ()

    def _default_stems(self) -> tuple[str, ...]:
        cls = separator_class(self.separator_id)
        return cls.default_stems if cls else ()

    def instruments(self) -> Optional[list[str]]:
        """Pistas que hay que pedirle al separador si deja elegirlas (None con los demás o sin lista)."""
        if not self._selectable() or not self._list_visible():
            return None
        return [name for name in self.checked_stems() if name != OTHER]

    def kept_stems(self) -> Optional[list[str]]:
        """Modo «stems»: pistas con las que te quedas (sin «otros»). None = todas / no aplica."""
        if self._mode != "stems" or not self._list_visible():
            return None
        return [name for name in self.checked_stems() if name != OTHER]

    def model_stems(self) -> list[str]:
        """Pistas propias del separador elegido, en su orden (sin «otros»). Mega 53: sus 53 instrumentos."""
        if self.separator_id is None:
            return []
        if self._selectable():
            return list(self._selectable())
        try:
            return [s for s in catalog_ui.make_separator(self.separator_id, self.model_id).stems if s != OTHER]
        except Exception:
            return []

    def select(self, separator_id: str, model: Optional[str] = None, stems: Optional[list[str]] = None) -> bool:
        """Elige separador, modelo y pistas marcadas (las configuraciones recomendadas). False si no está."""
        ui = self.ui
        index = next((i for i in range(ui.separatorCombo.count())
                      if ui.separatorCombo.itemData(i).id == separator_id), -1)
        if index < 0:
            return False
        ui.separatorCombo.setCurrentIndex(index)
        self._on_separator(emit=False)                   # rellena modelos y lista aunque ya fuera el mismo
        if model is not None:
            row = next((i for i in range(ui.modelCombo.count()) if ui.modelCombo.itemData(i).id == model), -1)
            if row >= 0:
                ui.modelCombo.setCurrentIndex(row)
                self._on_model()
        if stems is not None and self._list_visible():
            wanted = set(stems)
            ui.instrumentsList.blockSignals(True)
            for i in range(ui.instrumentsList.count()):
                item = ui.instrumentsList.item(i)
                if item.flags() & Qt.ItemFlag.ItemIsEnabled:
                    item.setCheckState(Qt.CheckState.Checked if item.data(ITEM_ROLE) in wanted
                                       else Qt.CheckState.Unchecked)
            ui.instrumentsList.blockSignals(False)
        self._show_status()
        self.changed.emit()
        return True

    def set_preferred(self, stems: Optional[set[str]]) -> None:
        """Qué pistas marcar por defecto la próxima vez que se rellene la lista (None = las del modelo)."""
        self._preferred = set(stems) if stems else None
        self._list_for = None
        self._update_instruments()

    def supported_stems(self) -> set[str]:
        """Stems que puede entregar el separador elegido (Mega 53: cualquiera de sus instrumentos)."""
        if self.separator_id is None:
            return set()
        if self._selectable():
            return {*self._selectable(), "other"}
        try:
            return set(catalog_ui.make_separator(self.separator_id, self.model_id).stems)
        except Exception:
            return set()

    def output_stems(self) -> list[str]:
        """Pistas que ESCRIBIRÁ el separador (para calcular cuánto ocupa): las marcadas + «otros»."""
        chosen = self.instruments()
        if chosen is None:
            chosen = self.kept_stems()
        if chosen is not None:
            return [*chosen, OTHER]
        if self._selectable():
            return [*self._default_stems(), "other"]
        return sorted(self.supported_stems())

    def make(self):
        """Crea (o reutiliza) el separador elegido, quedándose solo con las pistas marcadas. Llama antes a
        ensure_ready(). Lanza ValueError si no hay ninguna pista marcada."""
        instruments = self.instruments()
        if instruments is not None and not instruments:
            raise ValueError(self.tr("Marca al menos un instrumento."))
        separator = catalog_ui.make_separator(self.separator_id, self.model_id, instruments)
        if self._selectable():
            return separator                              # ya calcula solo lo pedido (Mega 53)
        kept = self.kept_stems()
        if kept is not None and not kept:
            raise ValueError(self.tr("Marca al menos una pista."))
        return select_stems(separator, kept)

    def spec(self) -> "StepSpec":
        """Lo elegido, como datos (para la cola: se usa más tarde aunque cambies la pantalla). Lanza ValueError
        en los mismos casos que make()."""
        instruments = self.instruments()
        if instruments is not None and not instruments:
            raise ValueError(self.tr("Marca al menos un instrumento."))
        selectable = bool(self._selectable())
        kept = None if selectable else self.kept_stems()
        if kept is not None and not kept:
            raise ValueError(self.tr("Marca al menos una pista."))
        return StepSpec(self.separator_id, self.model_id, instruments, kept, selectable)

    def ensure_ready(self, jobs, resume: Callable[[], None]) -> bool:
        """True si se puede usar ya. Si falta instalar o descargar, lo pregunta y lo lanza; después llama a `resume`."""
        if self.separator_id is None:
            return False
        return catalog_ui.ensure_ready(self.window(), jobs, self.separator_id, self.model_id, resume)

    # ------------------------------------------------------------------ lista de instrumentos

    def set_instruments_mode(self, mode: str) -> None:
        self._mode = mode
        self._list_for = None
        self._update_instruments()

    def set_instrument_choices(self, names: list[str], label: str = "") -> None:
        """Modo "custom": la página dice qué nombres se ofrecen (se marcan los que el separador puede entregar)."""
        self._mode, self._choices, self._list_for = "custom", list(names), None
        if label:
            self._custom_label = label
        self._update_instruments()

    def _list_visible(self) -> bool:
        if self._mode == "hidden" or self.separator_id is None:
            return False
        if self._mode == "custom":
            return bool(self._choices)
        if self._mode == "stems":
            return bool(self.model_stems())
        return bool(self._selectable())

    def _update_instruments(self) -> None:
        ui = self.ui
        visible = self._list_visible()
        ui.instrumentsBox.setVisible(visible)
        if not visible:
            return
        key = f"{self._mode}:{self.separator_id}:{self.model_id}:{','.join(self._choices)}:{sorted(self._preferred or [])}"
        if key == self._list_for:
            return                                       # misma lista: se respetan las marcas del usuario
        self._list_for = key
        if self._mode == "custom":
            supported = self.supported_stems()
            catalog_ui.fill_instruments(ui.instrumentsList, self._choices, set(self._choices) & supported)
            ui.instrumentsList.blockSignals(True)
            for i in range(ui.instrumentsList.count()):
                item = ui.instrumentsList.item(i)
                if item.data(ITEM_ROLE) not in supported:          # este modelo no entrega ese stem
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                    item.setToolTip(self.tr("El separador elegido no separa esta pista: queda dentro de «Otros instrumentos»."))
            ui.instrumentsList.blockSignals(False)
            if self._custom_label:
                ui.instrumentsLabel.setText(self._custom_label)
        elif self._mode == "stems":
            names = self.model_stems()
            default = set(self._default_stems() or names)   # por defecto, las que dice el separador o todas
            checked = (self._preferred & set(names)) if self._preferred and self._preferred & set(names) else default
            catalog_ui.fill_instruments(ui.instrumentsList, names, checked)
            ui.instrumentsLabel.setText(self.tr("Pistas que te quedas (lo que no marques va a «Otros instrumentos»)"))
        else:
            catalog_ui.fill_instruments(ui.instrumentsList, list(self._selectable()), set(self._default_stems()))

    # ------------------------------------------------------------------ refresco y estado

    def refresh(self) -> None:
        """Vuelve a leer qué hay instalado y descargado (tras instalar algo, al mostrar la página…)."""
        catalog_ui.fill_separators(self.ui.separatorCombo)
        self._on_separator(emit=False)

    def _on_separator(self, emit: bool = True) -> None:
        ui = self.ui
        ui.modelCombo.setVisible(catalog_ui.fill_models(ui.modelCombo, self.separator_id))
        item = catalog_ui.selected(ui.separatorCombo)
        ui.descriptionLabel.setText(item.detail if item and item.installed else "")
        ui.descriptionLabel.setVisible(bool(ui.descriptionLabel.text()))
        self._update_instruments()
        self._show_status()
        if emit:
            self.changed.emit()

    def _on_model(self) -> None:
        self._update_instruments()
        self._show_status()
        self.changed.emit()

    def _show_status(self) -> None:
        ui = self.ui
        readiness = self.readiness()
        if readiness.state == DISABLED:
            text = readiness.reason
        elif readiness.state == NEEDS_INSTALL:
            plan = catalog_ui.install_plan(self.separator_id) if self.separator_id else None
            what = plan.title if plan else readiness.reason
            text = self.tr("Falta instalar: {0}. Se te preguntará antes de instalarlo.").format(what)
        elif readiness.state == NEEDS_DOWNLOAD:
            size = catalog_ui.format_size(readiness.download_bytes)
            text = (self.tr("Falta descargar el modelo ({0}). Se te preguntará antes de descargarlo.").format(size)
                    if size else self.tr("Falta descargar el modelo. Se te preguntará antes de descargarlo."))
        else:
            text = self.tr("Listo para usar (no necesita conexión)")
        ui.statusLabel.setText(text)
        ui.statusLabel.setProperty("state", STATE_STYLE[readiness.state])
        repolish(ui.statusLabel)
        ui.statusIcon.setProperty("themeIcon", catalog_ui.STATE_ICONS[readiness.state])
        icons.apply_label_icons(self)

    def showEvent(self, event) -> None:
        self.refresh()
        super().showEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        catalog_ui.fit_list_height(self.ui.instrumentsList)     # más ancho = caben más por fila = menos alto

    def retranslate(self) -> None:
        marks = self.checked_stems()
        self._list_for = None
        self.refresh()
        for i in range(self.ui.instrumentsList.count()):             # mismas marcas, nombres en el idioma nuevo
            item = self.ui.instrumentsList.item(i)
            item.setText(stem_name(item.data(ITEM_ROLE)))
            if item.flags() & Qt.ItemFlag.ItemIsEnabled:
                item.setCheckState(Qt.CheckState.Checked if item.data(ITEM_ROLE) in marks else Qt.CheckState.Unchecked)
