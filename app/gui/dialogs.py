from __future__ import annotations

# Ventanas emergentes MODALES (bloquean el resto de la aplicación hasta responder) y preferencias simples
# que se recuerdan entre sesiones (la última carpeta abierta, etc.).

from pathlib import Path
from typing import Optional, Sequence

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from app.gui.i18n import translate
from app.services.library_service import SUPPORTED_AUDIO_EXTENSIONS


# --------------------------------------------------------------------------- preferencias

def prefs() -> QSettings:
    # En Windows va al registro; en Linux a ~/.config/SongScanner/SongScanner.conf
    from app.gui.preferences import preferences
    return preferences()


def last_folder(key: str = "last_audio_folder") -> str:
    value = prefs().value(key, "")
    return value if value and Path(value).is_dir() else str(Path.home())


def remember_folder(path: Path, key: str = "last_audio_folder") -> None:
    folder = path if path.is_dir() else path.parent
    prefs().setValue(key, str(folder))


# --------------------------------------------------------------------------- archivos

def audio_filter() -> str:
    patterns = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_AUDIO_EXTENSIONS))
    return translate("Dialogs", "Audio ({0})").format(patterns)


def is_supported_audio(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS


def choose_audio_file(parent: QWidget) -> Optional[Path]:
    """Diálogo de abrir archivo que empieza en la última carpeta usada y solo muestra formatos compatibles."""
    name, _ = QFileDialog.getOpenFileName(parent, translate("Dialogs", "Elegir canción"), last_folder(), audio_filter())
    if not name:
        return None
    path = Path(name)
    if not is_supported_audio(path):
        warn(parent, translate("Dialogs", "Formato no compatible"),
             translate("Dialogs", "«{0}» no es un formato compatible.\n\nFormatos: {1}").format(
                 path.name, ", ".join(sorted(SUPPORTED_AUDIO_EXTENSIONS))))
        return None
    remember_folder(path)
    return path


def choose_audio_files(parent: QWidget) -> list[Path]:
    """Como choose_audio_file, pero se pueden elegir varias canciones a la vez (Ctrl / Mayús + clic)."""
    names, _ = QFileDialog.getOpenFileNames(parent, translate("Dialogs", "Elegir canciones"), last_folder(), audio_filter())
    paths = [Path(n) for n in names]
    bad = [p.name for p in paths if not is_supported_audio(p)]
    if bad:
        warn(parent, translate("Dialogs", "Formato no compatible"),
             translate("Dialogs", "Se omiten {0} archivo(s) que no son de un formato compatible: {1}").format(
                 len(bad), ", ".join(bad[:5]) + ("…" if len(bad) > 5 else "")))
    paths = [p for p in paths if is_supported_audio(p)]
    if paths:
        remember_folder(paths[0])
    return paths


def choose_folder(parent: QWidget, title: str, key: str) -> Optional[Path]:
    name = QFileDialog.getExistingDirectory(parent, title, last_folder(key))
    if not name:
        return None
    remember_folder(Path(name), key)
    return Path(name)


# --------------------------------------------------------------------------- avisos modales

def ask(parent: QWidget, title: str, text: str, details: str = "") -> bool:
    """Pregunta Sí/No (No a la izquierda, Sí a la derecha; Esc = No). Es modal: hasta que no se responde no se puede
    tocar nada más de la aplicación."""
    from app.gui.dialogs_ui.choice_dialog import ChoiceDialog
    dialog = ChoiceDialog(parent, title, text, [("no", translate("Dialogs", "No")), ("yes", translate("Dialogs", "Sí"))],
                          details, cancel=False)
    return dialog.ask() == "yes"


def choose(parent: QWidget, title: str, text: str, actions: Sequence[tuple[str, str]], details: str = "",
           default: Optional[str] = None, icon: str = "question") -> Optional[str]:
    """Pregunta con Cancelar a la izquierda y las respuestas a la derecha. `actions` = [(clave, texto)] (1 o 2; la
    última es la principal). Devuelve la clave pulsada o None (Cancelar / Esc). Modal."""
    from app.gui.dialogs_ui.choice_dialog import ChoiceDialog
    return ChoiceDialog(parent, title, text, actions, details, default, icon).ask()


def ask_save(parent: QWidget, title: str, text: str, details: str = "", default: str = "save") -> Optional[str]:
    """Tres salidas: "save" (Guardar), "discard" (No guardar) o None (Cancelar: no hacer nada). Modal.
    `default` = el botón que se pulsa con Intro ("save" o "discard")."""
    return choose(parent, title, text, [("discard", translate("Dialogs", "No guardar")),
                                        ("save", translate("Dialogs", "Guardar"))], details, default)


def ask_text(parent: QWidget, title: str, label: str, text: str = "") -> Optional[str]:
    """Pide un texto (Cancelar a la izquierda, Aceptar a la derecha). None si se cancela."""
    from app.gui.dialogs_ui.choice_dialog import ChoiceDialog
    dialog = ChoiceDialog(parent, title, label, [("ok", translate("Dialogs", "Aceptar"))])
    dialog.ui.textEdit.setText(text)
    dialog.ui.textEdit.show()
    dialog.ui.textEdit.setFocus()
    return dialog.ui.textEdit.text() if dialog.ask() == "ok" else None


def ask_item(parent: QWidget, title: str, label: str, items: Sequence[str], current: int = 0) -> Optional[int]:
    """Elige una opción de una lista desplegable. Devuelve su posición, o None si se cancela."""
    from app.gui.dialogs_ui.choice_dialog import ChoiceDialog
    dialog = ChoiceDialog(parent, title, label, [("ok", translate("Dialogs", "Aceptar"))])
    dialog.ui.itemCombo.addItems(list(items))
    dialog.ui.itemCombo.setCurrentIndex(current)
    dialog.ui.itemCombo.show()
    return dialog.ui.itemCombo.currentIndex() if dialog.ask() == "ok" else None


def warn(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


def info(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)
