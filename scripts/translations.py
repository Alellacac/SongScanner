"""
Traducciones de la interfaz (Qt Linguist).

    python scripts/translations.py update     # busca los textos en .ui y .py y actualiza app/gui/translations/*.ts
    python scripts/translations.py stats      # cuántos textos faltan por traducir en cada idioma
    python scripts/translations.py release    # compila los .ts a .qm (lo hace también build_ui.py)
    python scripts/translations.py linguist en   # abre el .ts del inglés en Qt Linguist

Flujo: escribes los textos en español (Designer o self.tr / translate en Python) → update → traduces en
Linguist (marca cada texto como terminado con Ctrl+Enter) → build_ui.py (compila y mete los .qm en la app).
Los idiomas salen de LANGUAGES en app/gui/i18n.py; el primero (es) es el idioma fuente y no tiene .ts.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI = ROOT / "app" / "gui"
TS_DIR = GUI / "translations"
QM_DIR = GUI / "resources" / "i18n"


def tool(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for candidate in (Path(sys.executable).parent / name, Path(sys.executable).parent / f"{name}.exe"):
        if candidate.is_file():
            return str(candidate)
    raise SystemExit(f"No se encuentra {name}. Activa el entorno virtual con PySide6 instalado.")


def languages() -> tuple[str, list[str]]:
    """(idioma fuente, idiomas a traducir) leyendo LANGUAGES de app/gui/i18n.py sin importar Qt."""
    text = (GUI / "i18n.py").read_text(encoding="utf-8")
    block = re.search(r"LANGUAGES\s*=\s*\{(.*?)\}", text, re.S).group(1)
    codes = re.findall(r'"([a-z]{2}(?:_[A-Z]{2})?)"\s*:', block)
    return codes[0], codes[1:]


def sources() -> list[str]:
    """Los .ui y los .py escritos a mano (no los generados ui_*.py / resources_rc.py ni los del backend)."""
    files = sorted((GUI / "ui").glob("*.ui"))
    files += [p for p in sorted(GUI.rglob("*.py"))
              if p.parent.name != "ui" and p.name not in ("qt_app.py", "piano_roll.py", "score_render.py")]
    return [str(p.relative_to(ROOT)) for p in files]


def ts_path(code: str) -> Path:
    return TS_DIR / f"songscanner_{code}.ts"


def update(clean: bool) -> None:
    source, targets = languages()
    TS_DIR.mkdir(parents=True, exist_ok=True)
    for code in targets:
        command = [tool("pyside6-lupdate"), *sources(), "-source-language", source, "-target-language", code,
                   "-ts", str(ts_path(code).relative_to(ROOT))]
        if clean:
            command.insert(-2, "-no-obsolete")
        print(f"→ {ts_path(code).name}")
        subprocess.run(command, check=True, cwd=ROOT)


def release(quiet: bool = False) -> list[Path]:
    """Compila cada .ts a resources/i18n/songscanner_XX.qm. Devuelve los .qm generados."""
    _, targets = languages()
    QM_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for code in targets:
        ts = ts_path(code)
        if not ts.is_file():
            print(f"  aviso: falta {ts.relative_to(ROOT)} (ejecuta: python scripts/translations.py update)")
            continue
        qm = QM_DIR / f"songscanner_{code}.qm"
        result = subprocess.run([tool("pyside6-lrelease"), str(ts), "-qm", str(qm)], cwd=ROOT,
                                capture_output=True, text=True)
        if result.returncode != 0:
            raise SystemExit(result.stdout + result.stderr)
        if not quiet:
            print(f"  {qm.relative_to(ROOT)}")
        out.append(qm)
    return out


def stats() -> int:
    _, targets = languages()
    missing_total = 0
    for code in targets:
        ts = ts_path(code)
        if not ts.is_file():
            print(f"{code}: no hay .ts todavía")
            missing_total += 1
            continue
        messages = [m for m in ET.parse(ts).getroot().iter("message")]
        live = [m for m in messages if m.find("translation").get("type") not in ("obsolete", "vanished")]
        unfinished = [m for m in live if m.find("translation").get("type") == "unfinished"
                      or not (m.find("translation").text or "").strip()]
        missing_total += len(unfinished)
        print(f"{code}: {len(live) - len(unfinished)}/{len(live)} traducidos"
              + (f"  ·  faltan {len(unfinished)}" if unfinished else "  ✓"))
        for m in unfinished[:10]:
            print(f"     - {m.findtext('source')[:70]!r}")
    return 1 if missing_total else 0


def linguist(code: str) -> None:
    subprocess.Popen([tool("pyside6-linguist"), str(ts_path(code))], cwd=ROOT)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["update", "release", "stats", "linguist"])
    parser.add_argument("language", nargs="?", help="para linguist: código del idioma (p. ej. en)")
    parser.add_argument("--clean", action="store_true", help="update: borra del .ts los textos que ya no existen")
    args = parser.parse_args()
    if args.action == "update":
        update(args.clean)
        return stats()
    if args.action == "release":
        release()
        return 0
    if args.action == "linguist":
        linguist(args.language or languages()[1][0])
        return 0
    return stats()


if __name__ == "__main__":
    # En Windows, con la salida redirigida (tests, PyCharm, «> log.txt») Python usa cp1252 y fallaría al
    # escribir ✓, ⚠ o →: se fuerza UTF-8 (lo que no se pueda mostrar sale como «?»).
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
