"""Descarga de FluidSynth (Windows) y del SoundFont: comprobaciones de integridad y flujo del comando synth."""
import hashlib
import io
import os
import zipfile

import pytest

from app.core.synth import provision
from test_terminal_menu import engine_deps, melody_song, processed, run, world   # noqa: F401,F811


class Resp:
    def __init__(self, data):
        self._b, self.headers = io.BytesIO(data), {"Content-Length": str(len(data))}

    def read(self, n):
        return self._b.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(provision.settings, "DATA_DIR", tmp_path / "datos")
    return tmp_path / "datos"


def test_soundfont_download_verifies_size_and_hash(monkeypatch):
    good = b"RIFF" + b"x" * 96
    monkeypatch.setattr(provision, "SOUNDFONT_BYTES", len(good))
    monkeypatch.setattr(provision, "SOUNDFONT_SHA256", hashlib.sha256(good).hexdigest())
    path = provision.download_soundfont(opener=lambda url: Resp(good))
    assert path.read_bytes() == good and path.parent == provision.soundfont_dir()
    assert not list(provision.soundfont_dir().glob("*.part"))


def test_corrupt_soundfont_is_discarded(monkeypatch):
    good = b"RIFF" + b"x" * 96
    monkeypatch.setattr(provision, "SOUNDFONT_BYTES", len(good))
    monkeypatch.setattr(provision, "SOUNDFONT_SHA256", hashlib.sha256(good).hexdigest())
    with pytest.raises(provision.ProvisionError):
        provision.download_soundfont(opener=lambda url: Resp(b"RIFF" + b"y" * 96))     # mismo tamaño, otro contenido
    with pytest.raises(provision.ProvisionError):
        provision.download_soundfont(opener=lambda url: Resp(b"corto"))
    assert not list(provision.soundfont_dir().glob("*"))                               # ni el destino ni el .part


def make_zip(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def fake_release(monkeypatch, entries):
    data = make_zip(entries)
    monkeypatch.setattr(provision, "FLUIDSYNTH_BYTES", len(data))
    monkeypatch.setattr(provision, "FLUIDSYNTH_SHA256", hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(provision.sys, "platform", "win32")
    return data


def test_fluidsynth_extracts_only_the_dlls_without_paths(monkeypatch):
    data = fake_release(monkeypatch, {
        "bin/libfluidsynth-3.dll": b"dll", "bin/libglib-2.0-0.dll": b"g", "bin/fluidsynth.exe": b"exe",
        "bin/x.pdb": b"pdb", "include/fluidsynth.h": b"h", "../evil.dll": b"mal", "bin/sub/otra.dll": b"no"})
    monkeypatch.setattr(provision, "register_local_fluidsynth", lambda: True)
    bin_dir = provision.download_fluidsynth(opener=lambda url: Resp(data))
    assert sorted(p.name for p in bin_dir.iterdir()) == ["libfluidsynth-3.dll", "libglib-2.0-0.dll"]
    assert not (provision.fluidsynth_dir().parent / "evil.dll").exists()
    assert "LGPL" in (provision.fluidsynth_dir() / "LICENCIA.txt").read_text(encoding="utf-8")
    assert not (provision.fluidsynth_dir() / "fluidsynth.zip").exists()


def test_fluidsynth_zip_without_the_library_is_rejected(monkeypatch):
    data = fake_release(monkeypatch, {"bin/otra.dll": b"x"})
    with pytest.raises(provision.ProvisionError):
        provision.download_fluidsynth(opener=lambda url: Resp(data))


def test_fluidsynth_is_not_downloaded_outside_windows(monkeypatch):
    monkeypatch.setattr(provision.sys, "platform", "linux")
    with pytest.raises(provision.ProvisionError, match="apt"):
        provision.download_fluidsynth()


def test_register_adds_the_folder_to_path(monkeypatch):
    bin_dir = provision.fluidsynth_bin_dir()
    bin_dir.mkdir(parents=True)
    (bin_dir / provision.LIBRARY_DLL).write_bytes(b"x")
    monkeypatch.setenv("PATH", "/usr/bin")
    assert provision.register_local_fluidsynth()
    assert os.environ["PATH"].split(os.pathsep)[0] == str(bin_dir)
    provision.register_local_fluidsynth()
    assert os.environ["PATH"].split(os.pathsep).count(str(bin_dir)) == 1


def test_register_does_nothing_without_the_download():
    assert provision.register_local_fluidsynth() is False


# ------------------------------------------------------------------ flujo del comando synth

def test_synth_offers_to_download_missing_fluidsynth_and_soundfont(qapp, world, store, processed, monkeypatch):
    state = {"lib": False, "sf": False, "calls": []}
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: True)

    def get_lib(progress):
        state["lib"] = True
        state["calls"].append("lib")

    def get_sf(progress):
        state["sf"] = True
        state["calls"].append("sf")

    console = run(["2", "1", "transcribe", "1", "synth", "s", "s", "quit", "quit", "quit"], world, store,
                  fluidsynth_available=lambda: (state["lib"], "falta"),
                  download_fluidsynth=get_lib, download_soundfont=get_sf,
                  find_soundfont=lambda explicit=None: "x.sf2" if state["sf"] else None,
                  **engine_deps(qapp))
    assert state["calls"] == ["lib", "sf"]
    assert "FluidSynth lista." in console.text and "SoundFont listo." in console.text
    assert "LGPL-2.1" in console.text and "GeneralUser GS" in console.text


def test_synth_stops_when_the_user_declines(qapp, world, store, processed, monkeypatch):
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: True)
    called = []
    console = run(["2", "1", "transcribe", "1", "synth", "n", "quit", "quit", "quit"], world, store,
                  fluidsynth_available=lambda: (False, "falta"), download_fluidsynth=lambda p: called.append(1),
                  **engine_deps(qapp))
    assert not called and "Sintetizando" not in console.text


def test_synth_reports_a_failed_download(qapp, world, store, processed, monkeypatch):
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: True)

    def fail(progress):
        raise provision.ProvisionError("sin conexión")

    console = run(["2", "1", "transcribe", "1", "synth", "s", "quit", "quit", "quit"], world, store,
                  fluidsynth_available=lambda: (False, "falta"), download_fluidsynth=fail, **engine_deps(qapp))
    assert "ERROR: sin conexión" in console.text and "Sintetizando" not in console.text


def test_on_linux_it_only_explains_how_to_install(qapp, world, store, processed, monkeypatch):
    monkeypatch.setattr(provision, "can_download_fluidsynth", lambda: False)
    console = run(["2", "1", "transcribe", "1", "synth", "quit", "quit", "quit"], world, store,
                  fluidsynth_available=lambda: (False, "En Linux: sudo apt install libfluidsynth3"), **engine_deps(qapp))
    assert "sudo apt install libfluidsynth3" in console.text and "¿Descargarla ahora?" not in console.text
