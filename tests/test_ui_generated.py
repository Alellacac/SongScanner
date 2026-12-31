"""Avisa si alguien edita un .ui en Qt Designer y olvida regenerar su ui_*.py (python scripts/build_ui.py)."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_generated_ui_files_are_up_to_date():
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_ui
    if build_ui.find_uic() is None:
        pytest.skip("pyside6-uic no está disponible")

    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_ui.py"), "--check"],
                            capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stdout


def test_resources_are_readable_on_windows_too():
    """resources_rc.py con zstd (lo que hace el rcc de Linux por defecto) no se puede leer en Windows: sin hoja de
    estilos, traducciones ni iconos. Tiene que ir comprimido con zlib."""
    from app.gui.ui import resources_rc
    assert b"\x28\xb5\x2f\xfd" not in resources_rc.qt_resource_data         # cabecera de un bloque zstd
    assert "zlib" in (ROOT / "scripts" / "build_ui.py").read_text(encoding="utf-8")
