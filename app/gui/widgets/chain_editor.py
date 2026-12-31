from __future__ import annotations

# Editor de una CADENA de separadores: uno o varios pasos, cada uno con su separador, su modelo y las pistas
# con las que te quedas. Paso 1 separa la canción; cada paso siguiente trabaja sobre «Otros instrumentos» del
# anterior (lo que nadie ha separado todavía) y añade sus pistas. Ejemplo:
#
#     Paso 1 · SCNet   → me quedo con Batería        (voz, bajo y el resto → «otros»)
#     Paso 2 · Mega 53  → sobre «otros»: Guitarra     (lo demás sigue en «otros»)
#     Resultado: Batería, Guitarra, Otros
#
# Si dos pasos dan la misma pista (p. ej. voz en los dos), se SUMAN: el segundo recupera la voz que el primero
# se dejó. Aspecto: ui/chain_editor.ui (la cadena) y ui/chain_step.ui (cada paso). Lo usan Procesar (una cadena)
# y Evaluar (una cadena por modelo a comparar).

from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QWidget

from app.core.processors.separation.chained_separator import ChainedSeparator
from app.gui import catalog_ui, icons
from app.gui.i18n import Retranslatable, stem_name
from app.gui.ui.ui_chain_editor import Ui_ChainEditor
from app.gui.ui.ui_chain_step import Ui_ChainStep
from app.gui.widgets.separator_picker import StepSpec

MAX_STEPS = 5


@dataclass(frozen=True)
class ChainSpec:
    """Una cadena de separadores como datos (ChainEditor.spec()): se guarda en la cola y se usa cuando le toca,
    aunque mientras tanto hayas cambiado lo elegido en pantalla."""
    steps: tuple[StepSpec, ...]
    description: str                                     # «SCNet (Batería) → Mega 53 (Guitarra)»
    output_stems: tuple[str, ...]

    def make(self):
        separators = [step.make() for step in self.steps]
        return separators[0] if len(separators) == 1 else ChainedSeparator(separators)


def ensure_chain_ready(parent: QWidget, jobs, spec: ChainSpec, resume: Callable[[], None]) -> bool:
    """Como ChainEditor.ensure_ready, pero con una cadena guardada: pregunta e instala/descarga lo que falte."""
    return all(catalog_ui.ensure_ready(parent, jobs, step.separator_id, step.model_id, resume) for step in spec.steps)


class ChainStep(Retranslatable, QFrame):
    """Un paso: cabecera (Paso N, flechas, quitar) + SeparatorPicker."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_ChainStep()
        self.ui.setupUi(self)
        icons.apply_label_icons(self)
        self.index = 0

    @property
    def picker(self):
        return self.ui.picker

    def set_index(self, index: int, total: int) -> None:
        self.index = index
        ui = self.ui
        ui.stepTitleLabel.setText(self.tr("Paso {0}").format(index + 1))
        ui.stepHintLabel.setText(self.tr("separa la canción") if index == 0
                                 else self.tr("trabaja sobre «Otros instrumentos» del paso {0}").format(index))
        many = total > 1
        for button in (ui.moveUpButton, ui.moveDownButton, ui.removeStepButton):
            button.setVisible(many)
        ui.moveUpButton.setEnabled(index > 0)
        ui.moveDownButton.setEnabled(index < total - 1)

    def retranslate(self) -> None:
        parent = self.parent()
        total = len(parent.findChildren(ChainStep)) if parent is not None else 1
        self.set_index(self.index, max(total, 1))


class ChainEditor(Retranslatable, QFrame):
    changed = Signal()
    remove_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ui = Ui_ChainEditor()
        self.ui.setupUi(self)
        self._steps: list[ChainStep] = []
        self._preferred: Optional[set[str]] = None
        self.ui.addStepButton.clicked.connect(lambda: self.add_step())
        self.ui.removeChainButton.clicked.connect(self.remove_requested)
        self.set_header(None)
        self.add_step()

    # ------------------------------------------------------------------ cabecera (Evaluar la usa; Procesar no)

    def set_header(self, title: Optional[str], removable: bool = False) -> None:
        ui = self.ui
        ui.chainTitleLabel.setVisible(title is not None)
        ui.chainTitleLabel.setText(title or "")
        ui.removeChainButton.setVisible(removable)
        ui.chainSummaryLabel.setVisible(title is not None)
        self._show_summary()

    # ------------------------------------------------------------------ pasos

    @property
    def steps(self) -> list[ChainStep]:
        return list(self._steps)

    def add_step(self, separator_id: Optional[str] = None) -> ChainStep:
        if len(self._steps) >= MAX_STEPS:
            return self._steps[-1]
        step = ChainStep(self)
        if self._preferred:
            step.picker.set_preferred(self._preferred)
        if separator_id is not None:
            combo = step.picker.ui.separatorCombo
            for i in range(combo.count()):
                if combo.itemData(i).id == separator_id:
                    combo.setCurrentIndex(i)
                    break
        step.picker.changed.connect(self._on_changed)
        step.ui.removeStepButton.clicked.connect(lambda _c=False, s=step: self.remove_step(s))
        step.ui.moveUpButton.clicked.connect(lambda _c=False, s=step: self.move_step(s, -1))
        step.ui.moveDownButton.clicked.connect(lambda _c=False, s=step: self.move_step(s, 1))
        self._steps.append(step)
        self.ui.stepsLayout.addWidget(step)
        self._renumber()
        self._on_changed()
        return step

    def apply(self, separator_id: str, model: Optional[str] = None, stems: Optional[list[str]] = None) -> bool:
        """Deja un solo paso con ese separador, modelo y pistas (configuraciones recomendadas de Procesar)."""
        for step in self._steps[1:]:
            self.remove_step(step)
        return self._steps[0].picker.select(separator_id, model, stems)

    def remove_step(self, step: ChainStep) -> None:
        if step not in self._steps or len(self._steps) == 1:
            return
        self._steps.remove(step)
        self.ui.stepsLayout.removeWidget(step)
        step.hide()
        step.deleteLater()
        self._renumber()
        self._on_changed()

    def move_step(self, step: ChainStep, offset: int) -> None:
        index = self._steps.index(step)
        target = index + offset
        if not 0 <= target < len(self._steps):
            return
        self._steps[index], self._steps[target] = self._steps[target], self._steps[index]
        for s in self._steps:
            self.ui.stepsLayout.removeWidget(s)
        for s in self._steps:
            self.ui.stepsLayout.addWidget(s)
        self._renumber()
        self._on_changed()

    def _renumber(self) -> None:
        for index, step in enumerate(self._steps):
            step.set_index(index, len(self._steps))
        self.ui.addStepButton.setEnabled(len(self._steps) < MAX_STEPS)

    def set_preferred(self, stems: Optional[set[str]]) -> None:
        """Pistas a marcar por defecto en cada paso (Evaluar pasa las del dataset)."""
        self._preferred = set(stems) if stems else None
        for step in self._steps:
            step.picker.set_preferred(self._preferred)

    # ------------------------------------------------------------------ resultado

    def output_stems(self) -> list[str]:
        """Pistas finales de la cadena (en orden, «otros» al final)."""
        names: list[str] = []
        for step in self._steps:
            for name in step.picker.output_stems():
                if name != "other" and name not in names:
                    names.append(name)
        return [*names, "other"]

    def describe(self) -> str:
        """«SCNet (Batería) → Mega 53 (Guitarra)»: para títulos y resúmenes."""
        parts = []
        for step in self._steps:
            item = step.picker.ui.separatorCombo.currentData()
            name = item.label if item is not None else "?"
            model = step.picker.model_id
            kept = [s for s in step.picker.output_stems() if s != "other"]
            label = f"{name} {model}" if model else name
            parts.append(f"{label} ({', '.join(stem_name(s) for s in kept)})" if kept else label)
        return " → ".join(parts)

    def make(self):
        """El separador de la cadena (uno solo si solo hay un paso). Lanza ValueError si un paso no tiene pistas."""
        separators = []
        for step in self._steps:
            try:
                separators.append(step.picker.make())
            except ValueError as exc:
                raise ValueError(self.tr("Paso {0}: {1}").format(step.index + 1, exc)) from exc
        return separators[0] if len(separators) == 1 else ChainedSeparator(separators)

    def spec(self) -> ChainSpec:
        """Lo elegido, como datos. Lanza ValueError si un paso no tiene pistas (como make())."""
        steps = []
        for step in self._steps:
            if step.picker.separator_id is None:
                raise ValueError(self.tr("Paso {0}: elige un separador.").format(step.index + 1))
            try:
                steps.append(step.picker.spec())
            except ValueError as exc:
                raise ValueError(self.tr("Paso {0}: {1}").format(step.index + 1, exc)) from exc
        return ChainSpec(tuple(steps), self.describe(), tuple(self.output_stems()))

    def ensure_ready(self, jobs, resume: Callable[[], None]) -> bool:
        """Comprueba (y pregunta) paso a paso: si alguno necesita instalar o descargar, se lanza y se para aquí."""
        return all(step.picker.ensure_ready(jobs, resume) for step in self._steps)

    def refresh(self) -> None:
        for step in self._steps:
            step.picker.refresh()

    # ------------------------------------------------------------------ interno

    def _on_changed(self) -> None:
        self._show_summary()
        self.changed.emit()

    def _show_summary(self) -> None:
        if self.ui.chainSummaryLabel.isVisibleTo(self) or self.ui.chainTitleLabel.text():
            self.ui.chainSummaryLabel.setText(self.describe() if self._steps else "")

    def retranslate(self) -> None:
        self._renumber()
        self._show_summary()
