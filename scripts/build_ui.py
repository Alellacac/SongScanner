"""
Regenera los .py de la interfaz a partir de los .ui de Qt Designer y del .qrc de recursos
(compilando antes las traducciones .ts → .qm, que van dentro del .qrc).

    python scripts/build_ui.py            # regenera todos
    python scripts/build_ui.py --check    # no escribe nada: avisa de los .py desactualizados (código de salida 1)

Hazlo SIEMPRE tras guardar un .ui en Designer. Los ui_*.py están generados: NO se editan a mano,
cualquier cambio se perdería la próxima vez. La lógica va en las clases que los envuelven.
"""
from __future__ import annotations

import argparse
import shutil
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# .ui  ->  .py generado. Todos los generados viven en app/gui/ui/ junto a resources_rc.py
# (uic se llama con --from-imports, así cada ui_*.py importa los iconos con «from . import resources_rc»).
# Si creas un .ui nuevo en Designer, AÑÁDELO AQUÍ.
UI_FILES: dict[str, str] = {
    "app/gui/ui/main_window.ui": "app/gui/ui/ui_main_window.py",
    "app/gui/ui/home_page.ui": "app/gui/ui/ui_home_page.py",
    "app/gui/ui/library_page.ui": "app/gui/ui/ui_library_page.py",
    "app/gui/ui/process_page.ui": "app/gui/ui/ui_process_page.py",
    "app/gui/ui/evaluate_page.ui": "app/gui/ui/ui_evaluate_page.py",
    "app/gui/ui/player_page.ui": "app/gui/ui/ui_player_page.py",
    "app/gui/ui/track_panel.ui": "app/gui/ui/ui_track_panel.py",
    "app/gui/ui/job_panel.ui": "app/gui/ui/ui_job_panel.py",
    "app/gui/ui/options_page.ui": "app/gui/ui/ui_options_page.py",
    "app/gui/ui/separator_picker.ui": "app/gui/ui/ui_separator_picker.py",
    "app/gui/ui/chain_step.ui": "app/gui/ui/ui_chain_step.py",
    "app/gui/ui/chain_editor.ui": "app/gui/ui/ui_chain_editor.py",
    "app/gui/ui/history_dialog.ui": "app/gui/ui/ui_history_dialog.py",
    "app/gui/ui/export_mix_dialog.ui": "app/gui/ui/ui_export_mix_dialog.py",
    "app/gui/ui/choice_dialog.ui": "app/gui/ui/ui_choice_dialog.py",
    "app/gui/ui/slide_viewer.ui": "app/gui/ui/ui_slide_viewer.py",
    "app/gui/ui/doc_viewer.ui": "app/gui/ui/ui_doc_viewer.py",
    "app/gui/ui/video_player.ui": "app/gui/ui/ui_video_player.py",
}

# Recursos (iconos SVG + hoja de estilos) -> módulo Python que los registra en «:/...»
QRC_FILES: dict[str, str] = {
    "app/gui/resources/resources.qrc": "app/gui/ui/resources_rc.py",
}


def find_tool(tool: str) -> str | None:
    """pyside6-uic / pyside6-rcc del entorno virtual activo (también en Windows: Scripts/pyside6-uic.exe)."""
    found = shutil.which(tool)
    if found:
        return found
    scripts = Path(sys.executable).parent
    for name in (tool, tool + ".exe"):
        if (scripts / name).is_file():
            return str(scripts / name)
    return None


def find_uic() -> str | None:
    return find_tool("pyside6-uic")


def _normalize(text: str) -> str:
    """Ignora las cabeceras con la versión de uic/rcc: cambian entre versiones de PySide6 sin cambiar el código."""
    return "\n".join(
        line for line in text.splitlines()
        if not line.startswith(("## Created by: Qt User Interface Compiler", "# Created by: The Resource Compiler"))
    )


def generate(tool: str, source: Path, target: Path) -> None:
    command = [tool, str(source), "-o", str(target)]
    if "uic" in Path(tool).name:
        command.insert(1, "--from-imports")
    else:
        # rcc: formato 1 = sin fechas de archivo (el resultado no cambia al copiar/descomprimir).
        # zlib y no zstd: el rcc de Linux comprime con zstd por defecto y el Qt de Windows NO sabe leerlo (sin hoja de
        # estilos, traducciones ni iconos). Con zlib el archivo sirve en los dos sistemas y sale igual en ambos.
        command[1:1] = ["--format-version", "1", "--compress-algo", "zlib"]
    subprocess.run(command, check=True)
    if "uic" in Path(tool).name:
        # por si una versión de uic no respeta --from-imports: «import resources_rc» → «from . import resources_rc»
        text = target.read_text(encoding="utf-8")
        fixed = re.sub(r"^import (\w+_rc)$", r"from . import \1", text, flags=re.M)
        if fixed != text:
            target.write_text(fixed, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Regenera los ui_*.py desde los .ui")
    parser.add_argument("--check", action="store_true", help="solo comprobar, no escribir")
    args = parser.parse_args()

    uic, rcc = find_tool("pyside6-uic"), find_tool("pyside6-rcc")
    if uic is None or rcc is None:
        print("ERROR: no se encuentra pyside6-uic / pyside6-rcc. Activa el entorno virtual con PySide6 instalado.")
        return 1

    # 1) Traducciones: .ts → .qm (tienen que existir antes de compilar el .qrc, que las incluye)
    sys.path.insert(0, str(ROOT / "scripts"))
    import translations
    translations.release(quiet=True)

    # 2) Recursos (.qrc) y pantallas (.ui)
    jobs = [(rcc, qrc, py) for qrc, py in QRC_FILES.items()] + [(uic, ui, py) for ui, py in UI_FILES.items()]
    stale = 0
    for tool, ui, py in jobs:
        source, target = ROOT / ui, ROOT / py
        if not source.is_file():
            print(f"  FALTA   {ui}")
            stale += 1
            continue

        if args.check:
            with tempfile.TemporaryDirectory() as tmp:
                fresh = Path(tmp) / "fresh.py"
                generate(tool, source, fresh)
                same = target.is_file() and (
                    _normalize(target.read_text(encoding="utf-8")) == _normalize(fresh.read_text(encoding="utf-8"))
                )
            print(f"  {'al día ' if same else 'DESACTUALIZADO'}  {py}")
            stale += 0 if same else 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            generate(tool, source, target)
            print(f"  generado  {py}")

    if args.check and stale:
        print(f"\n{stale} archivo(s) por regenerar: python scripts/build_ui.py")
        return 1
    return 0


if __name__ == "__main__":
    # En Windows, con la salida redirigida (tests, PyCharm, «> log.txt») Python usa cp1252 y fallaría al
    # escribir ✓, ⚠ o →: se fuerza UTF-8 (lo que no se pueda mostrar sale como «?»).
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
