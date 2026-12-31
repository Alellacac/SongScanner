<div align="center">

<img src="app/gui/resources/app_icon/app.png" width="120" alt="SongScanner icon">

# SongScanner

**Split a song into stems, turn them into MIDI and sheet music, and listen to each instrument on its own.**<br>
Everything runs on your computer: your songs never leave it.

[Español](README.md) · **English**

[![Version](https://img.shields.io/badge/version-1.0.0-5b8cff)](https://github.com/Alellacac/SongScanner/releases)
[![License](https://img.shields.io/badge/license-Apache_2.0-b79bff)](LICENSE)
![Platforms](https://img.shields.io/badge/Windows_·_Linux-1a1d2e)
![Python](https://img.shields.io/badge/Python-3.11-1a1d2e)

[Download](#installation) · [Models](#separation-models) · [Feedback](#feedback) · [Development](#development) · [Licenses](#licenses)

<img src=".github/images/reproductor.png" width="900" alt="SongScanner player with the drums as a piano roll, the bass as sheet music and the other tracks as waveforms">

<sub>The screenshots are in Spanish; the app is also available in English.</sub>

</div>

## What you can do

- **Separate** a song into vocals, drums, bass, piano, guitar and others, choosing between several AI models.
- **Chain separators** to pull more instruments out of what the previous one left.
- **Transcribe** each track to MIDI and see it as a piano roll or sheet music.
- **Listen** to the original track or to its notes synthesized with another instrument, and mute the ones you don't want.
- **Export** the MIDI, the piano rolls and your own mix.
- **Evaluate** which separator works best if you have the real tracks (SDR, SIR, SAR and museval).

It comes in Spanish and English, with a manual and an introductory video (in Spanish).

> [!NOTE]
> Separations, transcriptions and scores are automatic approximations and can contain mistakes.

## Installation

Download the latest version from [**Releases**](https://github.com/Alellacac/SongScanner/releases).

| System | File | How to install |
|---|---|---|
| **Windows** 10/11 (64-bit) | `SongScanner-Setup.exe` | Double-click and follow the wizard. No administrator rights needed. Requires the [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe). |
| **Linux** x86_64 (glibc 2.28 or later) | `SongScanner-instalador.zip` | Unzip and run `bash install.sh` |

The Windows installer is not signed, so SmartScreen may show a warning. To continue: **More info → Run anyway**.

No graphics card is needed, but on a CPU the larger models can take a while. You need Internet to install and to download
each model the first time you use it (it always asks first). After that it works offline.

## Separation models

| Model | Tracks | Download | Weights |
|---|---|---|---|
| [SCNet](https://github.com/starrytong/SCNet) | vocals, drums, bass, other | 42 MB | MIT |
| SCNet-large | vocals, drums, bass, other | 169 MB | MIT |
| [MVSep Mega 53](https://github.com/ZFTurbo/Music-Source-Separation-Training) | up to 53 instruments | 1.37 GB | MIT, according to its author |
| [Spleeter](https://github.com/deezer/spleeter) 4 stems | vocals, drums, bass, other | 146 MB | MIT |
| Spleeter 5 stems | the above plus piano | 183 MB | MIT |

Transcription uses [Basic Pitch](https://github.com/spotify/basic-pitch) and its own drum transcriber.

**Want to add another model?** Copy
[`example_separator.py`](app/core/processors/separation/example_separator.py) and fill in the template: it shows up across
the whole app without touching any other file.

## Feedback

Found a bug, or something confusing? [Open an issue](https://github.com/Alellacac/SongScanner/issues/new/choose), in English
or Spanish.

## Development

You need Python 3.11 and [FFmpeg](https://ffmpeg.org).

```bash
git clone https://github.com/Alellacac/SongScanner.git
cd SongScanner
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-dev.txt

python -m app.main                     # the desktop app
python -m app.cli                      # the terminal version
python -m pytest                       # the tests
```

## Licenses

SongScanner is free software under the [Apache 2.0](LICENSE) license. Third-party components keep their own: see
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) and [NOTICE](NOTICE).

Models are not bundled: they are downloaded from their official source when you use them. No songs are included either, and
each user is responsible for having the right to use theirs.

## Author

**Àlex Llamas Cáceres** · [@Alellacac](https://github.com/Alellacac)

Bachelor's thesis project in Computer Engineering, Barcelona School of Informatics (FIB), Universitat Politècnica de
Catalunya, 2026-2027.
