"""La interfaz nueva arranca, navega y abre una canción (sin pantalla: QT_QPA_PLATFORM=offscreen)."""
import os
import time

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _wait(app, condition, seconds=30):
    end = time.time() + seconds
    while time.time() < end and not condition():
        app.processEvents()
        time.sleep(0.02)


def test_main_window_pages_and_player(app, tmp_path):
    from app.core.audio.wav import write_wav
    from app.core.processors.separation.registry import get_separator
    from app.core.storage.stem_store import StemStore
    from app.gui.main_window import MainWindow
    from app.services.separation_service import SeparationService

    store = StemStore(tmp_path / "lib")
    song = tmp_path / "tono.wav"
    t = np.linspace(0, 2, 2 * 44100, endpoint=False)
    write_wav(song, np.stack([np.sin(2 * np.pi * 440 * t) * 0.3] * 2, axis=1).astype(np.float32))
    SeparationService(store).separate_song(song, get_separator("demo"))

    window = MainWindow(store=store)
    for page in range(4):
        window.go_to(page)
    assert window.ui.libraryPage.ui.songList.count() == 1

    entry = store.list_songs()[0]
    window.open_song(entry, entry.separations[0])
    player = window.ui.playerPage
    _wait(app, lambda: len(player._docks) > 0)
    assert len(player._docks) == 1 + len(entry_stems(store, entry))
    player.set_solo("bass", True)
    player.reset_layout()
    window.jobs.shutdown()
    window.engine.close()


def entry_stems(store, entry):
    return store.load(entry.song_id, entry.separations[0]).stems


def test_benchmark_feedback_levels():
    from app.gui import evaluation_feedback as fb
    summary = {"tracks": 1, "rtf": 0.5, "stems": {
        "vocals": {"sdr": {"median": 9.0, "mean": 9.0}},
        "bass": {"sdr": {"median": 1.0, "mean": 1.0}, "captured_db": {"median": -5.0, "mean": -5.0}}}}
    levels = [reading.level for reading in fb.benchmark_readings(summary)]
    assert fb.GOOD in levels and fb.BAD in levels
    headers, rows = fb.benchmark_rows(summary)
    assert len(rows) == 2 and headers[0] == "Pista"


EXAMPLE = """# Cabecera del ejemplo

APP_NAME=SongScanner

# --- Carpetas ---------------------------------
# Carpeta de datos
DATA_DIR=data
# LOG_DIR=data/logs

LOG_LEVEL=INFO
"""


def test_env_editor_roundtrip():
    from app.gui import env_editor
    sections = env_editor.parse_example(EXAMPLE)
    assert [s.title for s in sections] == ["General", "Carpetas"]
    data_dir, log_dir = sections[1].entries[:2]
    assert data_dir.description == "Carpeta de datos" and data_dir.kind == "folder" and not data_dir.optional
    assert log_dir.optional
    text = env_editor.render_env(EXAMPLE, {"APP_NAME": "Mi App", "DATA_DIR": "D:/datos", "LOG_DIR": "",
                                           "LOG_LEVEL": "DEBUG", "EXTRA": "1"})
    assert 'APP_NAME="Mi App"' in text and "DATA_DIR=D:/datos" in text
    assert "# LOG_DIR=data/logs" in text            # opcional vacía: sigue comentada
    assert "EXTRA=1" in text                          # las que no están en el ejemplo se conservan


def test_env_read(tmp_path):
    from app.gui import env_editor
    env = tmp_path / ".env"
    env.write_text('APP_NAME="Mi App"\n# COMENTADA=1\nLOG_LEVEL=DEBUG\n', encoding="utf-8")
    assert env_editor.read_env(env) == {"APP_NAME": "Mi App", "LOG_LEVEL": "DEBUG"}


def test_options_page_saves_and_resets(app, tmp_path, monkeypatch):
    from app.gui import dialogs, env_editor
    from app.gui.pages.options_page import OptionsPage
    target = tmp_path / ".env"
    monkeypatch.setattr(env_editor, "env_target_path", lambda: target)
    monkeypatch.setattr(env_editor, "example_text", lambda: EXAMPLE)
    monkeypatch.setattr(dialogs, "ask", lambda *a, **k: True)
    monkeypatch.setenv("SONGSCANNER_LANGUAGE", "es")
    page = OptionsPage()
    monkeypatch.setattr(page, "restart_app", lambda: None)
    page._loaded["SONGSCANNER_LANGUAGE"] = "es"        # que guardar no cambie el idioma de los demás tests
    page._editors["DATA_DIR"].setText("otra/carpeta")
    page.save_env()
    assert "DATA_DIR=otra/carpeta" in target.read_text(encoding="utf-8")
    page.reset_env()
    assert target.read_text(encoding="utf-8") == EXAMPLE


def test_theme_modes_and_colors(app, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings
    from app.gui import theme
    from app.gui.theme import material_xml, render_qss, theme_manager
    from app.gui.theme_config import DARK, LIGHT
    ini = str(tmp_path / "prefs.ini")                 # no tocar las preferencias reales del usuario
    monkeypatch.setattr(theme, "_settings", lambda: QSettings(ini, QSettings.Format.IniFormat))
    from app.gui import env_editor                     # el modo se guarda en el .env: uno temporal
    monkeypatch.setattr(env_editor, "env_target_path", lambda: tmp_path / ".env")
    monkeypatch.setattr(env_editor, "example_text", lambda: EXAMPLE)
    manager = theme_manager()
    qss = render_qss(LIGHT)
    assert DARK.primary in material_xml(DARK) and "$primary" not in qss and LIGHT.accent in qss
    manager.set_mode("light")
    assert "SONGSCANNER_THEME=light" in (tmp_path / ".env").read_text(encoding="utf-8")
    manager.set_color("icon", "#123456")
    assert manager.color("icon") == "#123456"
    manager.reset_colors()
    assert manager.color("icon") == LIGHT.icon
    manager.set_mode("dark")


def test_check_ui_accepts_the_base():
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, str(root / "scripts" / "check_ui.py")], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


# ------------------------------------------------------------------------------------------- idiomas

def test_translation_switches_live_and_is_saved(app, tmp_path, monkeypatch):
    from app.gui import env_editor, i18n
    from app.gui.pages.library_page import LibraryPage
    monkeypatch.setattr(env_editor, "env_target_path", lambda: tmp_path / ".env")
    monkeypatch.setattr(env_editor, "example_text", lambda: EXAMPLE)
    page = LibraryPage()
    try:
        i18n.set_language("en")
        app.processEvents()
        assert i18n.current() == "en"
        assert page.ui.pageTitle.text() == "Library"                       # texto del .ui (retranslateUi)
        assert i18n.stem_name("drums") == "Drums" and i18n.stem_name("bass_synth") == "Bass (synthesized)"
        assert "SONGSCANNER_LANGUAGE=en" in (tmp_path / ".env").read_text(encoding="utf-8")
    finally:
        i18n.set_language("es", persist=False)
        app.processEvents()
    assert page.ui.pageTitle.text() == "Biblioteca" and i18n.stem_name("drums") == "Batería"


def test_all_texts_are_translated():
    """Si falla: has añadido textos nuevos. Ejecuta  python scripts/translations.py update  y tradúcelos en Linguist."""
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, str(root / "scripts" / "translations.py"), "stats"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


def test_check_ui_without_reference_finds_a_renamed_widget(tmp_path, monkeypatch):
    """Sin docs/ui_referencia: si renombras en Designer un widget que usa el código, check_ui.py lo dice."""
    import shutil
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import check_ui
    mine = tmp_path / "ui"
    shutil.copytree(root / "app" / "gui" / "ui", mine, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    monkeypatch.setattr(check_ui, "REFERENCE", tmp_path / "no_existe")
    monkeypatch.setattr(check_ui, "MINE", mine)
    assert check_ui.check("library_page") == 0
    ui = mine / "library_page.ui"
    ui.write_text(ui.read_text(encoding="utf-8").replace('name="searchEdit"', 'name="buscador"'), encoding="utf-8")
    assert check_ui.check("library_page") == 1
