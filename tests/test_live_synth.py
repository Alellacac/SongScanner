from __future__ import annotations

import numpy as np
import pytest

from app.core.audio.mixer import Mixer
from app.core.models.note import NoteEvent
from app.core.synth.gm import GM_NAMES, find_programs, resolve_program
from app.core.synth.soundfont import find_soundfont

SR = 44100
SF2 = find_soundfont()


def fluid_ok():
    from app.core.synth.fluid import fluidsynth_available
    return fluidsynth_available()[0]


needs_fluid = pytest.mark.skipif(SF2 is None or not fluid_ok(), reason="Hace falta FluidSynth y un SoundFont .sf2")


def melody(count=20):
    return [NoteEvent(i * 0.5, i * 0.5 + 0.4, 60 + i % 7, 90) for i in range(count)]


# --- instrumentos General MIDI (sin FluidSynth)

def test_gm_has_128_names_and_resolution_by_number_or_name():
    assert len(GM_NAMES) == 128
    assert resolve_program("40") == 40 and resolve_program("violin") == 40
    assert resolve_program("Electric Bass (pick)") == 34
    assert find_programs("") == [] and find_programs("200") == []
    with pytest.raises(ValueError, match="No hay ningún instrumento"):
        resolve_program("kazoo")
    with pytest.raises(ValueError, match="varios"):
        resolve_program("guitar")


# --- fuente en vivo

@needs_fluid
def test_live_source_matches_the_offline_render_whatever_the_block_sizes():
    from app.core.synth.fluid import FluidSynthesizer
    from app.core.synth.live import LiveSynthSource
    notes = melody()
    live = LiveSynthSource(notes, SF2, 0, total_frames=SR * 11)
    rng = np.random.default_rng(1)
    blocks, pos = [], 0
    while pos < SR * 10:
        n = int(rng.integers(300, 9000))
        blocks.append(live[pos:pos + n])
        pos += n
    live_audio = np.concatenate(blocks)
    with FluidSynthesizer(SF2, gain=0.7) as synth:
        offline = synth.render(notes, 0, duration=11.0)[:len(live_audio)]
    # En Linux es idéntico bit a bit; en Windows FluidSynth puede variar algún LSB (redondeo a 16 bits), así que se
    # exige que el error sea despreciable (< -40 dB respecto a la señal), no igualdad exacta.
    rms = lambda x: float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))
    error, reference = rms(live_audio - offline), rms(offline)
    assert reference > 0.001, "el render offline está en silencio"
    assert error < 0.01 * reference, f"error {error:.2e} frente a señal {reference:.2e}"
    live.close()


@needs_fluid
def test_live_source_seek_in_the_middle_of_a_note_still_sounds():
    from app.core.synth.live import LiveSynthSource
    live = LiveSynthSource([NoteEvent(1.0, 5.0, 64, 100)], SF2, 0, total_frames=SR * 6)
    before = live[0:4410]
    live[4410:8820]
    after_jump = live[SR * 3:SR * 3 + 4410]
    assert np.abs(before).max() < 1e-3 and np.abs(after_jump).max() > 0.01       # antes: solo el ruido de redondeo (1 LSB)
    assert np.abs(live[SR * 5 + SR // 2:SR * 6]).max() < np.abs(after_jump).max()          # y se apaga al acabar la nota
    live.close()


@needs_fluid
def test_changing_the_program_changes_the_sound_immediately():
    from app.core.synth.live import LiveSynthSource
    live = LiveSynthSource([NoteEvent(0.0, 5.0, 64, 100)], SF2, 0, total_frames=SR * 6)
    first = live[0:SR // 2]
    live.set_program(40)
    second = live[SR // 2:SR]
    assert live.program == 40 and np.abs(second).max() > 0.01
    spec = lambda a: np.abs(np.fft.rfft(a[:, 0] * np.hanning(len(a))))
    a, b = spec(first), spec(second)
    assert np.corrcoef(a[:3000], b[:3000])[0, 1] < 0.95                      # espectro distinto = otro instrumento
    live.close()


@needs_fluid
def test_live_source_works_inside_the_mixer_and_is_released_on_remove():
    from app.core.synth.live import LiveSynthSource
    mixer = Mixer()
    mixer.add_track("base", "base", np.zeros((SR * 3, 2), dtype=np.float32))
    source = LiveSynthSource(melody(), SF2, 0, total_frames=SR * 3)
    mixer.add_track("bass_synth", "bajo", source)
    out = mixer.render(SR)
    assert out.shape == (SR, 2) and np.abs(out).max() > 0.01
    mixer.set_muted("bass_synth", True)
    mixer.render(SR // 2)                                                    # silenciada: no se lee
    mixer.set_muted("bass_synth", False)
    assert np.abs(mixer.render(SR // 2)).max() > 0.0                         # al volver, se reposiciona y suena
    mixer.seek(0)
    assert np.abs(mixer.render(SR // 2)).max() > 0.0
    mixer.remove_track("bass_synth")
    assert source._synth is None                                             # FluidSynth liberado


@needs_fluid
def test_live_source_rejects_missing_soundfont(tmp_path):
    from app.core.synth.fluid import SynthUnavailable
    from app.core.synth.live import LiveSynthSource
    with pytest.raises(SynthUnavailable):
        LiveSynthSource(melody(), tmp_path / "no.sf2", 0)


@needs_fluid
def test_add_live_tracks_and_change_program_through_the_engine_helpers(qapp, tmp_path):
    from app.core.audio.audio_engine import AudioEngine
    from app.core.audio.midi_io import notes_to_midi_bytes
    from app.services.synth_playback import add_live_synth_tracks, live_programs, set_live_program
    midi = {}
    for stem, base in (("bass", 40), ("piano", 60)):
        path = tmp_path / f"{stem}.mid"
        path.write_bytes(notes_to_midi_bytes(melody(10)))
        path.with_name(f"{stem}.notes.json").write_text(
            '{"notes": [' + ",".join(f"[{n.start},{n.end},{n.pitch + base - 60},{n.velocity}]" for n in melody(10)) + "]}",
            encoding="utf-8")
        midi[stem] = path
    engine = AudioEngine()
    engine.add_track("mix", "mix", np.zeros((SR * 6, 2), dtype=np.float32))
    added = add_live_synth_tracks(engine, midi, programs={"bass": 34}, soundfont=SF2)
    assert added == {"bass_synth": 34, "piano_synth": 0}
    assert all(t.muted for t in engine.tracks if t.id.endswith("_synth"))
    assert set_live_program(engine, "piano_synth", 40) and live_programs(engine)["piano_synth"] == 40
    assert not set_live_program(engine, "mix", 5)                            # una pista normal no es "en vivo"
    again = add_live_synth_tracks(engine, midi, soundfont=SF2)                # repetir reemplaza, no duplica
    assert len([t for t in engine.tracks if t.id == "bass_synth"]) == 1 and again["bass_synth"] == 33
    engine.clear()
