"""Licencias y versión que se reparte: archivos de licencia, recogida automática en la build, comprobaciones y Acerca de.

No ejecutan PyInstaller (tarda minutos): prueban las piezas que usa scripts/build.py con carpetas de mentira.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import third_party  # noqa: E402

sys.path.insert(0, str(ROOT / "tests"))
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from test_gui_interaction import FakeJobs, app  # noqa: E402,F401  (fixture compartida)


# ============================================================================== archivos del repositorio

def test_license_files_exist_and_are_consistent():
    assert "Apache License" in (ROOT / "LICENSE").read_text(encoding="utf-8")[:200]
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "Copyright 2026 Àlex Llamas Cáceres" in notice
    for name in ("Roman Solovyev", "Phil Wang", "Deezer SA", "Spotify AB", "FreeType", "Independent JPEG Group"):
        assert name in notice
    third = (ROOT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
    # todo archivo licenses/xxx que citan NOTICE y THIRD_PARTY_LICENSES.md existe de verdad
    cited = set(re.findall(r"licenses/([\w.\-]+\.txt)", notice + third))
    assert cited and all((ROOT / "licenses" / name).is_file() for name in cited), cited
    for word in ("LGPL-3.0", "FFmpeg", "Lucide", "Roboto", "qt-material", "Basic Pitch", "GeneralUser GS",
                 "SCNet", "TimGM6mb", "--onedir"):
        assert word in third
    assert not (ROOT / "app/gui/resources/THIRD_PARTY.md").exists()          # unificado en THIRD_PARTY_LICENSES.md


def test_adapted_code_keeps_its_copyright():
    sep = ROOT / "app/core/processors/separation"
    assert "Roman Solovyev" in (sep / "mega53_separator.py").read_text(encoding="utf-8")
    assert "Phil Wang" in (sep / "mega53_separator.py").read_text(encoding="utf-8")
    assert "Deezer SA" in (sep / "spleeter_separator.py").read_text(encoding="utf-8")


# ============================================================================== perfil grabado en el ejecutable

def test_build_profile_missing_or_broken_is_ignored(tmp_path):
    from app.config import distribution as d
    assert d.build_profile(tmp_path / "nada.json") == {}
    broken = tmp_path / "x.json"
    broken.write_text("{no", encoding="utf-8")
    assert d.build_profile(broken) == {}


# ============================================================================== build.py

def test_clean_env_for_distribution():
    import build
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    out = build.clean_env(text, release=True, removed=("spleeter4",))
    assert "APP_ENV=production" in out
    assert re.search(r"^SONGSCANNER_DISTRIBUTION=release$", out, re.M)
    assert re.search(r"^DATA_DIR=data$", out, re.M)          # portable: data/ junto al ejecutable
    assert re.search(r"^MODELS_DIR=data/models$", out, re.M)
    assert "spleeter4" not in out.lower()                      # ni se nombra lo que no lleva
    full = build.clean_env(text, release=False)
    assert re.search(r"^SONGSCANNER_DISTRIBUTION=full$", full, re.M)


def test_spec_filters_internal_docs_gpl_qt_and_bakes_profile():
    spec = (ROOT / "songscanner.spec").read_text(encoding="utf-8")
    assert "INTERNAL_DOCS" in spec and "VIDEO" in spec and "build_profile.json" in spec
    assert "is_gpl_qt" in spec and "bundled_distributions.json" in spec and "PySide6.QtCharts" in spec
    assert third_party.is_gpl_qt("PySide6/Qt/plugins/platforminputcontexts/libqtvirtualkeyboardplugin.so")
    assert third_party.is_gpl_qt("Qt6Charts.dll") and not third_party.is_gpl_qt("Qt6Multimedia.dll")
    assert third_party.INTERNAL_DOCS.match("LEEME.txt") and third_party.INTERNAL_DOCS.match("README.md")
    assert not third_party.INTERNAL_DOCS.match("manual.md")


def test_top_level_names():
    names = third_party.top_level_names(["numpy.core.multiarray", "PySide6/Qt/lib/libQt6Core.so.6",
                                         "PySide6\\QtCore.pyd", "_cffi_backend.cpython-311-x86_64-linux-gnu.so"])
    assert {"numpy", "PySide6", "_cffi_backend"} <= names


def test_collect_python_licenses(tmp_path):
    target = tmp_path / "licenses" / "python"
    (tmp_path / "licenses").mkdir()
    for name in ("LGPL-3.0.txt", "GPL-3.0.txt"):
        (tmp_path / "licenses" / name).write_text("x", encoding="utf-8")
    entries = third_party.collect_python_licenses(["qt-material", "PySide6", "no-existe"], target,
                                                  licenses_dir=tmp_path / "licenses")
    by_name = {third_party.normalize(e.name): e for e in entries}
    assert by_name["qt-material"].files and (target / by_name["qt-material"].files[0]).is_file()
    assert "BSD" in by_name["qt-material"].license
    if "pyside6" in by_name:                                 # PySide6 no trae licencia: se usa la de licenses/
        assert by_name["pyside6"].files == ["../LGPL-3.0.txt", "../GPL-3.0.txt"]
    index = (target / "INDEX.md").read_text(encoding="utf-8")
    assert "qt-material" in index and "⚠" not in index and "no-existe" not in index


def test_python_license_is_copied(tmp_path):
    path = third_party.copy_python_license(tmp_path)
    assert path is not None and path.stat().st_size > 1000


def _good_app(tmp_path: Path, release: bool = False) -> Path:
    app = tmp_path / "songscanner"
    (app / "_internal" / "app" / "config").mkdir(parents=True)
    (app / "licenses" / "python").mkdir(parents=True)
    for name in third_party.NOTICE_FILES:
        (app / name).write_text("x", encoding="utf-8")
    (app / "licenses" / "python" / "INDEX.md").write_text("| a | 1 | MIT | x |\n", encoding="utf-8")
    profile = {"profile": "release" if release else "full", "disabled": ["algo"] if release else []}
    (app / "_internal" / "app" / "config" / "build_profile.json").write_text(json.dumps(profile), encoding="utf-8")
    return app


def test_audit_accepts_a_clean_build(tmp_path):
    assert third_party.audit(_good_app(tmp_path, release=True), release=True, excluded=["algo"]) == []


@pytest.mark.parametrize("breaks, expected", [
    (lambda app: (app / "NOTICE").unlink(), "NOTICE"),
    (lambda app: (app / "_internal" / "pretty_midi").mkdir() or
     (app / "_internal" / "pretty_midi" / "TimGM6mb.sf2").write_bytes(b"x"), "no redistribuible"),
    (lambda app: (app / "_internal" / "libQt6Charts.so.6").write_bytes(b"x"), "solo GPL"),
    (lambda app: (app / "_internal" / "app" / "LEEME.txt").write_text("x"), "documento interno"),
    (lambda app: (app / "vendor").mkdir() or (app / "vendor" / "where_to_obtain_vendors.txt").write_text("x"),
     "nota interna"),
    (lambda app: (app / "_internal" / "algo").mkdir(), "excluye"),
    (lambda app: (app / "_internal" / "libcudnn.so.9").write_bytes(b"x"), "CUDA"),
    (lambda app: (app / "vendor").mkdir() or (app / "vendor" / ("ffmpeg" if sys.platform.startswith("win")
                                                               else "ffmpeg.exe")).write_bytes(b"\x7fELF" if sys.platform.startswith("win") else b"MZ"),
     "otro sistema"),
    (lambda app: (app / "licenses" / "python" / "INDEX.md").write_text("| a | ⚠ SIN ARCHIVO |", encoding="utf-8"), "sin archivo"),
    (lambda app: (app / "_internal" / "app" / "config" / "build_profile.json").write_text("{}", encoding="utf-8"), "perfil release"),
])
def test_audit_finds_each_problem(tmp_path, breaks, expected):
    app = _good_app(tmp_path, release=True)
    breaks(app)
    problems = third_party.audit(app, release=True, excluded=["algo"])
    assert any(expected in p for p in problems), problems


def test_audit_rejects_ffmpeg_without_license(tmp_path):
    folder = tmp_path / "vendor" / "ffmpeg"
    folder.mkdir(parents=True)
    exe = folder / ("ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg")
    exe.write_text("#!/bin/sh\necho 'ffmpeg version n7.1 configuration: --enable-gpl'\n", encoding="utf-8")
    exe.chmod(0o755)
    problems = third_party.audit_ffmpeg(folder)
    assert any("licencia" in p for p in problems)
    if not sys.platform.startswith("win"):
        assert any("GPL" in p for p in problems)


# ============================================================================== Acerca de y opciones ocultas

def test_disabled_museval_is_not_even_shown(app, monkeypatch):
    from app.gui.pages.evaluate_page import EvaluatePage
    monkeypatch.setenv("SONGSCANNER_DISABLED", "museval")
    page = EvaluatePage()
    page.setup(FakeJobs())
    assert not page.ui.musevalCheck.isVisibleTo(page) and not page.ui.musevalCheck.isChecked()
    page.deleteLater()
    from app.gui import docs_content
    manual = docs_content.read_markdown(ROOT / "app/gui/resources/manual/es/manual.md")
    faq = docs_content.read_markdown(ROOT / "app/gui/resources/manual/es/faq.md")
    assert "museval" not in manual.lower() and "museval" not in faq.lower()


def test_cli_help_does_not_name_removed_components(monkeypatch, capsys):
    monkeypatch.setenv("SONGSCANNER_DISABLED", "scnet")
    monkeypatch.delenv("SONGSCANNER_ENABLED", raising=False)
    from app import cli
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--help"])
    assert "scnet" not in capsys.readouterr().out.lower()
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--version"])
    assert "Apache" in capsys.readouterr().out


class _FakeDist:
    """Distribución de mentira: archivos dentro de tmp_path."""
    def __init__(self, root: Path, files: list[str], name: str, license_: str = "") -> None:
        self.root, self.version = root, "1.0"
        self.files = [Path(f) for f in files]
        self.metadata = {"Name": name, "License": license_}
        for f in files:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text("x", encoding="utf-8")

    def locate_file(self, file):
        return self.root / file


def test_license_paths_take_licenses_folder_but_not_qt_commercial(tmp_path):
    dist = _FakeDist(tmp_path, ["pyside6-6.9.3.dist-info/licenses/LicenseRef-Qt-Commercial.txt",
                                "pyside6-6.9.3.dist-info/licenses/LGPL-3.0-only.txt",
                                "pyside6-6.9.3.dist-info/METADATA", "PySide6/QtCore.pyd"], "PySide6")
    names = [p.name for p in third_party.license_paths(dist)]
    assert names == ["LGPL-3.0-only.txt"]


def test_qt_always_gets_lgpl_and_apache_without_file_gets_standard_text(tmp_path, monkeypatch):
    lic = tmp_path / "licenses"
    lic.mkdir()
    for name in ("LGPL-3.0.txt", "GPL-3.0.txt", "Apache-2.0.txt"):
        (lic / name).write_text("x", encoding="utf-8")
    dists = {
        "PySide6": _FakeDist(tmp_path / "a", ["p.dist-info/licenses/LicenseRef-Qt-Commercial.txt"], "PySide6",
                             "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only"),
        "somelib": _FakeDist(tmp_path / "b", ["s.dist-info/METADATA"], "somelib", "Apache 2.0"),
    }
    monkeypatch.setattr(third_party.metadata, "distribution", lambda name: dists[name])
    monkeypatch.setattr(third_party, "ALWAYS", ())
    entries = {e.name: e for e in third_party.collect_python_licenses(dists, tmp_path / "out", licenses_dir=lic)}
    assert entries["PySide6"].files == ["../LGPL-3.0.txt", "../GPL-3.0.txt"]
    assert entries["somelib"].files == ["../Apache-2.0.txt"]
    assert "⚠" not in (tmp_path / "out" / "INDEX.md").read_text(encoding="utf-8")


def test_icon_check_accepts_any_icon(tmp_path):
    import build
    app_dir = tmp_path / "songscanner"
    base = app_dir / "_internal"
    for rel in ("app/gui/resources/manual/es/manual.md", "app/gui/resources/manual/en/manual.md",
                "app/gui/resources/app_icon/app.png"):
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_text("x", encoding="utf-8")
    assert all(pkg != "app" for pkg, _rel in build.verify_bundle(app_dir))     # sin placeholder.png: vale


def test_spec_excludes_tensorflow_and_dev_tools():
    spec = (ROOT / "songscanner.spec").read_text(encoding="utf-8")
    for name in ("tensorflow", "keras", "tensorboard", "_pytest", "matplotlib", "mpl_toolkits"):
        assert f'"{name}"' in spec


def test_cuda_check_ignores_torch_python_files(tmp_path):
    """torch/cuda/nccl.py viene también en el PyTorch de CPU: no es CUDA (falso positivo visto en Windows)."""
    app = _good_app(tmp_path)
    folder = app / "_internal" / "torch" / "cuda"
    folder.mkdir(parents=True)
    (folder / "nccl.py").write_text("x")
    (app / "_internal" / "torch" / "lib").mkdir()
    (app / "_internal" / "torch" / "lib" / "torch_cpu.dll").write_bytes(b"x")
    assert not [p for p in third_party.audit(app) if "CUDA" in p]
    (app / "_internal" / "torch" / "lib" / "cudnn64_9.dll").write_bytes(b"x")
    assert [p for p in third_party.audit(app) if "CUDA" in p]


def test_preferences_live_inside_data_dir(monkeypatch, tmp_path):
    """Las preferencias (últimas carpetas, colores…) van en data/preferencias.ini, no en el registro de Windows."""
    pytest.importorskip("PySide6.QtCore")
    from app.config.settings import settings
    from app.gui import dialogs, preferences, theme
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")
    assert preferences.default_preferences_file() == tmp_path / "data" / "preferencias.ini"
    for get in (dialogs.prefs, theme._settings):
        qs = get()
        assert qs.format().name == "IniFormat" and Path(qs.fileName()) == preferences.preferences_file()


def test_frozen_env_editor_writes_next_to_the_executable(monkeypatch, tmp_path):
    import app.config.settings as config
    from app.gui import env_editor
    monkeypatch.setattr(config, "ENV_FILE", None)
    monkeypatch.setattr(config, "_FROZEN", True)
    monkeypatch.setattr(config, "_EXE_DIR", tmp_path)
    monkeypatch.delenv("SONGSCANNER_ENV_FILE", raising=False)
    assert env_editor.env_target_path() == tmp_path / ".env"


def test_make_installer_checks_the_license_files_before_creating_the_zip(monkeypatch, tmp_path):
    import importlib
    sys.path.insert(0, str(ROOT / "scripts"))
    make_installer = importlib.import_module("make_installer")
    assert make_installer.check_files() == []                              # el repositorio está completo
    monkeypatch.setattr(make_installer, "ROOT", tmp_path)                  # un repositorio sin nada
    problems = make_installer.check_files()
    assert any("LICENSE" in p for p in problems) and any("licenses/LGPL-3.0.txt" in p for p in problems)
    assert any("songscanner.nsi" in p for p in problems) and any("Zlib-NSIS.txt" in p for p in problems)
    assert any(source == "installer/install.bat" for source, _ in make_installer.CONTENT)


def test_setup_exe_is_built_with_nsis_and_zlib_only():
    """SongScanner-Setup.exe: sin administrador, compresor zlib (licencia zlib, no la CPL del LZMA) y comprueba que
    install.ps1 ha instalado de verdad antes de crear accesos directos."""
    nsi = (ROOT / "installer" / "songscanner.nsi").read_text(encoding="utf-8")
    compressors = re.findall(r"^\s*SetCompressor\s+(?:/\w+\s+)*(\w+)", nsi, re.M | re.I)
    assert compressors == ["zlib"]
    assert "RequestExecutionLevel user" in nsi and "-ExecutionPolicy Bypass" in nsi and "-Desatendido" in nsi
    assert ".songscanner-installed" in nsi
    bat = (ROOT / "installer" / "install.bat").read_bytes()
    assert b"-ExecutionPolicy Bypass" in bat and b"\r\n" in bat
    assert "Zlib-NSIS.txt" in (ROOT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")


def test_uninstall_removes_the_shortcuts_the_setup_created(tmp_path):
    from app.core import uninstall
    root = tmp_path / "SongScanner"
    root.mkdir()
    desktop, other = tmp_path / "SongScanner.lnk", tmp_path / "importante.txt"
    desktop.write_bytes(b"lnk")
    other.write_text("no se toca")
    (root / uninstall.SHORTCUTS_FILE).write_bytes(f"{desktop}\r\n{other}\r\n".encode("utf-16-le"))
    uninstall.remove_shortcuts(root)
    assert not desktop.exists() and other.exists()                     # solo .lnk apuntados
    uninstall.remove_shortcuts(tmp_path / "no-existe")                   # sin archivo: no hace nada


def test_licenses_can_be_collected_from_another_folder(tmp_path):
    """make_installer.py revisa los paquetes de Windows y Linux instalados en una carpeta aparte."""
    site = tmp_path / "site"
    info = site / "paquete_raro-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: paquete-raro\nVersion: 1.0\nLicense: MIT\n")
    (info / "RECORD").write_text("")
    entries = third_party.collect_python_licenses(["paquete-raro"], tmp_path / "out", path=[str(site)])
    assert [e.name for e in entries] == ["paquete-raro"] and "⚠" in entries[0].note       # sin archivo de licencia



def test_slim_removes_only_what_songscanner_does_not_use(tmp_path):
    """slim.py (lo ejecuta install_finish.py): fuera WebEngine, herramientas, tests, corpus… y nada de lo que se usa."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import slim
    site = tmp_path / "site"
    gone = ["PySide6/Qt6WebEngineCore.dll", "PySide6/QtWebEngineWidgets.pyd", "PySide6/designer.exe",
            "PySide6/Qt/lib/libQt6WebEngineCore.so.6", "PySide6/QtCharts.pyd", "PySide6/Qt63DRender.dll",
            "PySide6/translations/qtwebengine_locales/es.pak", "PySide6/translations/assistant_es.qm",
            "PySide6/translations/qt_help_es.qm", "PySide6/resources/icudtl.dat", "PySide6/qml/QtQuick/x.qml",
            "torch/include/c10/x.h", "torch/lib/dnnl.lib", "scipy/linalg/tests/test_x.py", "pandas/tests/x.py",
            "music21/corpus/bach/bwv1.mxl", "music21/scale/scala/scl/12-tet.scl", "pretty_midi/TimGM6mb.sf2",
            "PySide6/QtQuickWidgets.pyd", "PySide6/QtOpenGL.abi3.so", "PySide6/QtCore.pyi",
            "PySide6/Qt6QuickControls2.dll", "PySide6/Qt/plugins/qmltooling/x.so", "PySide6/Qt/plugins/sqldrivers/x.so",
            "PySide6/translations/qt_es.qm", "PySide6/translations/qtmultimedia_es.qm", "torch/bin/protoc.exe",
            "onnxruntime/transformers/x.py", "music21/musicxml/lilypondTestSuite/01a.xml"]
    kept = ["PySide6/Qt6Core.dll", "PySide6/Qt6Widgets.dll", "PySide6/Qt6Multimedia.dll", "PySide6/QtPdf.pyd",
            "PySide6/QtMultimediaWidgets.pyd", "PySide6/opengl32sw.dll", "PySide6/plugins/multimedia/ffmpegmediaplugin.dll",
            "PySide6/translations/qtbase_es.qm", "torch/lib/torch_cpu.dll", "torch/bin/torch_shm_manager",
            "onnxruntime/capi/onnxruntime.dll",
            "torch/testing/__init__.py", "music21/corpus/__init__.py", "music21/corpus/manager.py",
            "pretty_midi/__init__.py", "scipy/linalg/__init__.py", "music21/scale/scala/scl/__init__.py",
            "PySide6/QtCore.abi3.so", "PySide6/QtUiTools.pyd", "PySide6/Qt6Quick.dll", "PySide6/Qt6Qml.dll",
            "PySide6/Qt/plugins/platforms/libqxcb.so", "PySide6/plugins/styles/qmodernwindowsstyle.dll",
            "librosa/core/__init__.pyi", "music21/musicxml/lilypondTestSuite/__init__.py"]
    for name in gone + kept:
        (site / name).parent.mkdir(parents=True, exist_ok=True)
        (site / name).write_bytes(b"x" * 10)
    assert slim.slim(site) >= 10 * len(gone)
    assert [n for n in gone if (site / n).exists()] == []
    assert [n for n in kept if not (site / n).exists()] == []

    def remaining(files):                                               # el intérprete instalado, tras adelgazarlo
        python = tmp_path / "python"
        shutil.rmtree(python, ignore_errors=True)
        for name in files:
            (python / name).parent.mkdir(parents=True, exist_ok=True)
            (python / name).write_text("x")
        slim.slim_python(python)
        return sorted(str(p.relative_to(python)).replace("\\", "/") for p in python.rglob("*") if p.is_file())

    # Windows. En Windows las rutas no distinguen mayúsculas: "lib/thread*" (Tcl de Linux) se llevaba
    # Lib/threading.py y SongScanner ya no arrancaba. lib/threading.py imita ese caso en Linux.
    assert remaining(["python.exe", "Lib/tkinter/__init__.py", "tcl/init.tcl", "DLLs/tk86t.dll", "include/Python.h",
                      "Scripts/f2py.exe", "Lib/json/__init__.py", "DLLs/_ssl.pyd", "Lib/threading.py",
                      "lib/threading.py", "Lib/tkinter_extra.py"]) == \
        ["DLLs/_ssl.pyd", "Lib/json/__init__.py", "Lib/threading.py", "Lib/tkinter_extra.py", "lib/threading.py",
         "python.exe"]
    # Linux (python-build-standalone trae Tcl/Tk 9 en lib/)
    assert remaining(["bin/python3", "lib/python3.11/idlelib/x.py", "lib/python3.11/threading.py",
                      "lib/python3.11/tkinter/__init__.py", "lib/tcl9.0/init.tcl", "lib/thread3.0.6/x.tcl",
                      "lib/libtcl9.0.so", "lib/libpython3.11.so", "include/Python.h", "share/terminfo/x/xterm"]) == \
        ["bin/python3", "lib/libpython3.11.so", "lib/python3.11/threading.py", "share/terminfo/x/xterm"]
