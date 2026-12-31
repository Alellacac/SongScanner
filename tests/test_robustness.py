"""Fallos que encontraron las pruebas de estrés (tests/test_stress.py), fijados aquí para que no vuelvan."""
import os

import numpy as np

from app.core.storage.atomic import read_json_object
from app.core.storage.stem_store import StemStore
from app.core.utils.filenames import safe_filename


def test_read_json_object_never_raises(tmp_path):
    cases = {"roto": b"{ roto", "binario": os.urandom(64), "lista": b"[1, 2]", "vacio": b"", "ok": b'{"a": 1}'}
    for name, data in cases.items():
        (tmp_path / name).write_bytes(data)
    assert [read_json_object(tmp_path / n) for n in cases] == [None, None, None, None, {"a": 1}]
    assert read_json_object(tmp_path / "no_existe") is None


def test_library_with_damaged_json_files_still_lists_and_loads(tmp_path):
    store = StemStore(tmp_path / "lib")
    for i in range(4):
        store.write_song_meta(f"s{i}", f"Canción {i}", tmp_path / "x.wav", 1.0)
        store.save(f"s{i}", "demo", {"bass": np.zeros((100, 2), np.float32)}, {"separator": "demo"})
    root = tmp_path / "lib"
    (root / "s0" / "song.json").write_bytes(os.urandom(32))                       # no es UTF-8
    (root / "s1" / "song.json").write_text('["no", "es", "un", "objeto"]')
    (root / "s2" / "song.json").write_text('{"title": 7, "duration": "mucho", "source_path": 3}')
    (root / "s3" / "stems" / "demo" / StemStore.INFO_FILE).write_text('{"stems": "bass"}')  # tipo equivocado
    songs = {s.song_id: s for s in store.list_songs()}
    assert set(songs) == {"s0", "s1", "s2"}                                         # s3 queda como dañada
    assert songs["s0"].title == "s0" and songs["s2"].title == "7" and songs["s2"].duration is None
    assert store.load("s3", "demo") is None


def test_damaged_transcription_info_is_ignored(tmp_path):
    from app.core.storage.transcription_store import TranscriptionStore
    store = TranscriptionStore(tmp_path)
    folder = store.transcription_dir("s0", "demo", "basic")
    folder.mkdir(parents=True)
    for content in (os.urandom(16), b"[1]", b'{"stems": {"bass": "muchas"}}', b'{"stems": 3}'):
        (folder / "info.json").write_bytes(content)
        assert store.load("s0", "demo", "basic") is None


def test_safe_filenames_avoid_windows_reserved_names():
    assert safe_filename("CON") == "_CON" and safe_filename("aux.remix") == "_aux.remix"
    assert safe_filename("Concierto") == "Concierto" and safe_filename("con\nsalto\t") == "con_salto_"
    assert safe_filename("a" * 300) == "a" * 80 and safe_filename(" . ") == "cancion"


def test_terminal_paths_typed_by_the_user_never_crash(tmp_path):
    from app.terminal.menu import is_dir, is_file, resolve_audio_paths, user_path
    for text in ("a" * 5000, "~nadie_que_exista_jamas", "con\x00nulo", "a" * 300 + "/b"):
        path = user_path(text)
        assert not is_dir(path) and not is_file(path)
        paths, messages = resolve_audio_paths(text)
        assert paths == []
