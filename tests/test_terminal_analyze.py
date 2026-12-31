from __future__ import annotations

import numpy as np
import pytest

from app.core.audio.wav import write_wav
from app.services.benchmark_service import BenchmarkService
from app.services.chain_analysis import ChainAnalysisService
from app.terminal.menu import TerminalApp
from conftest import needs_ffmpeg
from terminal_helpers import ScriptedConsole, World
from test_evaluation_services import make_track, tone

pytestmark = needs_ffmpeg


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def run(lines, world, store, **overrides):
    console = ScriptedConsole(lines)
    rc = TerminalApp(console, world.deps(store, **overrides)).run()
    assert rc == 0 and console.unread == [], f"sobraron líneas sin consumir: {console.unread}"
    return console


def test_analyze_truth_flow_estimates_then_evaluates(world, store, tmp_path):
    import importlib.util
    museval_question = ["n"] if importlib.util.find_spec("museval") else []      # con museval instalado se pregunta si usarlo
    for i in range(3):
        make_track(tmp_path / "ds" / f"c{i}", seed=i)
    service = BenchmarkService(root=tmp_path / "out")
    console = run(["3", "2", str(tmp_path / "ds"), "2", "1",        # Analizar > ground truth > carpeta > 2 canciones > demo
                   *museval_question, "s",                           # (¿museval? no) empezar
                   "quit", "quit"], world, store, benchmark_service=service,
                  get_separator=lambda sid, **kw: __import__("app.core.processors.separation.fake_separator", fromlist=["x"]).FrequencyBandSeparator())
    text = console.text
    assert "3 canciones (musdb)" in text and "tiempo estimado" in text and "2 canciones" in text
    assert "Evaluación de demo" in text and "bass" in text and "NO museval" in text
    assert (tmp_path / "out" / "ds" / "demo" / "report.csv").is_file()


def test_analyze_truth_rejects_missing_or_empty_folder(world, store, tmp_path):
    (tmp_path / "vacia").mkdir()
    console = run(["3", "2", str(tmp_path / "no_existe"), "2", str(tmp_path / "vacia"), "quit", "quit"], world, store)
    assert "No existe la carpeta" in console.text and "No he encontrado canciones" in console.text


def test_analyze_chain_flow(world, store, tmp_path):
    song = tmp_path / "cancion.wav"
    write_wav(song, tone(440) + tone(80))
    from app.core.processors.separation.fake_separator import FrequencyBandSeparator
    service = ChainAnalysisService(root=tmp_path / "chain")
    console = run(["3", "1", str(song), "1", "1", "quit", "quit"], world, store, chain_service=service,
                  get_separator=lambda sid, **kw: FrequencyBandSeparator())
    assert "Audio residual" in console.text and "Acuerdo entre las dos aproximaciones" in console.text
    assert list((tmp_path / "chain").rglob("report.json"))


def test_analyze_menu_builds_its_default_services(tmp_path):
    """Regresión: los tests inyectaban los servicios y nunca se vio que faltaban sus imports en menu.py.
    Aquí se usan los de verdad (sin inyectar) con el separador demo."""
    import numpy as np
    from terminal_helpers import ScriptedConsole, World
    from app.core.audio.wav import write_wav
    from app.core.storage.stem_store import StemStore
    from app.terminal.menu import TerminalApp
    t = np.arange(44100 * 2) / 44100
    a = (0.3 * np.sin(2 * np.pi * 440 * t)).astype("float32")
    song = tmp_path / "c.wav"
    write_wav(song, np.stack([a, a], 1))
    world, store = World(tmp_path), StemStore(tmp_path / "s")
    deps = world.deps(store)
    assert deps.chain_service is None and deps.benchmark_service is None
    lines = ["3", "1", str(song)]
    console = ScriptedConsole(lines + ["__demo__", "__demo__", "quit", "quit", "quit"])
    # el número del separador demo depende de lo instalado: se localiza leyendo el menú
    text_demo = None
    probe = ScriptedConsole(lines + ["quit", "quit", "quit", "quit"])
    try:
        TerminalApp(probe, deps).run()
    except Exception:
        pass
    import re
    m = re.search(r"(\d+)\) Demo", probe.text)
    assert m, probe.text[-500:]
    n = m.group(1)
    console = ScriptedConsole(lines + [n, n, "quit", "quit", "quit"])
    assert TerminalApp(console, deps).run() == 0
    assert "Análisis encadenado" in console.text and "NameError" not in console.text


def test_analyze_serial_chain_saves_a_library_separation(world, store, tmp_path, monkeypatch):
    from app.config.settings import settings
    from app.core.processors.separation.fake_separator import FrequencyBandSeparator
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "datos")
    song = tmp_path / "cancion.wav"
    write_wav(song, tone(440) + tone(80))
    # 3) encadenar en serie · canción · algoritmo 1 (demo) · «s» añadir otro · algoritmo 2 (demo) · «n» terminar
    console = run(["3", "3", str(song), "1", "s", "1", "n", "quit", "quit"], world, store,
                  get_separator=lambda sid, **kw: FrequencyBandSeparator())
    assert "Cadena:" in console.text and "Guardado en la biblioteca como «chain-" in console.text
    saved = store.list_songs()
    assert len(saved) == 1 and saved[0].title == "cancion"
    steps = sorted(p.name for p in (tmp_path / "datos" / "analysis" / "serial").rglob("paso*") if p.is_dir())
    assert len(steps) == 2 and steps[0].startswith("paso1_") and steps[1].startswith("paso2_")
    assert list((tmp_path / "datos" / "analysis" / "serial").rglob("paso2_*/other.wav"))


def test_process_wizard_offers_chaining_and_transcribes_the_result(world, store, tmp_path, monkeypatch):
    """«Procesar» ofrece 'Encadenar varios algoritmos en serie…': separa en cadena y transcribe el resultado."""
    from app.config.settings import settings
    from app.core.processors.separation.fake_separator import FrequencyBandSeparator
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "datos")
    song = tmp_path / "cancion.wav"
    write_wav(song, tone(440) + tone(80))
    # 1) Procesar · 3) Encadenar · algoritmo 1 (demo) · «s» otro · algoritmo 2 (demo) · «n» listo
    # · (paso del modelo: no pregunta) · transcriptor nº 2 (demo) · archivo · salir
    console = run(["1", "3", "1", "s", "1", "n", "2", str(song), "exit"], world, store,
                  get_separator=lambda sid, **kw: FrequencyBandSeparator())
    assert "Encadenar varios algoritmos en serie" in console.text and "Cadena: " in console.text
    assert "Los modelos ya se eligieron" in console.text
    assert "Ajustes: Encadenado:" in console.text
    saved = store.list_songs()
    assert len(saved) == 1 and len(saved[0].separations) == 1 and saved[0].separations[0].startswith("chain-")
    assert "Transcrib" in console.text and "ERROR" not in console.text


def test_chain_building_can_be_cancelled_with_quit(world, store, tmp_path):
    from app.core.processors.separation.fake_separator import FrequencyBandSeparator
    # Procesar · Encadenar · 'quit' en el primer algoritmo: vuelve a la lista de separadores (no se rompe)
    console = run(["1", "3", "quit", "quit", "quit"], world, store,
                  get_separator=lambda sid, **kw: FrequencyBandSeparator())
    assert console.text.count("Procesar · 1/4 · Separador") >= 2
