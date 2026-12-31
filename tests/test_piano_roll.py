from __future__ import annotations

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from app.core.audio.midi_io import notes_to_midi_bytes
from app.core.models.note import NoteEvent
from app.core.music.analysis import analyze
from app.gui.widgets.piano_roll import KEYBOARD_WIDTH, RULER_HEIGHT, PianoRollWidget


def make_notes(count=400, step=0.25):
    return [NoteEvent(i * step, i * step + step * 0.9, 48 + (i * 7) % 30, 40 + i % 80) for i in range(count)]


@pytest.fixture
def roll(qapp):
    w = PianoRollWidget()
    w.resize(800, 400)
    w.set_notes({"vocals": make_notes(), "bass": [NoteEvent(0, 50, 36, 90)]})
    w.show()
    yield w
    w.close()


def test_geometry_round_trips(roll):
    c = roll.canvas
    for t in (0.0, 1.5, 7.25):
        assert c.x_to_time(c.time_to_x(t)) == pytest.approx(t)
    for pitch in (c.low, 60, c.high):
        y = c.pitch_to_y(pitch) + c.row_height / 2
        assert c.y_to_pitch(y) == pitch
    assert c.pitch_to_y(c.high) == RULER_HEIGHT                    # el tono más agudo está arriba


def test_pitch_range_fits_the_notes_and_is_at_least_two_octaves(roll):
    assert roll.canvas.low <= 36 - 2 + 0 and roll.canvas.high >= 77
    small = PianoRollWidget()
    small.set_notes({"x": [NoteEvent(0, 1, 60, 80)]})
    assert small.canvas.high - small.canvas.low >= 24


def test_visible_notes_uses_the_time_window_and_catches_long_notes(roll):
    c = roll.canvas
    inside = c.visible_notes("vocals", 10.0, 12.0)
    assert inside and all(n.end >= 10.0 and n.start <= 12.0 for n in inside)
    assert len(inside) < 20
    long_note = c.visible_notes("bass", 30.0, 31.0)               # empieza mucho antes de la ventana
    assert [n.pitch for n in long_note] == [36]
    assert c.visible_notes("nada", 0, 10) == []


def test_it_renders_something(roll):
    roll.set_position(2.0)
    image = roll.canvas.grab().toImage()
    colors = {image.pixelColor(x, y).name() for x in range(KEYBOARD_WIDTH + 5, 700, 7) for y in range(RULER_HEIGHT + 5, 380, 5)}
    assert len(colors) > 3                                         # fondo + filas + notas, no una pantalla vacía


def test_hidden_stem_is_not_drawn(roll):
    roll.canvas.hidden.add("vocals")
    roll.set_stem_hidden("bass", True)
    image = roll.canvas.grab().toImage()
    colors = {image.pixelColor(x, y).name() for x in range(KEYBOARD_WIDTH + 5, 700, 3) for y in range(RULER_HEIGHT + 5, 380, 3)}
    assert "#ff7043" not in colors and "#42a5f5" not in colors


def test_follow_keeps_the_playhead_at_a_fixed_place(roll):
    from app.gui.widgets.piano_roll import FOLLOW_AT
    c = roll.canvas
    for t in (1.0, 60.0):
        roll.set_position(t)                                       # siempre al mismo % del ancho (alineado entre paneles)
        assert c.view_start == pytest.approx(t - FOLLOW_AT * c.visible_seconds)
    roll.set_follow(False)
    before = c.view_start
    roll.set_position(90.0)
    assert c.view_start == before                                  # sin seguir, la vista queda quieta


def test_scrollbar_and_view_stay_in_sync(roll):
    roll.set_follow(False)
    roll.scrollbar.setValue(20_000)
    assert roll.canvas.view_start == pytest.approx(20.0)
    roll.canvas.set_view_start(5.0)
    assert roll.scrollbar.value() == 5000


def test_zoom_keeps_the_anchor_in_place_and_is_clamped(roll):
    c = roll.canvas
    c.set_view_start(10.0)
    anchor = 12.0
    x_before = c.time_to_x(anchor)
    c.set_zoom(160.0, anchor)
    assert c.time_to_x(anchor) == pytest.approx(x_before, abs=1.0)
    c.set_zoom(1e9)
    assert c.px_per_second == 600.0
    c.set_zoom(0.001)
    assert c.px_per_second == 8.0


def test_click_requests_a_seek_but_the_keyboard_strip_does_not(roll):
    got = []
    roll.seek_requested.connect(got.append)
    c = roll.canvas
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=QPoint(KEYBOARD_WIDTH + 100, 100))
    assert got and got[0] == pytest.approx(c.x_to_time(KEYBOARD_WIDTH + 100), abs=0.02)
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=QPoint(10, 100))
    assert len(got) == 1


def test_only_one_stem_can_be_drawn(roll):
    roll.set_only_stem("bass")
    image = roll.canvas.grab().toImage()
    pixels = [image.pixelColor(x, y) for x in range(KEYBOARD_WIDTH + 5, 700, 3) for y in range(RULER_HEIGHT + 5, 380, 3)]
    assert any(c.blue() > c.red() + 60 for c in pixels)                     # hay azul (bajo, con transparencia por la velocidad)
    assert not any(c.red() > c.blue() + 80 and c.green() < 160 for c in pixels)   # y nada de naranja (voz)
    roll.set_only_stem(None)


def test_grid_with_analysis_and_clear(roll):
    roll.set_analysis(analyze({"vocals": make_notes()}))
    roll.canvas.grab()                                             # dibuja con compases sin lanzar
    roll.clear()
    assert not roll.has_notes() and roll.stems == []
    roll.canvas.grab()


def test_empty_roll_paints_and_does_not_crash(qapp):
    w = PianoRollWidget()
    w.resize(300, 200)
    w.show()
    w.set_position(5.0)
    w.canvas.grab()
    w.close()


# ---------------------------------------------------------------- integración con la ventana

def test_save_image_renders_whole_song_without_playhead(qapp, roll, tmp_path):
    from PySide6.QtGui import QImage
    roll.set_duration(100.0)
    roll.set_position(30.0)
    path = roll.save_image(tmp_path / "sub" / "roll.png")
    image = QImage(str(path))
    assert path.is_file() and not image.isNull()
    assert image.width() > 1000 and image.height() > RULER_HEIGHT
    assert image.width() <= 16000
    for x in range(image.width()):                  # el cabezal (rojo) no debe aparecer
        c = image.pixelColor(x, image.height() // 2)
        assert not (c.red() > 240 and c.green() < 100 and c.blue() < 100)


def test_save_image_caps_width_for_long_songs(qapp, tmp_path):
    from app.gui.widgets.piano_roll import render_roll_image
    image = render_roll_image({"vocals": make_notes(40)}, None, 7200.0, max_width=4000)
    assert image.width() <= 4000


def test_save_image_with_no_notes_does_not_crash(qapp, tmp_path):
    w = PianoRollWidget()
    assert w.save_image(tmp_path / "vacio.png").is_file()


def test_save_image_respects_only_and_hidden(qapp, tmp_path):
    from app.gui.widgets.piano_roll import render_roll_image
    notes = {"vocals": make_notes(40), "bass": make_notes(40)}
    all_img = render_roll_image(notes, None, 10.0)
    none_img = render_roll_image(notes, None, 10.0, hidden={"vocals", "bass"})
    assert all_img != none_img
