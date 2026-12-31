from __future__ import annotations

# Une el catálogo del backend (qué separadores, modelos y transcriptores hay) con la interfaz.
#
#   * readiness(...)  → ¿está el PAQUETE instalado? ¿están los PESOS descargados? ¿cuánto ocupan?
#     Vale para cualquier separador: lo pregunta a su clase (has_weights, weights_downloaded, weights_size… en
#     base.py), así que uno nuevo funciona aquí sin tocar este archivo. Los combos muestran SIEMPRE ese estado.
#   * ensure_ready(...) → antes de usar un separador: si falta el paquete o los pesos, lo PREGUNTA SIEMPRE
#     con una ventana modal (nunca se descarga nada sin avisar). La instalación/descarga va en segundo
#     plano (JobManager.run_setup) y, al terminar, se REANUDA lo que el usuario había pedido (`resume`).

import importlib.util
import subprocess
from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QComboBox, QListWidget, QListWidgetItem, QWidget

from app.config import distribution
from app.core.processors.separation import registry
from app.core.processors.separation.registry import separator_class
from app.core.processors.transcription.registry import get_transcriber
from app.core.synth import provision
from app.core.synth.fluid import fluidsynth_available
from app.core.synth.soundfont import find_soundfont
from app.gui import dialogs, icons
from app.gui.i18n import stem_name, translate
from app.gui.jobs import JobManager, SetupCancelled
from app.terminal.catalog import CatalogItem, model_items, separator_items, transcriber_items
from app.terminal.installers import InstallPlan, can_install, plan_for, run_plan

ITEM_ROLE = Qt.ItemDataRole.UserRole
FLAGS_ROLE = Qt.ItemDataRole.UserRole - 1          # flags del elemento en el QStandardItemModel del combo
READY, NEEDS_DOWNLOAD, NEEDS_INSTALL, DISABLED = "ready", "download", "install", "disabled"
STATE_ICONS = {READY: "circle-check", NEEDS_DOWNLOAD: "download", NEEDS_INSTALL: "circle-alert", DISABLED: "x"}
STATE_ORDER = {READY: 0, NEEDS_DOWNLOAD: 1, NEEDS_INSTALL: 2, DISABLED: 3}


# ------------------------------------------------------------------------------- estado

@dataclass(frozen=True)
class Readiness:
    installed: bool                # el paquete de Python está instalado
    downloaded: bool               # los pesos del modelo están en disco (True si no necesita)
    download_bytes: int = 0        # tamaño de la descarga pendiente (0 = desconocido)
    reason: str = ""               # por qué no se puede usar (texto del backend)
    disabled: bool = False         # apagado en esta versión (app/config/distribution.py)

    @property
    def state(self) -> str:
        if self.disabled:
            return DISABLED
        if not self.installed:
            return NEEDS_INSTALL
        return READY if self.downloaded else NEEDS_DOWNLOAD

    @property
    def ready(self) -> bool:
        return self.state == READY


def format_size(size: int) -> str:
    if size <= 0:
        return ""
    if size >= 1e9:
        return f"{size / 1e9:.2f} GB"
    if size >= 1e6:
        return f"{size / 1e6:.0f} MB"
    return f"{max(1, round(size / 1e3))} KB"


def _separator_item(separator_id: str) -> Optional[CatalogItem]:
    return next((i for i in separator_items() if i.id == separator_id), None)


def _weights(separator_id: str, model: Optional[str] = None) -> tuple[bool, int]:
    """(¿pesos en disco?, bytes de la descarga) del separador (y su modelo). Sin pesos: (True, 0)."""
    cls = separator_class(separator_id)
    if cls is None or not cls.has_weights:
        return True, 0                                   # no usa pesos (el demo)
    ready = cls.weights_downloaded(model)
    return ready, 0 if ready else cls.weights_size(model)


def separator_readiness(separator_id: str, model: Optional[str] = None) -> Readiness:
    """Estado de un separador. Si tiene varios modelos, `model` dice de cuál se miran los pesos (None = solo el
    paquete)."""
    if separator_id in distribution.components() and not distribution.is_enabled(separator_id):
        return Readiness(False, False, 0, distribution.reason(separator_id), disabled=True)
    item = _separator_item(separator_id)
    if item is None:
        return Readiness(False, False, 0, translate("Catalog", "Separador desconocido"))
    if not item.installed:
        return Readiness(False, False, 0, item.detail)
    if item.placeholder:
        return Readiness(True, True)
    cls = separator_class(separator_id)
    if cls is not None and cls.models() and model is None:
        return Readiness(True, True)                      # varios modelos: los pesos se miran al elegir uno
    downloaded, size = _weights(separator_id, model)
    return Readiness(True, downloaded, size)


def state_text(readiness: Readiness, what: str = "model") -> str:
    """Texto corto del estado para combos y etiquetas."""
    if readiness.state == DISABLED:
        return translate("Catalog", "no incluido en esta versión")
    if readiness.state == NEEDS_INSTALL:
        return translate("Catalog", "falta instalar")
    if readiness.state == NEEDS_DOWNLOAD:
        size = format_size(readiness.download_bytes)
        return (translate("Catalog", "falta descargar ({0})").format(size) if size
                else translate("Catalog", "falta descargar"))
    return translate("Catalog", "descargado") if what == "model" else translate("Catalog", "instalado")


# ------------------------------------------------------------------------------- combos

def _fill(combo: QComboBox, rows: list[tuple[CatalogItem, Readiness, str]]) -> None:
    """Rellena un combo con (elemento, estado, texto del estado). Conserva la selección y no emite señales."""
    current = combo.currentData(ITEM_ROLE).id if combo.currentData(ITEM_ROLE) else None
    combo.blockSignals(True)
    combo.clear()
    rows = sorted(rows, key=lambda r: (r[0].placeholder, STATE_ORDER[r[1].state]))   # listos primero, demos al final
    for item, readiness, text in rows:
        combo.addItem(icons.icon(STATE_ICONS[readiness.state]), f"{item.label}   ·   {text}", item)
        row = combo.count() - 1
        combo.setItemData(row, readiness.reason if readiness.state == DISABLED else item.detail, Qt.ItemDataRole.ToolTipRole)
        if readiness.state == DISABLED:                  # se ve (en gris, con el motivo) pero no se puede elegir
            # Rol UserRole - 1 = las «flags» del elemento en el modelo del combo; 0 = desactivado. (No se usa
            # combo.model().item(): crea objetos de Python que se quedan colgando al vaciar el combo.)
            combo.setItemData(row, 0, FLAGS_ROLE)
    selectable = [i for i in range(combo.count()) if combo.itemData(i, FLAGS_ROLE) != 0]
    index = next((i for i in selectable if combo.itemData(i).id == current), selectable[0] if selectable else 0)
    combo.setCurrentIndex(index)
    combo.blockSignals(False)


def fill_separators(combo: QComboBox) -> None:
    rows = []
    for item in separator_items():
        readiness = separator_readiness(item.id)
        rows.append((item, readiness, state_text(readiness, "package" if readiness.ready else "model")))
    _fill(combo, rows)


def fill_models(combo: QComboBox, separator_id: Optional[str]) -> bool:
    """Rellena los modelos del separador con su estado. Devuelve False si el separador no tiene varios modelos."""
    items = model_items(separator_id) if separator_id else []
    package = separator_readiness(separator_id) if separator_id else Readiness(True, True)
    rows = []
    for item in items:
        readiness = Readiness(package.installed, item.installed)
        rows.append((item, readiness, state_text(readiness)))
    _fill(combo, rows)
    return bool(items)


def fill_transcribers(combo: QComboBox) -> None:
    rows = []
    for item in transcriber_items():
        off = not distribution.is_enabled(item.id)
        readiness = Readiness(item.installed, True, reason=distribution.reason(item.id) if off else
                              ("" if item.installed else item.detail), disabled=off)
        rows.append((item, readiness, state_text(readiness, "package")))
    _fill(combo, rows)


def fill_instruments(widget: QListWidget, names: list[str], checked: Optional[set[str]] = None) -> None:
    """Lista marcable de pistas / instrumentos (`checked` = las marcadas; None = todas)."""
    checked = set(names) if checked is None else checked
    widget.blockSignals(True)
    widget.clear()
    for name in names:
        entry = QListWidgetItem(stem_name(name))
        entry.setData(ITEM_ROLE, name)
        entry.setFlags(entry.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        entry.setCheckState(Qt.CheckState.Checked if name in checked else Qt.CheckState.Unchecked)
        widget.addItem(entry)
    # Todas las celdas igual de anchas (la más larga + la casilla): si no, la lista en columnas recorta los nombres
    metrics = widget.fontMetrics()
    widest = max((metrics.horizontalAdvance(widget.item(i).text()) for i in range(widget.count())), default=80)
    cell = QSize(widest + 96, 34)                         # texto + casilla + márgenes del tema
    for i in range(widget.count()):
        widget.item(i).setSizeHint(cell)
    widget.blockSignals(False)
    fit_list_height(widget)


MAX_LIST_ROWS = 4                                         # más filas → barra de scroll


def fit_list_height(widget: QListWidget) -> None:
    """Alto de la lista en columnas = las filas que ocupa (hasta MAX_LIST_ROWS): sin huecos vacíos debajo."""
    if widget.count() == 0:
        return
    cell = widget.item(0).sizeHint()
    width = max(cell.width(), widget.viewport().width() or widget.width() or cell.width())
    per_row = max(1, width // max(1, cell.width()))
    rows = min(MAX_LIST_ROWS, -(-widget.count() // per_row))
    height = rows * cell.height() + 2 * widget.frameWidth() + 6
    widget.setMinimumHeight(height)
    widget.setMaximumHeight(height)


def checked_instruments(widget: QListWidget) -> list[str]:
    return [widget.item(i).data(ITEM_ROLE) for i in range(widget.count())
            if widget.item(i).checkState() == Qt.CheckState.Checked]


def selected(combo: QComboBox) -> Optional[CatalogItem]:
    return combo.currentData(ITEM_ROLE)


# ------------------------------------------------------------------------------- crear objetos

def make_separator(separator_id: str, model: Optional[str] = None, instruments: Optional[list[str]] = None):
    """El separador con el modelo y las pistas elegidas (cada separador dice cómo en su `options`)."""
    return registry.make_separator(separator_id, model, instruments)


def make_transcriber(transcriber_id: str):
    return get_transcriber(transcriber_id)


# ------------------------------------------------------------------------------- instalar / descargar

def _busy(parent: QWidget) -> None:
    dialogs.warn(parent, translate("Catalog", "Hay un trabajo en curso"),
                 translate("Catalog", "Espera a que termine el trabajo actual y vuelve a intentarlo."))


def _install_work(plan: InstallPlan):
    """Trabajo de fondo que ejecuta los comandos de pip del plan (con el `run_plan` de la terminal)."""
    def work(progress, is_cancelled):
        class _Log:                                     # run_plan solo necesita `write`
            @staticmethod
            def write(text: str) -> None:
                progress(-1.0, text.strip()[:90])

        def runner(command, _console) -> int:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                       encoding="utf-8", errors="replace")
            try:
                for line in process.stdout:
                    if is_cancelled():
                        process.terminate()
                        raise SetupCancelled()
                    if line.strip():
                        progress(-1.0, line.strip()[:90])
            finally:
                process.stdout.close()
            return process.wait()

        if not run_plan(plan, _Log(), runner):
            raise RuntimeError(translate("Catalog", "No se pudo instalar {0}. Mira el registro para ver el error de pip.").format(plan.title))
        return plan.title
    return work


def ensure_installed(parent: QWidget, jobs: JobManager, item: CatalogItem, resume: Callable[[], None]) -> bool:
    """True si ya se puede usar. Si no, pregunta (modal) y lanza la instalación; al acabar llama a `resume`."""
    if not distribution.is_enabled(item.id):
        dialogs.warn(parent, translate("Catalog", "No disponible"), distribution.reason(item.id))
        return False
    if item.installed:
        return True
    plan = install_plan(item.id)
    if plan is None:
        dialogs.warn(parent, translate("Catalog", "No se puede instalar automáticamente"),
                     translate("Catalog", "«{0}» no está disponible.\n\n{1}").format(item.label, item.detail))
        return False
    possible, reason = can_install()
    if not possible:
        dialogs.warn(parent, translate("Catalog", "No se puede instalar"), reason)
        return False
    commands = "\n".join(" ".join(c) for c in plan.commands)
    if not dialogs.ask(parent, translate("Catalog", "Falta un componente"),
                       translate("Catalog", "«{0}» no está instalado. ¿Quieres instalarlo ahora?").format(item.label),
                       translate("Catalog", "{0}\n\nSe ejecutará:\n{1}").format(plan.note, commands)):
        return False
    if not jobs.run_setup(translate("Catalog", "Instalando {0}").format(plan.title), _install_work(plan),
                          on_success=lambda _r: resume()):
        _busy(parent)
    return False


def install_plan(component_id: str) -> Optional[InstallPlan]:
    """Plan de instalación de un componente. Los separadores dicen ellos mismos qué necesitan (PyTorch, paquetes)."""
    return plan_for(component_id)


def cancellable_work(fetch: Callable[[Callable], object], result=None):
    """Trabajo de fondo para jobs.run_setup que llama a `fetch(progreso)`. Se puede cancelar entre bloque y bloque.
    Devuelve `result` (o lo que devuelva `fetch` si no se da)."""
    def work(progress, is_cancelled):
        def report(fraction, message=""):
            if is_cancelled():
                raise SetupCancelled()
            progress(fraction, message)

        try:
            value = fetch(report)
        except SetupCancelled:
            raise
        except Exception:
            if is_cancelled():                           # el backend envuelve la cancelación en su propio error
                raise SetupCancelled() from None
            raise
        return value if result is None else result
    return work


def _download_work(separator_id: str, model: Optional[str]):
    """Trabajo de fondo que descarga los pesos de un separador (su `fetch_weights`)."""
    def fetch(report):
        cls = separator_class(separator_id)
        if cls is not None and cls.has_weights:
            cls.fetch_weights(model, report)
        else:
            make_separator(separator_id, model).prepare(report)
    return cancellable_work(fetch, model or separator_id)


def ensure_ready(parent: QWidget, jobs: JobManager, separator_id: str, model: Optional[str],
                 resume: Callable[[], None]) -> bool:
    """
    True si el separador (y su modelo) se puede usar YA, sin conexión. Si falta algo, lo pregunta siempre:
    primero instalar el paquete, después descargar los pesos. Tras cada paso se llama a `resume`.
    """
    item = _separator_item(separator_id)
    if item is None:
        return False
    readiness = separator_readiness(separator_id, model)
    if readiness.state == DISABLED:
        dialogs.warn(parent, translate("Catalog", "No disponible"), readiness.reason)
        return False
    if readiness.state == NEEDS_INSTALL:
        return ensure_installed(parent, jobs, item, resume)
    if readiness.state == NEEDS_DOWNLOAD:
        name = model or item.label
        size = format_size(readiness.download_bytes)
        question = (translate("Catalog", "El modelo «{0}» no está descargado. ¿Descargarlo ahora ({1})?").format(name, size)
                    if size else translate("Catalog", "El modelo «{0}» no está descargado. ¿Descargarlo ahora?").format(name))
        if not dialogs.ask(parent, translate("Catalog", "Modelo no descargado"), question,
                           translate("Catalog", "Necesita conexión a Internet (solo esta vez). Puedes seguir usando "
                                                "la aplicación mientras se descarga.")):
            return False
        if not jobs.run_setup(translate("Catalog", "Descargando el modelo {0}").format(name),
                              _download_work(separator_id, model), on_success=lambda _r: resume()):
            _busy(parent)
        return False
    return True


def ensure_synth(parent: QWidget, jobs: JobManager, resume: Callable[[], None]) -> bool:
    """Lo mismo que `_ensure_synth_ready` de la terminal, pero con ventanas: pyfluidsynth, FluidSynth y SoundFont."""
    def start(title: str, work) -> bool:
        if not jobs.run_setup(title, work, on_success=lambda _r: resume()):
            _busy(parent)
        return False

    if importlib.util.find_spec("fluidsynth") is None:
        item = CatalogItem("pyfluidsynth", "pyfluidsynth", False, translate("Catalog", "Enlace de Python a FluidSynth"))
        return ensure_installed(parent, jobs, item, resume)
    ok, reason = fluidsynth_available()
    if not ok:
        if not provision.can_download_fluidsynth():
            dialogs.warn(parent, translate("Catalog", "Falta FluidSynth"), reason)
            return False
        if not dialogs.ask(parent, translate("Catalog", "Falta FluidSynth"),
                           translate("Catalog", "Falta la librería FluidSynth (LGPL-2.1). ¿Descargar FluidSynth {0} (~{1:.1f} MB)?")
                           .format(provision.FLUIDSYNTH_VERSION, provision.FLUIDSYNTH_BYTES / 1e6),
                           translate("Catalog", "Origen: {0}").format(provision.FLUIDSYNTH_URL)):
            return False
        return start(translate("Catalog", "Descargando FluidSynth"), lambda progress, _c: provision.download_fluidsynth(progress))
    if find_soundfont(None) is None:
        if not dialogs.ask(parent, translate("Catalog", "Falta un SoundFont"),
                           translate("Catalog", "No hay ningún SoundFont (.sf2). ¿Descargar GeneralUser GS (~{0:.0f} MB)?")
                           .format(provision.SOUNDFONT_BYTES / 1e6),
                           translate("Catalog", "Su licencia permite usarlo también comercialmente.\nOrigen: {0}")
                           .format(provision.SOUNDFONT_URL)):
            return False
        return start(translate("Catalog", "Descargando el SoundFont"), lambda progress, _c: provision.download_soundfont(progress))
    return True


# ------------------------------------------------------------------------------- museval (métrica opcional)

def museval_installed() -> bool:
    import importlib
    importlib.invalidate_caches()                         # por si se acaba de instalar en esta misma sesión
    return importlib.util.find_spec("museval") is not None


def ensure_museval(parent: QWidget, jobs: JobManager, resume: Callable[[], None]) -> bool:
    """True si museval está instalado. Si no, pregunta si instalarlo (pip, en segundo plano) y luego llama a `resume`."""
    if not distribution.is_enabled("museval"):
        dialogs.warn(parent, translate("Catalog", "No disponible"), distribution.reason("museval"))
        return False
    if museval_installed():
        return True
    from app.terminal.installers import museval_plan
    allowed, reason = can_install()
    if not allowed:
        dialogs.warn(parent, translate("Catalog", "museval no está instalado"), reason)
        return False
    plan = museval_plan()
    command = "\n".join(" ".join(c) for c in plan.commands)
    if not dialogs.ask(parent, translate("Catalog", "Instalar museval"),
                       translate("Catalog", "Para calcular el SDR de museval hay que instalarlo. ¿Instalarlo ahora?"),
                       f"{plan.note}\n\n{command}"):
        return False
    if not jobs.run_setup(translate("Catalog", "Instalando {0}").format("museval"), _install_work(plan),
                          lambda _r: resume()):
        _busy(parent)
    return False
