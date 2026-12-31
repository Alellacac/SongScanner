import re

import numpy as np
import pytest

from app.core.audio.audio_engine import AudioEngine
from app.core.audio.wav import write_wav
from app.core.processors.separation.fake_separator import FrequencyBandSeparator
from app.services.separation_service import SeparationService
from app.terminal.menu import TerminalApp, resolve_audio_paths
from app.terminal.player import TerminalPlayer
from conftest import make_mix, needs_ffmpeg
from terminal_helpers import ScriptedConsole, World

pytestmark = needs_ffmpeg


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def run(lines, world, store, **overrides):
    console = ScriptedConsole(lines)
    rc = TerminalApp(console, world.deps(store, **overrides)).run()
    assert rc == 0 and console.unread == [], f"sobraron líneas sin consumir: {console.unread}"
    return console


@pytest.fixture
def processed(store, melody_song):
    """Una canción ya separada (con el separador demo) en la biblioteca."""
    SeparationService(store).separate_song(melody_song, FrequencyBandSeparator())
    return melody_song


@pytest.fixture
def melody_song(tmp_path):
    from conftest import MELODY, make_melody
    audio, _ = make_melody(MELODY, sample_rate=44100)
    path = tmp_path / "melodia.wav"
    write_wav(path, np.stack([audio, audio], 1))
    return path


def engine_deps(qapp):
    return dict(engine_factory=lambda: AudioEngine())


# =========================================================== menú principal y reglas

def test_quit_at_the_root_leaves_the_program(world, store):
    console = run(["quit"], world, store)
    assert "Hasta luego." in console.text and "Procesar canciones" in console.text and "Cargar canciones" in console.text


def test_exit_at_the_root_leaves_the_program(world, store):
    assert "Hasta luego." in run(["exit"], world, store).text


def test_root_rejects_bad_numbers(world, store):
    console = run(["9", "abc", "quit"], world, store)
    assert console.count("Elige un número entre 1 y 3") == 2


def test_the_banner_explains_quit_and_exit(world, store):
    text = run(["quit"], world, store).text
    assert "quit" in text and "exit" in text and "menú anterior" in text


# ================================================================ procesar: pasos

def test_process_with_demo_and_no_transcription_then_walk_back_with_quit(world, store, melody_song):
    console = run([
        "1",                    # Procesar canciones
        "1",                    # separador: Demo (el único instalado)
        "1",                    # (el demo no tiene modelos: se salta) transcripción: no transcribir
        str(melody_song),       # canción
        "quit",                 # canciones -> vuelve a transcripción
        "quit",                 # transcripción -> (se salta el paso de modelo) separador
        "quit",                 # separador -> menú principal
        "quit",                 # menú principal -> sale
    ], world, store)
    text = console.text
    assert "Este separador no tiene modelos" in text and text.count("Este separador no tiene modelos") == 1
    assert "Separando 'melodia.wav'" in text and "4 pistas" in text and "AVISO: el separador 'demo' NO separa" in text
    assert text.count("Procesar · 3/4") == 2                                     # se volvió a ese paso con quit
    assert text.count("Procesar · 1/4") == 2 and text.count("Menú principal") == 2      # la lista de separadores se ve al volver
    songs = store.list_songs()
    assert [s.title for s in songs] == ["melodia"] and songs[0].separations == ["demo"]


def test_not_installed_options_are_listed_apart_with_the_install_warning(world, store):
    console = run(["1", "2", "n", "quit", "quit"], world, store)
    text = console.text
    assert "Instalados:" in text and "Disponibles pero NO instalados — se instalarán si los seleccionas:" in text
    assert re.search(r"1\) Demo.*\n", text) and re.search(r"2\) SCNet \(IA\)  — no instalado", text)
    assert "«SCNet (IA)» NO está instalado: se instalará ahora si continúas." in text
    assert "Se ejecutará:" in text and "pip install scnet" in text and "nota del plan" in text
    assert "¿Instalarlo ahora?" in text
    assert world.installs == []                                                  # dijo que no: no se instaló nada
    assert text.count("Procesar · 1/4") == 2                                     # y volvió a mostrar la lista


def test_installing_a_separator_proceeds_to_its_models(world, store):
    console = run(["1", "2", "s", "1", "1", "exit"], world, store)
    text = console.text
    assert world.installs == ["plan scnet"] and "Instalado correctamente." in text
    assert "Procesar · 2/4 · Modelo de SCNet (IA)" in text
    assert "Descargados:" in text and "Disponibles pero NO descargados — se descargarán si los seleccionas:" in text
    assert "Ajustes: SCNet (IA) · modelo scnet · sin transcripción" in text


def test_a_failed_installation_stays_on_the_step(world, store):
    world.install_ok = False
    console = run(["1", "2", "s", "quit", "quit"], world, store)
    assert "La instalación falló" in console.text and world.installs == ["plan scnet"]
    assert console.text.count("Procesar · 1/4") == 2


def test_when_installing_is_not_possible_it_says_why_and_does_not_ask(world, store):
    world.can = (False, "Esta versión empaquetada no puede instalar paquetes.")
    console = run(["1", "2", "quit", "quit"], world, store)
    assert "Esta versión empaquetada no puede instalar paquetes." in console.text
    assert "¿Instalarlo ahora?" not in console.text and world.installs == []


def test_unknown_installer_explains_it(world, store):
    console = run(["1", "2", "quit", "quit"], world, store, plan_for=lambda cid: None)
    assert "No sé instalarlo automáticamente" in console.text


def test_a_model_not_downloaded_warns_and_downloads_on_confirmation(world, store):
    world.ia_installed = True
    console = run(["1", "1", "2", "s", "1", "exit"], world, store)              # scnet; scnet_large (sin descargar); sin transcripción
    text = console.text
    assert "El modelo «scnet_large» NO está descargado: se descargará ahora si continúas." in text
    assert str(world.weights_dir) in text and "necesita conexión a Internet" in text
    assert world.downloads == [("scnet_large", world.weights_dir)] and "Descargado correctamente." in text
    assert "modelo scnet_large" in text


def test_declining_a_download_shows_the_models_again(world, store):
    world.ia_installed = True
    console = run(["1", "1", "2", "n", "1", "1", "exit"], world, store)
    assert world.downloads == [] and console.text.count("Procesar · 2/4") == 2
    assert "modelo scnet ·" in console.text and "modelo scnet_large" not in console.text


def test_a_failed_download_reports_the_error_and_stays(world, store):
    world.ia_installed = True
    world.download_error = "sin conexión"
    console = run(["1", "1", "3", "s", "quit", "quit", "quit"], world, store)
    assert "ERROR: sin conexión" in console.text and world.downloads == []
    assert console.text.count("Procesar · 2/4") == 2


def test_quit_in_the_model_step_goes_back_to_the_separator(world, store):
    world.ia_installed = True
    console = run(["1", "1", "quit", "quit", "quit"], world, store)
    assert console.text.count("Procesar · 1/4") == 2 and console.text.count("Procesar · 2/4") == 1


def test_exit_deep_in_the_wizard_leaves_everything(world, store):
    world.ia_installed = True
    console = run(["1", "1", "exit"], world, store)
    assert "Hasta luego." in console.text and console.text.count("Menú principal") == 1


def test_transcriber_step_lists_installed_and_available_and_can_install(world, store):
    console = run(["1", "1", "3", "s", "exit"], world, store)                   # demo; Basic Pitch (sin instalar)
    text = console.text
    assert "No transcribir (solo separar)" in text and "3) Basic Pitch (IA)  — no instalado" in text
    assert "«Basic Pitch (IA)» NO está instalado" in text and world.installs == ["plan basic_pitch"]
    assert "transcripción: Basic Pitch (IA)" in text


# ============================================================== procesar: canciones

def test_songs_step_handles_bad_paths_folders_and_several_files(world, store, tmp_path):
    folder = tmp_path / "musica"; folder.mkdir()
    write_wav(folder / "a.wav", make_mix(1.0)); write_wav(folder / "b.wav", make_mix(1.2))      # contenidos DISTINTOS
    (folder / "notas.txt").write_text("no es audio")
    (tmp_path / "vacia").mkdir()
    other = tmp_path / "otra cancion.wav"; write_wav(other, make_mix(1.4))
    console = run(["1", "1", "1",
                   "/no/existe.wav", str(folder / "notas.txt"), str(tmp_path / "vacia"),
                   str(folder),                                                  # dos canciones
                   f'"{other}"',                                                 # con comillas y espacios
                   "", "exit"], world, store)
    text = console.text
    assert "No existe: /no/existe.wav" in text and "Formato no soportado (.txt): notas.txt" in text
    assert "La carpeta no contiene audio" in text
    assert text.count("Separando '") == 3 and len(store.list_songs()) == 3


def test_process_with_transcription_saves_midi_and_transcribes_drums(world, store, melody_song):
    console = run(["1", "1", "2", str(melody_song), "exit"], world, store)      # transcriptor: Demo
    text = console.text
    assert "Transcribiendo 'melodia.wav' con Demo" in text and "AVISO: el transcriptor 'demo'" in text
    assert re.search(r"vocals\s+6 notas", text) and re.search(r"drums\s+\d+ golpes", text) and "(omitida)" not in text
    song = store.list_songs()[0]
    stored = world_tstore(store).load(song.song_id, "demo", "demo")
    assert stored.stems["vocals"].note_count == 6 and stored.stems["vocals"].midi_path.is_file()


def world_tstore(store):
    from app.core.storage.transcription_store import TranscriptionStore
    return TranscriptionStore(store.root)


def test_processing_the_same_song_again_reuses_results(world, store, melody_song):
    console = run(["1", "1", "1", str(melody_song), str(melody_song), "exit"], world, store)
    assert "Ya estaba separada con estos ajustes" in console.text


def test_a_broken_audio_file_does_not_stop_the_wizard(world, store, tmp_path):
    bad = tmp_path / "roto.mp3"; bad.write_bytes(b"\0" * 2048)
    good = tmp_path / "bien.wav"; write_wav(good, make_mix(1.0))
    console = run(["1", "1", "1", str(bad), str(good), "exit"], world, store)
    assert "ERROR:" in console.text and "bien" in [s.title for s in store.list_songs()]


# =================================================================== cargar

def test_load_with_an_empty_library(world, store):
    console = run(["2", "quit", "quit"], world, store)
    assert "Todavía no hay canciones procesadas" in console.text


def test_load_lists_songs_and_opens_the_player(qapp, world, store, processed):
    console = run(["2", "1", "status", "mute 0", "status", "vol 1 50", "status", "bogus", "help",
                   "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    text = console.text
    assert "Canciones procesadas:" in text and "1) melodia" in text and "separaciones: demo" in text
    assert "MIDI: no" in text and "La original empieza SILENCIADA" in text
    assert re.search(r"\[0\] Mezcla original\s+vol=100%\s+M-", text)             # la original arranca silenciada
    assert re.search(r"\[0\] Mezcla original\s+vol=100%\s+--", text)             # tras `mute 0`
    assert "vol= 50%" in text and "Comando desconocido" in text
    assert "midi" in text and "transcribe" in text and "export" in text          # los extras aparecen en la ayuda
    assert text.count("=== Cargar canciones ===") == 2                           # quit del reproductor volvió a la lista


def test_quit_in_the_player_goes_to_the_list_then_root_then_exits(qapp, world, store, processed):
    console = run(["2", "1", "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    assert console.text.count("=== Cargar canciones ===") == 2 and console.text.count("Menú principal") == 2


def test_exit_in_the_player_leaves_everything(qapp, world, store, processed):
    console = run(["2", "1", "exit"], world, store, **engine_deps(qapp))
    assert "Hasta luego." in console.text and console.text.count("Menú principal") == 1


def test_player_extras_transcribe_midi_and_export(qapp, world, store, processed, tmp_path):
    out = tmp_path / "salida"
    console = run(["2", "1", "midi", "transcribe", "1", "midi", f"export {out}", "quit", "quit", "quit"],
                  world, store, **engine_deps(qapp))
    text = console.text
    assert "Esta canción aún no está transcrita: usa 'transcribe'." in text
    assert "Transcripción a MIDI" in text and "No transcribir" not in text.split("Transcripción a MIDI")[1].split(">")[0]
    assert re.search(r"vocals\s+6 notas  ->", text)
    assert sorted(p.name for p in out.iterdir()) == [f"melodia - {s}.mid" for s in ("bass", "drums", "other", "vocals")]
    # y ahora la biblioteca sabe que tiene MIDI
    console2 = run(["2", "quit", "quit"], world, store)
    assert "MIDI: sí" in console2.text


def test_transcribe_can_be_cancelled_with_quit(qapp, world, store, processed):
    console = run(["2", "1", "transcribe", "quit", "midi", "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    assert "Cancelado." in console.text and "aún no está transcrita" in console.text


def test_export_needs_a_folder_and_midi(qapp, world, store, processed):
    console = run(["2", "1", "export x", "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    assert "No hay MIDI que exportar" in console.text


def test_a_song_whose_original_was_moved_still_plays_its_stems(qapp, world, store, processed):
    processed.unlink()
    console = run(["2", "1", "status", "transcribe", "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    text = console.text
    assert "La canción original ya no está en su sitio: solo se cargarán los stems." in text
    assert "Mezcla original" not in text.split("Escribe 'help'")[0].split("solo se cargarán")[1]
    assert "no se puede transcribir" in text


def test_a_plain_audio_file_can_be_played_without_processing(qapp, world, store, melody_song):
    console = run(["2", str(melody_song), "status", "midi", "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    assert "[0] melodia" in console.text and "Comando desconocido" in console.text     # sin extras de biblioteca
    assert "SILENCIADA" not in console.text


def test_load_rejects_bad_numbers_and_paths(qapp, world, store, processed):
    console = run(["2", "7", "/no/existe.wav", "quit", "quit"], world, store, **engine_deps(qapp))
    assert "Elige un número entre 1 y 1." in console.text and "No existe: /no/existe.wav" in console.text


def test_several_separations_ask_which_to_open(qapp, world, store, processed):
    from app.core.processors.separation.fake_separator import FrequencyBandSeparator as F

    class Other(F):
        def describe(self): return {**super().describe(), "model": "otro"}

    SeparationService(store).separate_song(processed, Other())
    console = run(["2", "1", "1", "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    assert "¿Qué separación de «melodia»?" in console.text and "demo-otro" in console.text


# ============================================================ reproductor (unidad)

def test_player_signals_are_disconnected_on_close_so_messages_are_not_repeated(qapp):
    engine, console = AudioEngine(), ScriptedConsole([])
    first = TerminalPlayer(engine, console)
    engine.error.emit("uno")
    assert console.count("ERROR: uno") == 1
    first.close()
    engine.error.emit("dos")
    assert console.count("ERROR: dos") == 0
    second = TerminalPlayer(engine, console)
    engine.error.emit("tres")
    assert console.count("ERROR: tres") == 1                                       # una sola vez, no dos
    second.close()


def test_player_reports_bad_usage_without_crashing(qapp):
    engine = AudioEngine()
    engine.add_track("0", "pista", np.zeros((4410, 2), np.int16))
    console = ScriptedConsole([])
    player = TerminalPlayer(engine, console)
    for line in ("vol", "vol x 5", "vol 9 5", "seek", "seek abc", "mute 4", "solo", "master", "", "   "):
        player.handle(line)
    assert console.count("Uso incorrecto") == 8
    player.close()


# ================================================================== rutas

def test_resolve_audio_paths(tmp_path):
    a, b = tmp_path / "a.wav", tmp_path / "b.mp3"
    a.write_bytes(b"x"); b.write_bytes(b"x")
    (tmp_path / "c.txt").write_text("x")
    paths, messages = resolve_audio_paths(str(a))
    assert paths == [a] and messages == []
    paths, _ = resolve_audio_paths(str(tmp_path))
    assert paths == [a, b]                                                          # solo audio, ordenado
    paths, _ = resolve_audio_paths(f'"{a}" "{b}"')
    assert paths == [a, b]
    paths, messages = resolve_audio_paths(str(tmp_path / "c.txt"))
    assert paths == [] and "Formato no soportado" in messages[0]
    assert resolve_audio_paths("/no/existe")[1] == ["No existe: /no/existe"]


def test_two_files_with_identical_audio_are_one_library_song(world, store, tmp_path):
    """La identidad es el CONTENIDO: dos archivos iguales con distinto nombre comparten resultados."""
    a, b = tmp_path / "a.wav", tmp_path / "copia de a.wav"
    write_wav(a, make_mix(1.0)); write_wav(b, make_mix(1.0))
    console = run(["1", "1", "1", f'"{a}" "{b}"', "exit"], world, store)
    assert len(store.list_songs()) == 1 and "Ya estaba separada con estos ajustes" in console.text
