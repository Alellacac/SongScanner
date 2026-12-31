"""
Pruebas de estrés: entradas raras, muchas repeticiones, hilos a la vez y cancelaciones a destiempo.
No van en la batería normal (tardan): se lanzan con

    python -m pytest -m stress -q

Cada prueba busca que la aplicación falle de forma CONTROLADA (un error con mensaje, nunca un cuelgue,
un hilo muerto, una biblioteca rota o archivos a medias).
"""
import json
import os
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import make_mix, needs_ffmpeg  # noqa: E402
from test_gui_interaction import FakeJobs, app, destroy, isolated_settings, wait  # noqa: E402,F401

from app.core.audio.decoder import SAMPLE_RATE  # noqa: E402
from app.core.audio.wav import write_wav  # noqa: E402
from app.core.models.note import NoteEvent  # noqa: E402
from app.core.processors.separation.fake_separator import FrequencyBandSeparator  # noqa: E402
from app.core.storage.stem_store import StemStore  # noqa: E402

pytestmark = pytest.mark.stress
RANDOM = random.Random(1234)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def library_is_sane(store: StemStore) -> None:
    """La biblioteca se puede listar y cada separación guardada se puede cargar entera."""
    for song in store.list_songs():
        for key in store.list_separations(song.song_id):
            stored = store.load(song.song_id, key)
            assert stored is not None and all(Path(p).is_file() for p in stored.stems.values()), (song, key)


# ============================================================================ audio raro

def weird_files(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    (folder / "vacio.wav").write_bytes(b"")
    files["vacío (0 bytes)"] = folder / "vacio.wav"
    (folder / "basura.mp3").write_bytes(os.urandom(50_000))
    files["bytes aleatorios"] = folder / "basura.mp3"
    (folder / "texto.flac").write_text("esto no es audio\n" * 100)
    files["texto con extensión de audio"] = folder / "texto.flac"
    write_wav(folder / "entera.wav", make_mix(2.0))
    data = (folder / "entera.wav").read_bytes()
    (folder / "cortada.wav").write_bytes(data[: len(data) // 3])
    files["WAV cortado"] = folder / "cortada.wav"
    (folder / "cabecera.wav").write_bytes(data[:44])
    files["solo cabecera WAV"] = folder / "cabecera.wav"
    write_wav(folder / "corta.wav", make_mix(0.02))
    files["20 ms"] = folder / "corta.wav"
    write_wav(folder / "silencio.wav", np.zeros((SAMPLE_RATE * 20, 2), np.float32))
    files["20 s de silencio"] = folder / "silencio.wav"
    write_wav(folder / "saturada.wav", np.clip(RANDOM.choice([8, 20]) * make_mix(3.0), -1, 1))
    files["saturada"] = folder / "saturada.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=8000:duration=2", "-ac", "1", folder / "mono8k.wav")
    files["mono 8 kHz"] = folder / "mono8k.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=220:sample_rate=96000:duration=2", "-ac", "6", "-c:a", "pcm_s24le",
           folder / "6canales.wav")
    files["6 canales 96 kHz 24 bits"] = folder / "6canales.wav"
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=330:duration=3", "-c:a", "libmp3lame", "-b:a", "64k",
           folder / "música con tildes ñ y espacios — 🎵.mp3")
    files["nombre con tildes, espacios y emoji"] = folder / "música con tildes ñ y espacios — 🎵.mp3"
    ffmpeg("-f", "lavfi", "-i", "color=c=black:s=64x64:d=2", "-f", "lavfi", "-i", "sine=frequency=500:duration=2",
           "-shortest", "-c:v", "libx264", "-c:a", "aac", folder / "video.mp4")
    files["vídeo con audio"] = folder / "video.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=black:s=64x64:d=2", "-c:v", "libx264", folder / "sin_audio.mp4")
    files["vídeo SIN audio"] = folder / "sin_audio.mp4"
    return files


@needs_ffmpeg
def test_separating_weird_files_fails_cleanly_and_keeps_the_library_sane(tmp_path):
    from app.services.separation_service import SeparationService
    store = StemStore(tmp_path / "lib")
    service = SeparationService(store)
    outcome = {}
    for name, path in weird_files(tmp_path / "in").items():
        started = time.monotonic()
        try:
            report = service.separate_song(path, FrequencyBandSeparator())
            outcome[name] = f"ok ({len(report.stems)} pistas)"
        except Exception as exc:                                     # controlado: excepción con mensaje
            assert str(exc), f"{name}: error sin mensaje ({type(exc).__name__})"
            outcome[name] = f"{type(exc).__name__}: {str(exc)[:70]}"
        assert time.monotonic() - started < 60, f"{name}: tarda demasiado"
    print("\n" + "\n".join(f"  {k:38} {v}" for k, v in outcome.items()))
    library_is_sane(store)
    for name in ("vacío (0 bytes)", "bytes aleatorios", "texto con extensión de audio", "vídeo SIN audio"):
        assert not outcome[name].startswith("ok"), f"{name} no debería «separarse»"


@needs_ffmpeg
def test_transcribing_weird_stems_never_crashes(tmp_path):
    from app.core.processors.transcription.registry import create_transcriber
    from app.core.processors.transcription.drum_transcriber import DrumTranscriber
    cases = {
        "silencio": np.zeros((SAMPLE_RATE * 5, 2), np.float32),
        "10 ms": make_mix(0.01),
        "ruido blanco": np.clip(np.random.default_rng(1).normal(0, 0.5, (SAMPLE_RATE * 4, 2)), -1, 1).astype(np.float32),
        "saturado": np.sign(make_mix(3.0)).astype(np.float32),
        "con NaN": np.where(np.arange(SAMPLE_RATE * 2)[:, None] % 1000 == 0, np.nan, make_mix(2.0)).astype(np.float32),
        "DC": np.full((SAMPLE_RATE * 3, 2), 0.7, np.float32),
    }
    transcribers = [create_transcriber("basic_pitch"), DrumTranscriber()]
    for transcriber in transcribers:
        for name, audio in cases.items():
            try:
                notes = transcriber.transcribe(audio, SAMPLE_RATE)
            except Exception as exc:
                assert str(exc), f"{name}: error sin mensaje"
                continue
            for note in notes.notes:
                assert 0 <= note.pitch <= 127 and 1 <= note.velocity <= 127 and note.end >= note.start >= 0, (name, note)
                assert np.isfinite([note.start, note.end]).all(), (name, note)


# ============================================================================ biblioteca

def test_many_threads_writing_the_library_at_once(tmp_path):
    store = StemStore(tmp_path / "lib")
    stems = {"bass": np.zeros((2000, 2), np.float32), "vocals": np.ones((2000, 2), np.float32) * 0.1}
    errors = []

    def writer(worker):
        try:
            for i in range(15):
                song = f"song{(worker + i) % 6}"
                store.write_song_meta(song, f"Canción {song}", tmp_path / f"{song}.wav", 1.0)
                store.save(song, f"sep{worker}", stems, {"separator": f"sep{worker}"})
                store.list_songs()
                if i % 5 == 4:
                    store.delete(song, f"sep{worker}")
        except Exception as exc:
            errors.append(repr(exc))

    threads = [threading.Thread(target=writer, args=(w,)) for w in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not errors, errors[:5]
    library_is_sane(store)


def test_a_damaged_library_still_lists(tmp_path):
    store = StemStore(tmp_path / "lib")
    stems = {"bass": np.zeros((1000, 2), np.float32)}
    for i in range(6):
        store.write_song_meta(f"s{i}", f"Canción {i}", tmp_path / "x.wav", 1.0)
        store.save(f"s{i}", "demo", stems, {"separator": "demo"})
    root = tmp_path / "lib"
    (root / "s0" / "song.json").write_text("{ roto")                       # JSON roto
    (root / "s1" / "song.json").write_bytes(os.urandom(64))                 # binario
    (root / "s2" / "song.json").write_text("[1, 2, 3]")                     # JSON de otro tipo
    sep3 = next((root / "s3" / "stems").iterdir())
    for f in sep3.glob("*.wav"):
        f.unlink()                                                          # pistas borradas a mano
    (root / "s4" / "song.json").unlink()                                    # sin metadatos
    (root / "basura.txt").write_text("no es una canción")
    (root / "carpeta rara con espacios").mkdir()
    songs = store.list_songs()                                              # no debe lanzar
    assert {s.song_id for s in songs} >= {"s5"}
    for song in songs:
        for key in store.list_separations(song.song_id):
            stored = store.load(song.song_id, key)
            if stored is not None:
                assert all(Path(p).is_file() for p in stored.stems.values()), (song.song_id, key)


def test_exporting_a_big_and_messy_library(tmp_path):
    from app.core import uninstall
    store = StemStore(tmp_path / "lib")
    stems = {"bass": np.zeros((500, 2), np.float32)}
    titles = ["Misma canción"] * 5 + ["", "...", "a" * 300, 'AC/DC: "T.N.T"?', "con\nsalto", "CON", "nul", "  espacios  ",
                                       "🎵🎶", "ñandú", "aux.remix", "COM1"]
    for i, title in enumerate(titles * 10):
        sid = f"{i:016x}"
        store.write_song_meta(sid, title, tmp_path / "x.wav", 1.0)
        store.save(sid, "demo", stems, {"separator": "demo"})
    (tmp_path / "lib" / f"{1:016x}" / "song.json").write_text("roto")
    target = uninstall.export_library(tmp_path / "fuera", tmp_path / "lib")
    uninstall.export_library(tmp_path / "fuera", tmp_path / "lib")             # dos veces: no falla
    exported = list(target.iterdir())
    assert len(exported) == len(titles) * 10                                     # ninguna se pisa con otra
    for folder in exported:
        assert len(folder.name) < 120 and "\n" not in folder.name and "/" not in folder.name
        assert folder.name.split(".")[0].strip().upper() not in {"CON", "NUL", "PRN", "AUX", "COM1"}, folder.name  # reservados en Windows


# ============================================================================ cola de trabajos

def test_starting_and_cancelling_jobs_quickly_never_leaves_the_queue_stuck(app, tmp_path):
    from app.gui.jobs import JobManager
    jobs = JobManager(StemStore(tmp_path / "lib"))
    finished = []
    for kind in ("finished", "failed", "cancelled"):
        getattr(jobs, kind).connect(lambda *a, k=kind: finished.append(k))
    try:
        started = 0
        for i in range(150):
            def work(progress, cancelled, i=i):
                for _ in range(RANDOM.randint(0, 5)):
                    if cancelled():
                        from app.gui.jobs import SetupCancelled
                        raise SetupCancelled()
                    progress(0.5, "x")
                    time.sleep(0.001)
                if i % 7 == 0:
                    raise RuntimeError("falla a propósito")
                return i
            if jobs.run_setup(f"trabajo {i}", work):
                started += 1
                if RANDOM.random() < 0.5:
                    jobs.cancel()
            assert wait(app, lambda: not jobs.is_busy, 10), f"cola atascada en el trabajo {i}"
        assert started == 150 and len(finished) == 150
    finally:
        jobs.shutdown()


def test_hundreds_of_light_tasks_and_a_shutdown_in_the_middle(app, tmp_path):
    from app.gui.jobs import JobManager
    jobs = JobManager(StemStore(tmp_path / "lib"))
    done, failed = [], []
    for i in range(400):
        jobs.light.run((lambda i=i: i if i % 13 else 1 / 0), done.append, failed.append)
    assert wait(app, lambda: len(done) + len(failed) == 400, 30)
    assert len(failed) == 400 // 13 + 1
    gate = threading.Event()
    jobs.run_setup("largo", lambda p, c: gate.wait(30))
    t0 = time.monotonic()
    jobs.shutdown()                                   # el trabajo no mira la cancelación: shutdown no se cuelga
    assert time.monotonic() - t0 < 12
    gate.set()


# ============================================================================ interfaz

def test_options_page_rebuilt_many_times_does_not_leak_widgets(app, isolated_settings, tmp_path, monkeypatch):
    from app.config.settings import settings
    from app.gui.pages.options_page import OptionsPage
    monkeypatch.setattr(settings, "MODELS_DIR", tmp_path / "models")
    page = OptionsPage()
    page.setup(FakeJobs())
    try:
        app.processEvents()
        baseline = len(page.findChildren(QtWidgets.QWidget))
        for i in range(200):
            page._fill_components()
            if i % 20 == 0:
                page.retranslate()
            app.processEvents()
        from PySide6.QtCore import QEvent
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)    # lo que el bucle de eventos borraría
        app.processEvents()
        assert len(page.findChildren(QtWidgets.QWidget)) <= baseline + 5
    finally:
        destroy(app, page)


def close_window(app, window):
    window.jobs.unsaved.keep_all()
    window.jobs.shutdown()
    window.engine.close()
    destroy(app, window)


def test_main_window_opened_and_closed_repeatedly_and_pages_switched_fast(app, isolated_settings, tmp_path):
    from app.gui.main_window import MainWindow
    for _round in range(4):
        window = MainWindow(store=StemStore(tmp_path / "lib"))
        window.show()
        for _ in range(80):
            window.go_to(RANDOM.randrange(6))
            app.processEvents()
        close_window(app, window)


def test_library_page_with_hundreds_of_songs(app, isolated_settings, tmp_path):
    from app.gui.main_window import MainWindow
    store = StemStore(tmp_path / "lib")
    stems = {"bass": np.zeros((200, 2), np.float32)}
    for i in range(300):
        sid = f"{i:016x}"
        store.write_song_meta(sid, f"Canción {i} " + "ñ" * (i % 30), tmp_path / f"{i}.wav", 1.0 + i)
        store.save(sid, "demo", stems, {"separator": "demo"})
    t0 = time.monotonic()
    window = MainWindow(store=store)
    window.show()
    window.go_to(1)
    views = window.ui.libraryPage.findChildren(QtWidgets.QAbstractItemView)
    try:
        assert wait(app, lambda: any(v.model() is not None and v.model().rowCount() >= 300 for v in views), 30), \
            [v.model().rowCount() for v in views if v.model() is not None]
        assert time.monotonic() - t0 < 30
    finally:
        close_window(app, window)


def test_piano_roll_and_score_with_a_huge_transcription(app, tmp_path):
    from app.core.music.analysis import analyze
    from app.gui.widgets.piano_roll import render_roll_image
    rng = np.random.default_rng(3)
    notes = {}
    for stem in ("piano", "bass", "vocals", "other"):
        starts = np.sort(rng.uniform(0, 600, 6000))
        notes[stem] = [NoteEvent(float(s), float(s + rng.uniform(0.02, 3)), int(rng.integers(21, 109)),
                                 int(rng.integers(1, 128))) for s in starts]
    notes["vacío"] = []
    notes["una"] = [NoteEvent(0.0, 0.0, 60, 100)]                         # duración cero
    t0 = time.monotonic()
    analysis = analyze(notes)
    image = render_roll_image(notes, analysis, 600.0)
    assert not image.isNull()
    assert time.monotonic() - t0 < 60


# ============================================================================ terminal

def test_terminal_menu_survives_random_typing(tmp_path):
    from terminal_helpers import ScriptedConsole, World
    from app.terminal.menu import TerminalApp
    vocabulary = ["", " ", "1", "2", "3", "9", "0", "-1", "99999999999999", "quit", "exit", "q", "help", "ayuda",
                  "y", "n", "s", "sí", "no", "\x00", "🎵", "a" * 5000, "../../etc/passwd", str(tmp_path), "1 2", "1,2",
                  "¿?", "QUIT", "back", "\t", "~nadie_que_exista", "\"", "'", "a" * 300 + "/b"]
    for seed in range(40):
        rng = random.Random(seed)
        lines = [rng.choice(vocabulary) for _ in range(120)] + ["exit"]
        world = World(tmp_path)
        console = ScriptedConsole(lines)
        rc = TerminalApp(console, world.deps(StemStore(tmp_path / "lib"))).run()
        assert rc in (0, None), (seed, rc)


# ============================================================================ .env

def test_env_editor_with_a_hostile_env_file(tmp_path):
    from app.gui import env_editor
    env = tmp_path / ".env"
    env.write_bytes("DATA_DIR=data\n=sin clave\nSIN_IGUAL\nCOMILLAS=\"abierta\nUNICODE=ñandú🎵\n"
                    "EXPORT export X=1\n  ESPACIOS  =  valor  \n# comentario = no\nDUP=1\nDUP=2\n".encode() + b"\xff\xfe\n")
    values = env_editor.read_env(env)
    text = env_editor.render_env(env_editor.example_text(), values)
    assert "DATA_DIR" in text
    json.dumps(values)                                                        # todo es texto serializable


# ============================================================================ procesar y cancelar a destiempo

@needs_ffmpeg
def test_processing_and_cancelling_at_random_moments_leaves_no_half_results(app, tmp_path):
    from app.gui.jobs import JobManager
    songs = []
    for i in range(6):
        path = tmp_path / f"cancion {i}.wav"
        write_wav(path, make_mix(4.0 + i))
        songs.append(path)
    store = StemStore(tmp_path / "lib")
    jobs = JobManager(store)
    outcomes = []
    for kind in ("finished", "failed", "cancelled"):
        getattr(jobs, kind).connect(lambda *a, k=kind: outcomes.append(k))
    try:
        for round_ in range(18):
            song = songs[round_ % len(songs)]
            assert jobs.process(song, FrequencyBandSeparator(), None, song.stem)
            delay = RANDOM.choice([0, 0.001, 0.01, 0.05, 0.2])
            deadline = time.monotonic() + delay
            while time.monotonic() < deadline:
                app.processEvents()
            if RANDOM.random() < 0.6:
                jobs.cancel()
            assert wait(app, lambda: not jobs.is_busy, 30), f"atascado en la ronda {round_}"
        jobs.unsaved.keep_all()
    finally:
        jobs.shutdown()
    assert len(outcomes) == 18 and "failed" not in outcomes, outcomes
    leftovers = [p for p in (tmp_path / "lib").rglob("*") if ".tmp-" in p.name or ".old-" in p.name]
    assert not leftovers, leftovers[:5]
    library_is_sane(store)


# ============================================================================ .env con valores absurdos

def test_the_app_starts_with_nonsense_in_every_env_value(tmp_path):
    from app.gui import env_editor
    keys = [e.key for s in env_editor.parse_example(env_editor.example_text()) for e in s.entries]
    nonsense = ["@@@", "-1", "99999999999", "ñandú🎵", "a" * 2000, "C:\\no\\existe:*?", "\x7f", "  ", "none", "true"]
    script = (
        "import sys\n"
        "from PySide6.QtCore import QTimer\n"
        "from app.gui.qt_app import ensure_qt_app\n"
        "app = ensure_qt_app()\n"
        "from app.gui.main_window import MainWindow\n"
        "w = MainWindow(); w.show()\n"
        "for page in range(6): w.go_to(page); app.processEvents()\n"
        "QTimer.singleShot(500, lambda: (w.jobs.unsaved.keep_all(), w.close(), app.quit()))\n"
        "app.exec()\n"
        "print('ARRANCA')\n")
    root = Path(__file__).resolve().parents[1]
    for round_, value in enumerate(nonsense):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", SONGSCANNER_ENV_FILE=str(tmp_path / f"no{round_}.env"))
        for key in keys:
            env[key] = value
        env["DATA_DIR"] = str(tmp_path / f"datos{round_}")              # lo único que necesita ser válido (escribe)
        for key in ("LIBRARY_DIR", "CACHE_DIR", "PROJECTS_DIR", "MODELS_DIR", "LOG_DIR"):
            env.pop(key, None)
        result = subprocess.run([sys.executable, "-c", script], cwd=root, env=env, capture_output=True, text=True,
                                timeout=120)
        assert "ARRANCA" in result.stdout, f"valor {value[:20]!r}:\n{result.stderr[-1500:]}"


# ============================================================================ reproductor

def test_audio_engine_survives_frantic_use(app):
    from app.core.audio.audio_engine import AudioEngine
    engine = AudioEngine()
    rng = random.Random(7)
    try:
        lengths = [SAMPLE_RATE * 3, SAMPLE_RATE * 5, 10, 1]                  # pistas de distinta duración (y diminutas)
        for i, n in enumerate(lengths):
            engine.add_track(f"t{i}", f"Pista {i}", np.zeros((n, 2), np.int16))
        actions = [
            lambda: engine.play(), lambda: engine.pause(), lambda: engine.stop(), lambda: engine.toggle(),
            lambda: engine.seek(rng.uniform(-10, 20)), lambda: engine.seek(float("nan")), lambda: engine.seek(1e12),
            lambda: engine.set_volume(f"t{rng.randrange(4)}", rng.uniform(-2, 5)),
            lambda: engine.set_muted(f"t{rng.randrange(4)}", rng.random() < 0.5),
            lambda: engine.set_solo(f"t{rng.randrange(4)}", rng.random() < 0.5),
            lambda: engine.set_master_volume(rng.uniform(-1, 3)), lambda: engine.take_level_stats(),
            lambda: engine.add_track("extra", "Extra", np.zeros((rng.randrange(1, SAMPLE_RATE), 2), np.int16)),
            lambda: engine.remove_track("extra"), lambda: engine.remove_track("no_existe"),
        ]
        for step in range(1500):
            try:
                rng.choice(actions)()
            except (KeyError, ValueError) as exc:              # rechazos explícitos: válidos si llevan mensaje
                assert str(exc), step
            pos = engine.position
            assert np.isfinite(pos) and 0 <= pos <= engine.duration + 0.05, (step, pos, engine.duration)
            if step % 50 == 0:
                app.processEvents()
        engine.clear()
        engine.play()
        engine.seek(5)
    finally:
        engine.close()


@needs_ffmpeg
def test_process_and_transcribe_extreme_songs_end_to_end(app, tmp_path):
    from app.core.processors.transcription.registry import create_transcriber
    from app.gui.jobs import JobManager
    cases = {"silencio": np.zeros((SAMPLE_RATE * 6, 2), np.float32), "30 ms": make_mix(0.03),
             "ruido": np.clip(np.random.default_rng(2).normal(0, 0.4, (SAMPLE_RATE * 5, 2)), -1, 1).astype(np.float32)}
    store = StemStore(tmp_path / "lib")
    jobs = JobManager(store)
    results = []
    jobs.finished.connect(lambda kind, result: results.append(kind))
    jobs.failed.connect(lambda kind, message: results.append(f"FALLO {kind}: {message}"))
    try:
        for name, audio in cases.items():
            path = tmp_path / f"{name}.wav"
            write_wav(path, audio)
            assert jobs.process(path, FrequencyBandSeparator(), create_transcriber("basic_pitch"), name)
            assert wait(app, lambda: not jobs.is_busy, 120), name
        jobs.unsaved.keep_all()
    finally:
        jobs.shutdown()
    assert not [r for r in results if r.startswith("FALLO")], results
    library_is_sane(store)
