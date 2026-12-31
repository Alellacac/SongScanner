"""Desinstalar: el proceso que borra la carpeta (app/core/uninstall.py), sin interfaz gráfica."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app.core import uninstall


def _installed_copy(tmp_path: Path) -> Path:
    root = tmp_path / "Música" / "Song Scanner's"          # acentos, espacios y comillas en la ruta
    (root / "python" / "Lib" / "site-packages" / "torch").mkdir(parents=True)
    (root / "python" / "Lib" / "site-packages" / "torch" / "x.py").write_text("x")
    readonly = root / "data" / "solo-lectura.txt"
    readonly.parent.mkdir()
    readonly.write_text("x")
    readonly.chmod(0o444)
    (root / uninstall.INSTALL_MARKER).write_text("")
    return root


@pytest.mark.skipif(sys.platform.startswith("win"), reason="script de sh")
def test_posix_script_waits_for_the_app_removes_everything_and_logs_it(tmp_path):
    root = _installed_copy(tmp_path)
    app = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.5)"])   # «SongScanner» abierto
    script = tmp_path / "uninstall.sh"
    script.write_text(uninstall.posix_script(root, app.pid), encoding="utf-8")
    env = dict(os.environ, TMPDIR=str(tmp_path), SONGSCANNER_NO_GUI="1")
    started = time.monotonic()
    subprocess.run(["sh", str(script)], env=env, check=True, timeout=60)
    app.wait()
    assert time.monotonic() - started >= 1                       # ha esperado a que se cerrara
    assert not root.exists() and root.parent.exists()            # solo borra la carpeta instalada
    assert not script.exists()                                   # el script se borra a sí mismo
    log = (tmp_path / uninstall.LOG_NAME).read_text(encoding="utf-8")
    assert "Borrado completo" in log


def test_scripts_quote_the_path_and_the_translated_texts():
    root = Path("C:/Users/Ana/Música/Song Scanner's")
    texts = uninstall.RemovalTexts(done="Hecho ‘{0}’")
    ps = uninstall.windows_script(root, 1234, texts)
    assert f"$Root = '{str(root).replace(chr(39), chr(39) * 2)}'" in ps
    assert "'Hecho ‘‘" in ps and "’’'" in ps                     # comillas tipográficas dobladas (PowerShell)
    assert "\\\\?\\" in ps and "rd /s /q" in ps                  # rutas largas
    assert "-NoNewWindow" in ps and "MessageBox" in ps            # sin consolas nuevas; confirma el resultado
    sh = uninstall.posix_script(root, 1234, texts)
    assert "rm -rf -- \"$ROOT\"" in sh and "PID=1234" in sh


def test_windows_launch_uses_a_hidden_powershell_without_terminal(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(uninstall.tempfile, "gettempdir", lambda: str(tmp_path))
    for name, value in (("CREATE_NO_WINDOW", 0x08000000), ("CREATE_NEW_PROCESS_GROUP", 0x200),
                        ("CREATE_BREAKAWAY_FROM_JOB", 0x01000000), ("DETACHED_PROCESS", 0x8)):
        monkeypatch.setattr(subprocess, name, value, raising=False)
    monkeypatch.setattr(uninstall.subprocess, "Popen", lambda command, **kw: calls.append((command, kw)))
    root = tmp_path / "SongScanner"
    root.mkdir()
    uninstall.schedule_removal(root)
    command, kw = calls[0]
    assert "-WindowStyle" in command and "Hidden" in command and command[-1].endswith(".ps1")
    assert kw["creationflags"] & 0x08000000 and not kw["creationflags"] & 0x8      # CREATE_NO_WINDOW, no DETACHED
    script = Path(command[-1])
    assert script.read_bytes().startswith(b"\xef\xbb\xbf")       # BOM: PowerShell 5.1 lee bien los acentos
