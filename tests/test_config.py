import logging
import os
import sys
import time
from pathlib import Path

import pytest

from app.config.logging_setup import install_excepthook, setup_logging
from app.config.paths import default_data_dir, user_data_dir

HOME = Path("/home/ana")
ROOT = Path("/proyectos/songscanner")


# ------------------------------------------------------------------- carpetas de datos

@pytest.mark.parametrize("platform, env, expected", [
    ("linux", {}, HOME / ".local/share/songscanner"),
    ("linux", {"XDG_DATA_HOME": "/datos"}, Path("/datos/songscanner")),
    ("win32", {"LOCALAPPDATA": "C:/Users/Ana/AppData/Local"}, Path("C:/Users/Ana/AppData/Local/SongScanner")),
    ("win32", {}, HOME / "AppData/Local/SongScanner"),
    ("darwin", {}, HOME / "Library/Application Support/SongScanner"),
])
def test_user_data_dir_per_platform(platform, env, expected):
    assert user_data_dir("SongScanner", env=env, platform=platform, home=HOME) == expected


def test_data_dir_in_development_is_inside_the_project():
    assert default_data_dir("SongScanner", frozen=False, env={}, platform="linux", home=HOME, project_root=ROOT) == ROOT / "data"


def test_data_dir_when_compiled_is_next_to_the_executable():
    """Portable: compilada, los datos van a <carpeta del .exe>/data, nunca a la carpeta del usuario."""
    exe = Path("/opt/SongScanner")
    for platform in ("linux", "win32"):
        d = default_data_dir("SongScanner", frozen=True, env={}, platform=platform, home=HOME, project_root=exe)
        assert d == exe / "data" and HOME not in d.parents


def test_data_dir_env_override_wins_even_when_installed():
    kw = dict(frozen=True, platform="linux", home=HOME, project_root=ROOT)
    assert default_data_dir("S", env={"DATA_DIR": "/mnt/musica"}, **kw) == Path("/mnt/musica")
    assert default_data_dir("S", env={"DATA_DIR": "midatos"}, **kw) == ROOT / "midatos"


def test_settings_paths_are_consistent():
    from app.config.settings import settings
    for path in (settings.LIBRARY_DIR, settings.MODELS_DIR, settings.LOG_DIR, settings.CACHE_DIR):
        assert settings.DATA_DIR in path.parents or os.getenv("LIBRARY_DIR") or os.getenv("MODELS_DIR")


# ------------------------------------------------------------------------ logging

@pytest.fixture
def clean_logger():
    logger = logging.getLogger("app")
    saved = (logger.level, list(logger.handlers))
    yield logger
    for h in list(logger.handlers):
        if h not in saved[1]:
            logger.removeHandler(h); h.close()
    logger.setLevel(saved[0])


def test_setup_logging_writes_a_file_and_is_idempotent(tmp_path, clean_logger):
    path = setup_logging("INFO", tmp_path / "logs")
    setup_logging("INFO", tmp_path / "logs")                       # otra vez: no duplica manejadores
    logging.getLogger("app.prueba").info("hola desde el test")
    logging.getLogger("app.prueba").debug("esto no debe salir (nivel INFO)")
    for h in clean_logger.handlers:
        h.flush()
    text = path.read_text(encoding="utf-8")
    assert text.count("hola desde el test") == 1 and "no debe salir" not in text
    assert "INFO" in text and "app.prueba" in text
    assert sum(getattr(h, "_songscanner_handler", False) for h in clean_logger.handlers) == 1


def test_setup_logging_never_breaks_the_app_if_the_folder_is_not_writable(tmp_path, clean_logger, capsys):
    blocker = tmp_path / "es_un_archivo"; blocker.write_text("x")
    assert setup_logging("INFO", blocker / "logs") is None          # no se puede crear la carpeta
    assert "AVISO" in capsys.readouterr().err


# ---------------------------------------------------------------------- excepthook

@pytest.fixture
def restore_hooks():
    import threading
    saved = sys.excepthook, threading.excepthook
    yield
    sys.excepthook, threading.excepthook = saved


def test_excepthook_logs_the_traceback_and_notifies(tmp_path, clean_logger, restore_hooks):
    path = setup_logging("INFO", tmp_path / "logs")
    shown = []
    install_excepthook(lambda title, msg: shown.append((title, msg)))
    try:
        raise ValueError("algo salió mal")
    except ValueError:
        sys.excepthook(*sys.exc_info())
    for h in clean_logger.handlers:
        h.flush()
    text = path.read_text(encoding="utf-8")
    assert "Excepción no capturada" in text and "ValueError: algo salió mal" in text and "Traceback" in text
    assert shown and "algo salió mal" in shown[0][1]


def test_excepthook_covers_worker_threads(tmp_path, clean_logger, restore_hooks):
    import threading
    path = setup_logging("INFO", tmp_path / "logs")
    install_excepthook(lambda *_: None)

    def boom():
        raise RuntimeError("fallo en un hilo")
    t = threading.Thread(target=boom); t.start(); t.join()
    for h in clean_logger.handlers:
        h.flush()
    assert "fallo en un hilo" in path.read_text(encoding="utf-8")


def test_excepthook_does_not_swallow_keyboard_interrupt(restore_hooks, clean_logger):
    calls = []
    sys.excepthook = lambda *a: calls.append(a[0])
    install_excepthook(lambda *_: pytest.fail("no se avisa por Ctrl+C"))
    sys.excepthook(KeyboardInterrupt, KeyboardInterrupt(), None)
    assert calls == [KeyboardInterrupt]


def test_exceptions_inside_qt_slots_reach_the_hook(qapp, tmp_path, clean_logger, restore_hooks):
    from PySide6.QtCore import QObject, Signal

    class Emitter(QObject):
        ping = Signal()

    app = qapp
    path = setup_logging("INFO", tmp_path / "logs")
    shown = []
    install_excepthook(lambda t, m: shown.append(m))

    emitter = Emitter()
    def bad_slot():
        raise ZeroDivisionError("slot roto")
    emitter.ping.connect(bad_slot)
    emitter.ping.emit()
    time.sleep(0.05); app.processEvents()
    for h in clean_logger.handlers:
        h.flush()
    assert shown and "slot roto" in shown[0]
    assert "slot roto" in path.read_text(encoding="utf-8")
