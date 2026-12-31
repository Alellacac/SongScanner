"""Todas las versiones del instalador están fijadas: nada de «latest» (ver VERSIONES.md)."""
from __future__ import annotations

import hashlib
import importlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

make_installer = importlib.import_module("make_installer")
third_party = importlib.import_module("third_party")


def _names(path: Path) -> set[str]:
    names = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].split(";", 1)[0].strip()
        match = re.match(r"([A-Za-z0-9._-]+)", line)
        if match and not line.startswith("-"):
            names.add(third_party.normalize(match.group(1)))
    return names


def test_lock_pins_every_line_exactly():
    lines = [l.split("#", 1)[0].strip() for l in (ROOT / "requirements.lock").read_text(encoding="utf-8").splitlines()]
    lines = [l for l in lines if l]
    assert lines and all(re.fullmatch(r"[A-Za-z0-9._-]+==[^\s;]+( ; .+)?", l) for l in lines), lines


def test_lock_covers_every_direct_dependency_and_torch():
    pins = make_installer.read_lock()
    missing = (_names(ROOT / "requirements.txt") | {"torch"}) - set(pins)
    assert not missing, f"faltan en requirements.lock: {sorted(missing)}"
    assert not any(n.startswith("nvidia") or n == "triton" for n in pins), "el lock es de PyTorch CPU"


def test_installers_have_no_latest_and_use_the_lock():
    ps1 = (ROOT / "installer" / "install.ps1").read_text(encoding="utf-8-sig")
    sh = (ROOT / "installer" / "install.sh").read_text(encoding="utf-8")
    for text in (ps1, sh):
        assert "releases/download/latest" not in text and "/releases/latest" not in text
        assert "requirements.lock" in text
    py_ps1 = re.search(r"\$PyVersion\s*=\s*'(\d+\.\d+\.\d+)'", ps1).group(1)
    py_sh = re.search(r'PY_VERSION="(\d+\.\d+\.\d+)"', sh).group(1)
    uv_ps1 = re.search(r"\$UvVersion\s*=\s*'([\d.]+)'", ps1).group(1)
    uv_sh = re.search(r'UV_VERSION="([\d.]+)"', sh).group(1)
    assert py_ps1 == py_sh and uv_ps1 == uv_sh


def test_check_ffmpeg_accepts_only_the_pinned_binaries(monkeypatch, tmp_path):
    vendor = tmp_path / "vendor" / "ffmpeg"
    vendor.mkdir(parents=True)
    files = {"ffmpeg.exe": b"MZ windows", "ffmpeg": b"\x7fELF linux", "LICENSE.txt": b"LGPL"}
    for name, data in files.items():
        (vendor / name).write_bytes(data)
    digest = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    lock = tmp_path / "ffmpeg.lock.json"
    lock.write_text(json.dumps({
        "version": "n9.1-prueba",
        "license": {"file": "LICENSE.txt", "sha256": digest["LICENSE.txt"]},
        "binaries": {"windows": {"file": "ffmpeg.exe", "sha256": digest["ffmpeg.exe"]},
                     "linux": {"file": "ffmpeg", "sha256": digest["ffmpeg"]}},
    }), encoding="utf-8")
    monkeypatch.setattr(make_installer, "FFMPEG_VENDOR", vendor)
    monkeypatch.setattr(make_installer, "FFMPEG_LOCK", lock)
    assert make_installer.check_ffmpeg() == []
    names = [name for _, name in make_installer.ffmpeg_entries()]
    assert "SongScanner/installer/ffmpeg/windows/ffmpeg.exe" in names
    assert "SongScanner/installer/ffmpeg/linux/ffmpeg" in names

    (vendor / "ffmpeg.exe").write_bytes(b"MZ otra compilacion")             # BtbN la ha recompilado
    assert any("no es el FFmpeg fijado" in p for p in make_installer.check_ffmpeg())
    (vendor / "ffmpeg").unlink()
    assert any("falta vendor/ffmpeg/ffmpeg" in p for p in make_installer.check_ffmpeg())
    monkeypatch.setattr(make_installer, "FFMPEG_LOCK", tmp_path / "no-existe.json")
    assert any("fetch_ffmpeg.py" in p for p in make_installer.check_ffmpeg())
