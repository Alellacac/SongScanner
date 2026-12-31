from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtGui import QImage

from app.core.audio.midi_io import notes_to_midi_bytes
from app.core.models.note import NoteEvent
from app.core.music.analysis import analyze
from app.gui.widgets.score_render import build_pieces, key_alterations, render_score_image, spell, split_duration
from app.services import analysis_images
from app.services.score_service import ScoreService


def melody(count=40, base=60, step=0.5):
    return [NoteEvent(i * step, i * step + step * 0.9, base + (i * 5) % 12, 90) for i in range(count)]


@pytest.fixture
def midi(tmp_path):
    folder = tmp_path / "trans"
    folder.mkdir()
    paths = {}
    for stem, notes in {"vocals": melody(), "bass": melody(30, 38, 1.0)}.items():
        path = folder / f"{stem}.mid"
        path.write_bytes(notes_to_midi_bytes(notes))
        path.with_name(f"{stem}.notes.json").write_text(
            '{"notes": [' + ",".join(f"[{n.start},{n.end},{n.pitch},{n.velocity}]" for n in notes) + "]}", encoding="utf-8")
        paths[stem] = path
    return paths


# --- piezas de notación (puro, sin dibujar)

def test_split_duration_never_crosses_the_bar_and_adds_up():
    parts = split_duration(3.0, 3.25, 4)
    assert sum(d for _, d, _ in parts) == pytest.approx(3.25)
    assert all(int(s // 4) == int((s + d - 1e-6) // 4) for s, d, _ in parts)
    assert [t for _, _, t in parts] == [True] * (len(parts) - 1) + [False]


def test_build_pieces_fills_gaps_with_rests():
    pieces = build_pieces([(2.0, 1.0, [60], 80)], 4)
    assert [(p.beat, p.duration, bool(p.pitches)) for p in pieces] == [(0.0, 2.0, False), (2.0, 1.0, True)]


def test_spelling_and_key_signature():
    assert spell(60, False)[:2] == (28, 0)                 # Do4
    assert spell(61, False)[1] == 1 and spell(61, True)[1] == -1       # Do# / Reb
    assert key_alterations(2) == {3: 1, 0: 1}               # Re mayor: fa# y do#
    assert key_alterations(-1) == {6: -1}                   # Fa mayor: si bemol


# --- imágenes

def test_score_image_is_valid_and_grows_with_length(qapp):
    an = analyze({"vocals": melody()}, bpm=120)
    short = render_score_image(melody(8), an, stem="vocals", title="t")
    long_ = render_score_image(melody(120), an, stem="vocals", title="t")
    assert not short.isNull() and long_.height() > short.height()


def test_score_image_without_notes_raises(qapp):
    an = analyze({"vocals": melody()}, bpm=120)
    with pytest.raises(ValueError):
        render_score_image([], an, stem="vocals")


def test_score_image_with_wide_chords_and_ledger_lines(qapp):
    notes = [NoteEvent(i * 0.5, i * 0.5 + 0.4, p, 90) for i in range(12) for p in (28, 55, 100)]
    an = analyze({"piano": notes}, bpm=120)
    assert not render_score_image(notes, an, stem="piano").isNull()


def test_write_images_creates_all_files(qapp, midi):
    service = ScoreService()
    analysis, notes, cached = service.analyze_song(midi, images=True, title="Mi canción")
    folder = midi["vocals"].parent
    names = analysis_images.expected_files(["vocals", "bass"])
    assert sorted(names) == sorted(p.name for p in folder.glob("*.jpg"))
    for name in names:
        image = QImage(str(folder / name))
        assert not image.isNull() and image.width() > 100
    assert not cached


def test_images_are_not_redrawn_when_complete_and_are_redone_when_missing(qapp, midi):
    service = ScoreService()
    service.analyze_song(midi, images=True, title="t")
    folder = midi["vocals"].parent
    marker = folder / "piano_roll.jpg"
    stamp = marker.stat().st_mtime_ns
    service.analyze_song(midi, images=True, title="t")                  # análisis en caché y imágenes completas
    assert marker.stat().st_mtime_ns == stamp
    (folder / "partitura_bass.jpg").unlink()
    service.analyze_song(midi, images=True, title="t")
    assert (folder / "partitura_bass.jpg").is_file()


def test_changed_analysis_redraws_images(qapp, midi):
    service = ScoreService()
    service.analyze_song(midi, images=True, title="t")
    folder = midi["vocals"].parent
    before = (folder / "partitura_vocals.jpg").stat().st_mtime_ns
    service.analyze_song(midi, bpm=90, images=True, title="t")          # valores fijados a mano: análisis nuevo
    assert (folder / "partitura_vocals.jpg").stat().st_mtime_ns != before


def test_a_failing_image_does_not_stop_the_others(qapp, midi, monkeypatch):
    import app.gui.widgets.score_render as sr
    monkeypatch.setattr(sr, "render_score_image", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("fallo")))
    ScoreService().analyze_song(midi, images=True, title="t")
    folder = midi["vocals"].parent
    assert (folder / "piano_roll.jpg").is_file() and (folder / "piano_roll_bass.jpg").is_file()
    assert not list(folder.glob("partitura_*.jpg"))


def test_analysis_without_images_flag_writes_none(qapp, midi):
    ScoreService().analyze_song(midi)
    assert not list(midi["vocals"].parent.glob("*.jpg"))


def test_build_writes_images_by_default(qapp, midi):
    pytest.importorskip("music21")
    ScoreService().build(midi, "Título")
    assert (midi["vocals"].parent / "piano_roll.jpg").is_file()


def test_terminal_helper_reports_images(qapp, midi):
    from terminal_helpers import ScriptedConsole
    from app.terminal.jobs import write_analysis_images
    console = ScriptedConsole([])
    write_analysis_images(console, midi, "Mi canción")
    assert "imágenes en" in console.text
    assert (midi["vocals"].parent / "partitura_vocals.jpg").is_file()
    quiet = ScriptedConsole([])
    write_analysis_images(quiet, {}, "x")
    assert quiet.text == ""
