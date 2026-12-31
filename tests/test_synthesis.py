from __future__ import annotations

import json
import time

import numpy as np
import pytest

from app.core.audio.decoder import SAMPLE_RATE
from app.core.audio.midi_io import notes_to_midi_bytes
from app.core.models.note import NoteEvent
from app.core.models.stems import is_synth_track, stem_display_name, synth_track_id
from app.core.synth.fluid import (
    FluidSynthesizer, SynthesisCancelled, SynthUnavailable, fluidsynth_available, prevent_clipping, program_for,
)
from app.core.synth.soundfont import find_soundfont, soundfont_key
from app.services.synthesis_service import SynthesisService, parse_synth_args

SF2 = find_soundfont()
needs_fluid = pytest.mark.skipif(
    not fluidsynth_available()[0] or SF2 is None,
    reason="Hace falta FluidSynth (librería nativa + pyfluidsynth) y algún SoundFont .sf2")


def notes(n=8, step=0.5, start=0.5, pitch=60):
    return [NoteEvent(start + i * step, start + i * step + step * 0.8, pitch + i % 5, 90) for i in range(n)]


# ---------------------------------------------------------------- SoundFont


def test_explicit_soundfont_must_exist(tmp_path):
    sf = tmp_path / "mio.sf2"
    sf.write_bytes(b"x")
    assert find_soundfont(sf, env={}) == sf
    assert find_soundfont(tmp_path / "no.sf2", env={}) is None          # pedido y ausente: no se sustituye por otro
    assert find_soundfont(env={"SONGSCANNER_SOUNDFONT": str(sf)}) == sf


def test_search_dirs_prefer_known_good_soundfonts(tmp_path):
    (tmp_path / "zzz.sf2").write_bytes(b"x")
    (tmp_path / "GeneralUser GS.sf2").write_bytes(b"x")
    (tmp_path / "notas.txt").write_text("no")
    assert find_soundfont(env={}, search_dirs=[tmp_path / "no_existe", tmp_path]).name == "GeneralUser GS.sf2"
    assert find_soundfont(env={}, search_dirs=[tmp_path / "vacio"]) is None


def test_soundfont_key_depends_on_the_file(tmp_path):
    a, b = tmp_path / "a.sf2", tmp_path / "b.sf2"
    a.write_bytes(b"1234"); b.write_bytes(b"12345")
    assert soundfont_key(a) != soundfont_key(b)
    assert soundfont_key(a) == soundfont_key(a)


def test_program_table():
    assert program_for("bass") == 33 and program_for("desconocido") == 0
    assert program_for("bass", {"bass": 34}) == 34 and program_for("x", {"x": 300}) == 300 & 0x7F


def test_missing_soundfont_message_explains_what_to_do(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.synth.soundfont.SYSTEM_DIRS", ())
    monkeypatch.setattr("app.core.synth.soundfont.candidate_dirs", lambda extra=(): [tmp_path / "vacio"])
    monkeypatch.delenv("SONGSCANNER_SOUNDFONT", raising=False)
    monkeypatch.delenv("SOUNDFONT_PATH", raising=False)
    from app.config.settings import settings
    monkeypatch.setattr(settings, "SOUNDFONT_PATH", "")
    with pytest.raises(SynthUnavailable, match="SoundFont"):
        SynthesisService().resolve_soundfont()


def test_synth_track_names():
    assert synth_track_id("bass") == "bass_synth" and is_synth_track("bass_synth") and not is_synth_track("bass")
    assert stem_display_name("bass_synth") == "Bajo (sintetizado)"
    assert stem_display_name("bass") == "Bajo"


def test_prevent_clipping_only_lowers_when_needed():
    quiet = np.full((10, 2), 0.5, dtype=np.float32)
    assert prevent_clipping(quiet) == (quiet, 1.0) or prevent_clipping(quiet)[1] == 1.0
    loud = np.full((10, 2), 2.0, dtype=np.float32)
    out, gain = prevent_clipping(loud)
    assert float(np.abs(out).max()) <= 0.98 + 1e-6 and gain == pytest.approx(0.49)


def test_parse_synth_args():
    assert parse_synth_args([]) == {}
    assert parse_synth_args(["bass=34", "vocals=52", "force"]) == {"programs": {"bass": 34, "vocals": 52}, "force": True}
    assert parse_synth_args(["sf", "mi", "carpeta/a.sf2"]) == {"soundfont": "mi carpeta/a.sf2"}
    for bad in (["bass=200"], ["bass=x"], ["nada"]):
        with pytest.raises(ValueError):
            parse_synth_args(bad)


def test_missing_soundfont_file_is_a_clear_error(tmp_path):
    ok, _ = fluidsynth_available()
    if not ok:
        pytest.skip("sin FluidSynth")
    with pytest.raises(SynthUnavailable, match="No existe"):
        FluidSynthesizer(tmp_path / "no.sf2")


# ---------------------------------------------------------------- render real (FluidSynth)


@pytest.fixture(scope="module")
def synth():
    with FluidSynthesizer(SF2) as s:
        yield s


@needs_fluid
def test_render_length_and_signal(synth):
    audio = synth.render(notes())
    assert audio.dtype == np.float32 and audio.ndim == 2 and audio.shape[1] == 2
    last_end = 0.5 + 7 * 0.5 + 0.4
    assert audio.shape[0] == pytest.approx((last_end + 1.5) * SAMPLE_RATE, abs=SAMPLE_RATE * 0.6)
    assert 0.02 < float(np.abs(audio).max()) < 1.0


@needs_fluid
def test_no_notes_is_silence_and_duration_is_forced(synth):
    silent = synth.render([], duration=2.0)
    assert silent.shape == (2 * SAMPLE_RATE, 2) and float(np.abs(silent).max()) < 1e-3          # FluidSynth añade ruido de 1 LSB (dither)
    forced = synth.render(notes(), duration=6.0)
    assert forced.shape[0] == 6 * SAMPLE_RATE


@needs_fluid
def test_notes_sound_when_they_should(synth):
    audio = synth.render([NoteEvent(1.0, 1.5, 60, 100)], duration=3.0)
    mono = np.abs(audio).max(axis=1)
    onset = int(np.argmax(mono > 0.01))
    assert onset == pytest.approx(1.0 * SAMPLE_RATE, abs=0.03 * SAMPLE_RATE)       # empieza en su segundo, ±30 ms
    assert float(mono[: int(0.95 * SAMPLE_RATE)].max()) < 0.005                    # antes, silencio
    assert float(mono[-int(0.3 * SAMPLE_RATE):].max()) < 0.01                       # se apaga tras soltar la nota


@needs_fluid
@pytest.mark.parametrize("pitch,hz", [(57, 220.0), (69, 440.0), (81, 880.0)])
def test_the_synthesized_pitch_is_the_requested_one(synth, pitch, hz):
    audio = synth.render([NoteEvent(0.0, 1.5, pitch, 100)], program=0, duration=2.0)
    mono = audio[int(0.2 * SAMPLE_RATE):int(1.2 * SAMPLE_RATE)].mean(axis=1)
    spectrum = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
    freqs = np.fft.rfftfreq(len(mono), 1 / SAMPLE_RATE)
    low = freqs > hz * 0.8
    peak = freqs[low][np.argmax(spectrum[low])]                      # sin mirar por debajo (armónicos/ruido graves)
    assert peak == pytest.approx(hz, rel=0.02) or peak == pytest.approx(hz * 2, rel=0.02)


@needs_fluid
def test_instruments_sound_different_and_velocity_changes_level(synth):
    piano = synth.render(notes(), program=0)
    bass = synth.render(notes(), program=33)
    n = min(len(piano), len(bass))
    assert not np.allclose(piano[:n], bass[:n])
    soft = synth.render([NoteEvent(0, 1, 60, 30)], duration=2.0)
    hard = synth.render([NoteEvent(0, 1, 60, 120)], duration=2.0)
    assert float(np.abs(hard).max()) > float(np.abs(soft).max()) * 1.5


@needs_fluid
def test_render_is_repeatable_in_time_and_level_and_leaves_no_residue(synth):
    # La forma de onda exacta NO es idéntica entre renderizaciones (FluidSynth no reinicia la fase de sus LFO),
    # pero el momento y el nivel de cada nota sí lo son, y no queda sonido de la renderización anterior.
    def envelope(x, w=4410):
        # energía (RMS) por ventana de 0,1 s; el pico de muestra varía con la fase del chorus/reverb de FluidSynth
        x = x[: len(x) // w * w].astype(np.float64).reshape(-1, w, 2)
        return np.sqrt((x ** 2).mean(axis=(1, 2)))

    a = synth.render(notes(), duration=5.0)
    b = synth.render(notes(), duration=5.0)
    ea, eb = envelope(a), envelope(b)
    assert np.abs(ea - eb).max() < 0.2 * ea.max() + 0.002, f"diferencia máxima {np.abs(ea - eb).max():.4f} (pico {ea.max():.4f})"
    synth.render(notes(), duration=5.0)
    after_silence = synth.render([], duration=1.0)
    assert float(np.abs(after_silence).max()) < 1e-3


@needs_fluid
def test_progress_and_cancel(synth):
    seen = []
    synth.render(notes(), progress=seen.append)
    assert seen == sorted(seen) and seen[-1] == 1.0
    with pytest.raises(SynthesisCancelled):
        synth.render(notes(), is_cancelled=lambda: True)


@needs_fluid
def test_a_closed_synth_refuses_to_render():
    s = FluidSynthesizer(SF2)
    s.close()
    s.close()                                                    # cerrar dos veces no falla
    with pytest.raises(RuntimeError):
        s.render(notes())


@needs_fluid
def test_overlapping_and_out_of_range_notes_do_not_break(synth):
    weird = [NoteEvent(0, 5, 60, 80), NoteEvent(0, 5, 60, 80), NoteEvent(1, 1, 200, 500), NoteEvent(100, 101, 60, 80)]
    audio = synth.render(weird, duration=4.0)
    assert audio.shape[0] == 4 * SAMPLE_RATE and np.isfinite(audio).all()


# ---------------------------------------------------------------- servicio


def _midi(tmp_path, stems=("bass", "vocals")):
    out = {}
    for stem in stems:
        n = notes()
        (tmp_path / f"{stem}.mid").write_bytes(notes_to_midi_bytes(n))
        (tmp_path / f"{stem}.notes.json").write_text(json.dumps({"notes": [x.to_list() for x in n]}))
        out[stem] = tmp_path / f"{stem}.mid"
    return out


@needs_fluid
def test_service_writes_wavs_reuses_them_and_reacts_to_changes(tmp_path):
    midi = _midi(tmp_path)
    service = SynthesisService()
    progress = []
    first = service.synthesize_song(midi, soundfont=SF2, progress=lambda f, m: progress.append(f))
    assert not first.from_cache and set(first.stems) == {"bass", "vocals"}
    assert all(p.is_file() and p.stat().st_size > 1000 for p in first.stems.values())
    assert first.programs == {"bass": 33, "vocals": 54}
    assert progress[-1] == 1.0 and progress == sorted(progress)

    again = service.synthesize_song(midi, soundfont=SF2)
    assert again.from_cache and again.stems == first.stems

    changed = service.synthesize_song(midi, soundfont=SF2, programs={"bass": 34}, stems=["bass"])
    assert not changed.from_cache and changed.stems["bass"].name == "bass-p34.wav"
    assert first.stems["bass"].is_file()                          # la anterior no se pisa

    stamp = first.stems["vocals"].stat().st_mtime_ns
    time.sleep(0.01)
    forced = service.synthesize_song(midi, soundfont=SF2, force=True, stems=["vocals"])
    assert not forced.from_cache and forced.stems["vocals"].stat().st_mtime_ns > stamp


@needs_fluid
def test_service_cancel_leaves_no_partial_files(tmp_path):
    midi = _midi(tmp_path)
    with pytest.raises(SynthesisCancelled):
        SynthesisService().synthesize_song(midi, soundfont=SF2, is_cancelled=lambda: True)
    leftovers = [p for p in tmp_path.rglob("*.wav")]
    assert leftovers == []


@needs_fluid
def test_stems_without_notes_are_skipped(tmp_path):
    midi = _midi(tmp_path, ("bass",))
    (tmp_path / "other.mid").write_bytes(notes_to_midi_bytes([]))
    (tmp_path / "other.notes.json").write_text(json.dumps({"notes": []}))
    midi["other"] = tmp_path / "other.mid"
    report = SynthesisService().synthesize_song(midi, soundfont=SF2)
    assert list(report.stems) == ["bass"]
    with pytest.raises(ValueError, match="ninguna nota"):
        SynthesisService().synthesize_song({"other": midi["other"]}, soundfont=SF2)


def test_service_validates_its_input(tmp_path):
    with pytest.raises(ValueError):
        SynthesisService().synthesize_song({})
    with pytest.raises(ValueError):
        SynthesisService().synthesize_song(_midi(tmp_path), stems=["drums"])


# ---------------------------------------------------------------- reproductor y controlador (Qt)


@needs_fluid
def test_synth_tracks_are_added_muted_and_trimmed(qapp, tmp_path):
    from app.core.audio.audio_engine import AudioEngine
    from app.services.synth_playback import add_synth_tracks
    engine = AudioEngine()
    engine.add_track("mix", "Mezcla", np.zeros((SAMPLE_RATE * 4, 2), dtype=np.int16))
    report = SynthesisService().synthesize_song(_midi(tmp_path), soundfont=SF2)
    ids = add_synth_tracks(engine, report)
    assert ids == ["bass_synth", "vocals_synth"]
    by_id = {t.id: t for t in engine.tracks}
    assert by_id["bass_synth"].muted and by_id["bass_synth"].name == "Bajo (sintetizado)"
    assert engine.duration == pytest.approx(4.0)                # la cola de la síntesis no alarga la canción
    add_synth_tracks(engine, report, muted=False)               # repetir sustituye, no duplica
    assert [t.id for t in engine.tracks].count("bass_synth") == 1 and not {t.id: t for t in engine.tracks}["bass_synth"].muted
    engine.close()


@needs_fluid
def test_controller_runs_in_the_background(qapp, tmp_path):
    from app.services.synthesis_controller import SynthesisController
    controller = SynthesisController()
    results, errors = [], []
    controller.finished.connect(results.append)
    controller.failed.connect(errors.append)
    midi = _midi(tmp_path, ("bass",))               # una vez: reescribirlo mientras el hilo lo lee fallaba a veces
    assert controller.start(midi, soundfont=SF2)
    assert not controller.start(midi, soundfont=SF2)                            # un trabajo a la vez
    deadline = time.monotonic() + 30
    while not (results or errors) and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert results and not errors and set(results[0].stems) == {"bass"}


def test_controller_reports_a_missing_soundfont(qapp, tmp_path):
    from app.services.synthesis_controller import SynthesisController
    controller = SynthesisController()
    errors = []
    controller.failed.connect(errors.append)
    controller.start(_midi(tmp_path, ("bass",)), soundfont=tmp_path / "no.sf2")
    deadline = time.monotonic() + 10
    while not errors and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert errors and "SoundFont" in errors[0]
