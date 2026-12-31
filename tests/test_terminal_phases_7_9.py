from __future__ import annotations

import re

import pytest

from test_synthesis import SF2, needs_fluid
from test_terminal_menu import engine_deps, melody_song, processed, run, world   # noqa: F401,F811  (fixtures de pytest)


def test_score_and_musicxml_commands(qapp, world, store, processed, tmp_path):
    out = tmp_path / "partitura"
    console = run(["2", "1", "score", "transcribe", "1", "score", "score bpm 100 tono Re menor", "score compas 9",
                   f"musicxml {out}", "musicxml", "quit", "quit", "quit"], world, store, **engine_deps(qapp))
    text = console.text
    assert "Esta canción aún no está transcrita" in text                        # score antes de transcribir
    assert re.search(r"\d/4 · \d+ BPM · .+ (mayor|menor)", text)
    assert "100 BPM · D menor" in text or "100 BPM · Re menor" in text
    assert "Valores fijados a mano: bpm, key" in text
    assert "Compases soportados" in text                                         # argumento inválido: se explica, no se rompe
    assert [p.suffix for p in out.iterdir()] == [".musicxml"]
    assert "Uso: musicxml <carpeta>" in text


@needs_fluid
def test_synth_command_adds_muted_tracks(qapp, world, store, processed):
    console = run(["2", "1", "transcribe", "1", f"synth sf {SF2}", "status", "quit", "quit", "quit"],
                  world, store, **engine_deps(qapp))
    text = console.text
    assert "Pistas en vivo (sin archivos" in text and "vocals_synth" in text
    assert "Sintetizando el MIDI con FluidSynth" not in text         # ya no hay renderizado a archivo


def test_synth_command_explains_missing_soundfont(qapp, world, store, processed, tmp_path):
    console = run(["2", "1", "transcribe", "1", f"synth sf {tmp_path / 'no.sf2'}", "synth bass=999", "quit", "quit", "quit"],
                  world, store, **engine_deps(qapp))
    assert "No existe el SoundFont" in console.text              # se comprueba antes de intentar sintetizar
    assert "Usa un número 0-127" in console.text                 # «bass=999» se rechaza al leer el comando


class _FakeEngine:
    """Lo mínimo del motor de audio que usa la síntesis en vivo (sin tarjeta de sonido)."""
    duration = 6.0

    def __init__(self):
        self.tracks, self.muted = [], {}

    def add_track(self, track_id, name, data):
        from types import SimpleNamespace
        self.tracks.append(SimpleNamespace(id=track_id, name=name, data=data, muted=False))

    def remove_track(self, track_id):
        self.tracks = [t for t in self.tracks if t.id != track_id]

    def set_muted(self, track_id, muted):
        next(t for t in self.tracks if t.id == track_id).muted = muted


@needs_fluid
def test_synth_and_live_never_write_audio_files(qapp, tmp_path, monkeypatch):
    """La síntesis es SIEMPRE en tiempo real: ni «synth» ni «live» crean WAV ni llaman al renderizado a archivo."""
    from terminal_helpers import ScriptedConsole
    from app.core.audio.midi_io import notes_to_midi_bytes
    from app.core.models.note import NoteEvent
    from app.services.synthesis_service import SynthesisService
    from app.terminal.menu import PlayerContext, TerminalApp

    def forbidden(*a, **k):
        raise AssertionError("se ha intentado sintetizar a archivo")
    monkeypatch.setattr(SynthesisService, "synthesize_song", forbidden)

    midi = {}
    for stem in ("vocals", "bass"):
        path = tmp_path / f"{stem}.mid"
        path.write_bytes(notes_to_midi_bytes([NoteEvent(i * 0.5, i * 0.5 + 0.4, 50 + i % 12, 90) for i in range(8)]))
        midi[stem] = path
    console = ScriptedConsole([])
    app = TerminalApp(console)
    app._engine = _FakeEngine()
    ctx = PlayerContext("Cancion", None, "id1", "scnet", midi=midi)
    before = {p for p in tmp_path.rglob("*") if p.is_file()}
    app._cmd_synth(ctx, ["bass=violin", "sf", str(SF2)])
    app._cmd_live(ctx, ["sf", str(SF2)])
    app._cmd_synth(ctx, ["force", "sf", str(SF2)])                    # «force» ya no hace nada
    assert {p for p in tmp_path.rglob("*") if p.is_file()} == before     # ningún archivo nuevo
    assert not list(tmp_path.rglob("*.wav"))
    assert [t.id for t in app._engine.tracks] == ["vocals_synth", "bass_synth"]
    assert all(getattr(t.data, "is_live_source", False) for t in app._engine.tracks)
    assert "Pistas en vivo (sin archivos" in console.text and "ERROR" not in console.text
    for t in app._engine.tracks:
        t.data.close()


def test_roll_command_saves_png(qapp, tmp_path):
    # Se prueba el comando directamente (sin abrir el reproductor, que necesita salida de audio).
    from terminal_helpers import ScriptedConsole
    from app.core.audio.midi_io import notes_to_midi_bytes
    from app.core.models.note import NoteEvent
    from app.terminal.menu import PlayerContext, TerminalApp

    midi_path = tmp_path / "vocals.mid"
    midi_path.write_bytes(notes_to_midi_bytes([NoteEvent(i * 0.5, i * 0.5 + 0.4, 60 + i % 12, 90) for i in range(30)]))
    console = ScriptedConsole([])
    app = TerminalApp(console)
    empty = PlayerContext("Mi canción", None, "id1", "scnet")
    ctx = PlayerContext("Mi: canción", None, "id1", "scnet", midi={"vocals": midi_path})
    out = tmp_path / "imagenes"

    app._cmd_roll(empty, [str(out)])
    app._cmd_roll(ctx, [])
    app._cmd_roll(ctx, [str(out)])

    text = console.text
    assert "Esta canción aún no está transcrita" in text and "Uso: roll <carpeta>" in text
    files = list(out.iterdir())
    assert len(files) == 1 and files[0].name == "Mi_ canción_piano_roll.png" and files[0].stat().st_size > 500


def test_wizard_instrument_step_for_mega53():
    from terminal_helpers import ScriptedConsole
    from app.terminal.catalog import CatalogItem
    from app.terminal.menu import ProcessSettings, TerminalApp

    def ask(*lines):
        console = ScriptedConsole(list(lines))
        s = ProcessSettings(separator=CatalogItem("mega53", "MVSep Mega 53", True, ""))
        TerminalApp(console)._step_instruments(s)
        return s, console

    s, console = ask("")                                       # Enter: por defecto
    assert s.instruments is None and "violin" in console.text and "(* = por defecto)" in console.text
    s, _ = ask("vocals, bass violin")                          # nombres con comas y espacios
    assert s.instruments == ["vocals", "bass", "violin"]
    s, console = ask("kazoo", "6, 1")                          # nombre inválido: avisa y vuelve a preguntar; luego números
    assert "desconocido" in console.text and len(s.instruments) == 2
    s, _ = ask("todos")
    assert len(s.instruments) == 53


def test_live_and_instr_commands(qapp, tmp_path):
    import numpy as np
    from terminal_helpers import ScriptedConsole
    from app.core.audio.audio_engine import AudioEngine
    from app.core.audio.midi_io import notes_to_midi_bytes
    from app.core.models.note import NoteEvent
    from app.core.synth.soundfont import find_soundfont
    from app.core.synth.fluid import fluidsynth_available
    from app.terminal.menu import PlayerContext, TerminalApp
    sf2 = find_soundfont()
    if sf2 is None or not fluidsynth_available()[0]:
        pytest.skip("Hace falta FluidSynth y un SoundFont")
    notes = [NoteEvent(i * 0.5, i * 0.5 + 0.4, 40 + i % 5, 90) for i in range(8)]
    path = tmp_path / "bass.mid"
    path.write_bytes(notes_to_midi_bytes(notes))
    path.with_name("bass.notes.json").write_text(
        '{"notes": [' + ",".join(f"[{n.start},{n.end},{n.pitch},{n.velocity}]" for n in notes) + "]}", encoding="utf-8")
    console = ScriptedConsole([])
    app = TerminalApp(console)
    app._engine = AudioEngine()
    app._engine.add_track("mix", "mix", np.zeros((44100 * 5, 2), dtype=np.float32))
    ctx = PlayerContext("t", None, "id", "scnet", midi={"bass": path})
    app._cmd_instr([])                                              # sin pistas en vivo
    app._cmd_live(ctx, ["bass=fretless", "sf", str(sf2)])
    app._cmd_instr([])
    app._cmd_instr(["bass", "violin"])
    app._cmd_instr(["bass", "guitar"])                              # ambiguo
    app._cmd_instr(["list", "flute"])
    app._cmd_live(ctx, ["bass=kazoo"])
    text = console.text
    assert "No hay pistas en vivo" in text and "bass_synth" in text and "35 Fretless Bass" in text
    assert "bass_synth: 40 Violin" in text and "varios" in text and "Flute" in text and "Pan Flute" in text and "No hay ningún instrumento" in text
    app._engine.clear()
