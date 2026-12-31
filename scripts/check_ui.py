"""
Comprueba tus .ui de Qt Designer: que tengan los widgets que usa el código Python.

Con referencia (carpeta docs/ui_referencia/, opcional) compara además tipos, clase raíz y promociones con esas copias.
Sin ella (lo normal), comprueba que cada nombre que usa el código (self.ui.<nombre>) existe en los .ui de app/gui/ui.

    python scripts/check_ui.py                    # revisa todos los .ui de app/gui/ui
    python scripts/check_ui.py library_page       # solo uno
    python scripts/check_ui.py --tree library_page   # dibuja el árbol de widgets que hay que construir

Qué mira: que existan los widgets/layouts/acciones que USA EL CÓDIGO PYTHON (self.ui.<nombre>), que sean del
mismo tipo que en la referencia, que la clase raíz se llame igual y que los widgets promocionados apunten al
mismo módulo. El aspecto (textos, colores, tamaños, orden) es libre: eso es lo que personalizas tú.
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "docs" / "ui_referencia"
MINE = ROOT / "app" / "gui" / "ui"
GUI = ROOT / "app" / "gui"

# .ui → archivo Python que lo usa (de ahí salen los nombres obligatorios)
CODE_FOR = {
    "main_window": "main_window.py",
    "track_panel": "widgets/track_panel.py",
    "job_panel": "widgets/job_panel.py",
    "separator_picker": "widgets/separator_picker.py",
    "chain_step": "widgets/chain_editor.py",
    "chain_editor": "widgets/chain_editor.py",
    "history_dialog": "dialogs_ui/history_dialog.py",
    "export_mix_dialog": "dialogs_ui/export_mix_dialog.py",
    "choice_dialog": "dialogs_ui/choice_dialog.py",
    "slide_viewer": "widgets/slide_viewer.py",
    "doc_viewer": "widgets/doc_viewer.py",
    "video_player": "widgets/video_player.py",
}


def code_file(stem: str) -> Path:
    return GUI / CODE_FOR.get(stem, f"pages/{stem}.py")


def names_in_ui(path: Path) -> tuple[str, dict[str, str], dict[str, str]]:
    """(clase raíz, {nombre: clase}, {clase promocionada: módulo})"""
    tree = ET.parse(path).getroot()
    root_class = tree.findtext("class", "")
    found: dict[str, str] = {}
    for tag in ("widget", "layout", "action", "spacer", "buttongroup"):
        for node in tree.iter(tag):
            name = node.get("name")
            if name:
                found[name] = node.get("class") or tag.capitalize()
    promoted = {c.findtext("class"): c.findtext("header") for c in tree.iter("customwidget")}
    return root_class, found, promoted


def names_used_in_code(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    names = set(re.findall(r"\bui\.([A-Za-z_]\w*)", path.read_text(encoding="utf-8")))
    return {n for n in names if not n.startswith("ui_")} - {"setupUi", "retranslateUi"}   # ui_x = módulo app.gui.ui.ui_x


def check_without_reference(stem: str, all_names: set[str]) -> int:
    """Sin copias de referencia: los nombres que usa el código tienen que existir (en este .ui o en otro, porque un
    mismo archivo de código puede usar varios formularios, como chain_editor.py)."""
    mine_path = MINE / f"{stem}.ui"
    _root, mine, _promoted = names_in_ui(mine_path)
    used = names_used_in_code(code_file(stem))
    missing = sorted(used - all_names)
    if missing:
        print(f"✗ {stem}.ui")
        for name in missing:
            print(f"    - el código usa «{name}» y no está en ningún .ui (¿lo has renombrado o borrado en Designer?)")
        return 1
    for w in icons_without_theme(mine_path):
        print(f"  ! {stem}.ui: {w}")
    print(f"✓ {stem}.ui  ({len(used & set(mine))} nombres que usa el código, todos bien)")
    return 0


def check(stem: str) -> int:
    ref_path, mine_path = REFERENCE / f"{stem}.ui", MINE / f"{stem}.ui"
    if not REFERENCE.is_dir():
        all_names = {n for p in MINE.glob("*.ui") for n in names_in_ui(p)[1]}
        return check_without_reference(stem, all_names)
    if not mine_path.is_file():
        print(f"✗ {stem}.ui: no existe en app/gui/ui/")
        return 1
    ref_root, ref, ref_promoted = names_in_ui(ref_path)
    my_root, mine, my_promoted = names_in_ui(mine_path)
    required = sorted(names_used_in_code(code_file(stem)) & set(ref))
    problems = []
    if my_root != ref_root:
        problems.append(f"la clase del formulario se llama «{my_root}» y debe ser «{ref_root}» (objectName del formulario)")
    for name in required:
        if name not in mine:
            problems.append(f"falta «{name}» ({ref[name]})")
        elif mine[name] != ref[name]:
            problems.append(f"«{name}» es {mine[name]} y el código espera {ref[name]}")
    for cls, header in ref_promoted.items():
        if cls in my_promoted and my_promoted[cls] != header:
            problems.append(f"{cls} está promocionado con cabecera «{my_promoted[cls]}»; debe ser «{header}»")
    warnings = icons_without_theme(mine_path)
    if problems:
        print(f"✗ {stem}.ui")
        for p in problems:
            print(f"    - {p}")
        return 1
    for w in warnings:
        print(f"  ! {stem}.ui: {w}")
    extra = len(set(mine) - set(ref))
    print(f"✓ {stem}.ui  ({len(required)} nombres que usa el código, todos bien"
          + (f"; {extra} widgets tuyos extra" if extra else "") + ")")
    return 0


def icons_without_theme(path: Path) -> list[str]:
    """Iconos puestos solo desde el recurso: se verán, pero NO cambiarán de color con el tema."""
    out = []
    for node in ET.parse(path).getroot().iter():
        if node.tag in ("widget", "action"):
            for prop in list(node.findall("property")) + list(node.findall("attribute")):
                iconset = prop.find("iconset")
                if prop.get("name") == "icon" and iconset is not None and not iconset.get("theme"):
                    out.append(f"«{node.get('name')}» tiene icono sin «Set Icon From Theme…»: no cambiará de color")
    return out


# ----------------------------------------------------------------------------------------- árbol

def _props(node: ET.Element) -> str:
    out = []
    for prop in node.findall("property"):
        name = prop.get("name")
        if name in ("text", "title", "windowTitle", "placeholderText"):
            text = prop.findtext("string")
            if text:
                out.append(f'{name}="{text[:40]}"')
        elif name == "icon":
            iconset = prop.find("iconset")
            if iconset is not None and iconset.get("theme"):
                out.append(f"icono={iconset.get('theme')}")
        elif name in ("checkable", "checked", "autoExclusive", "wordWrap", "widgetResizable", "readOnly") and \
                prop.findtext("bool") == "true":
            out.append(name)
        elif name in ("themeIcon", "role"):
            out.append(f"{name}={prop.findtext('string')}")
        elif name == "accent" and prop.findtext("bool") == "true":
            out.append("accent")
    for attr in node.findall("attribute"):
        if attr.get("name") == "title":
            out.append(f'pestaña="{attr.findtext("string")}"')
    return ("  " + " ".join(out)) if out else ""


def _children(node: ET.Element) -> list[ET.Element]:
    kids = []
    for child in node:
        if child.tag in ("widget", "layout", "spacer"):
            kids.append(child)
        elif child.tag == "item":
            kids += [c for c in child if c.tag in ("widget", "layout", "spacer")]
        elif child.tag == "addaction":
            kids.append(child)
    return kids


def print_tree(node: ET.Element, prefix: str = "", last: bool = True, top: bool = True) -> None:
    if node.tag == "addaction":
        label = f"acción {node.get('name')}"
    elif node.tag == "spacer":
        label = f"(spacer {node.get('name')})"
    else:
        label = f"{node.get('name')} ({node.get('class')})" + _props(node)
    print(label if top else f"{prefix}{'└─ ' if last else '├─ '}{label}")
    kids = _children(node)
    for i, kid in enumerate(kids):
        print_tree(kid, "" if top else prefix + ("   " if last else "│  "), i == len(kids) - 1, top=False)


def tree(stem: str) -> None:
    root = ET.parse((REFERENCE if REFERENCE.is_dir() else MINE) / f"{stem}.ui").getroot()
    print_tree(root.find("widget"))
    actions = [a for a in root.iter("action")]
    if actions:
        print("\nAcciones (Action Editor):")
        for a in actions:
            print(f"  {a.get('name')}{_props(a)}")
    promoted = {c.findtext("class"): c.findtext("header") for c in root.iter("customwidget")}
    if promoted:
        print("\nWidgets promocionados (clase → cabecera):")
        for cls, header in promoted.items():
            print(f"  {cls} → {header}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ui", nargs="?", help="nombre del .ui sin extensión (p. ej. library_page)")
    parser.add_argument("--tree", action="store_true", help="dibuja el árbol de la referencia")
    args = parser.parse_args()
    source = REFERENCE if REFERENCE.is_dir() else MINE
    stems = [args.ui] if args.ui else sorted(p.stem for p in source.glob("*.ui"))
    if args.tree:
        for stem in stems:
            tree(stem)
            print()
        return 0
    return 1 if sum(check(s) for s in stems) else 0


if __name__ == "__main__":
    # En Windows, con la salida redirigida (tests, PyCharm, «> log.txt») Python usa cp1252 y fallaría al
    # escribir ✓, ⚠ o →: se fuerza UTF-8 (lo que no se pueda mostrar sale como «?»).
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
