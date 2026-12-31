# Licencias de terceros

SongScanner se distribuye bajo la **Apache License 2.0** (archivos `LICENSE` y `NOTICE`).
Aquí están los componentes de otras personas que usa o incluye, con su licencia y lo que se hace para cumplirla.
Este archivo va siempre junto al programa y se puede leer desde **Opciones → Acerca de**.

Los textos completos de las licencias están en la carpeta `licenses/`. En la versión compilada, además,
`licenses/python/` contiene el archivo de licencia original de **cada paquete de Python incluido**, con un
índice (`licenses/python/INDEX.md`) que se genera automáticamente en cada compilación.

---

## 1. Código de terceros adaptado dentro de SongScanner

| Archivo de SongScanner | Origen | Copyright | Licencia |
|---|---|---|---|
| `app/core/processors/separation/mega53_separator.py` | [ZFTurbo/Music-Source-Separation-Training](https://github.com/ZFTurbo/Music-Source-Separation-Training) | © 2024 Roman Solovyev (ZFTurbo) | MIT · `licenses/MIT-ZFTurbo.txt` |
| `app/core/processors/separation/mega53_separator.py` | [lucidrains/BS-RoFormer](https://github.com/lucidrains/BS-RoFormer) | © 2023 Phil Wang | MIT · `licenses/MIT-lucidrains-BS-RoFormer.txt` |
| `app/core/processors/separation/scnet_separator.py` | [starrytong/SCNet](https://github.com/starrytong/SCNet), en la versión de ZFTurbo | © 2024 starrytong · © 2024 Roman Solovyev (ZFTurbo) | MIT · `licenses/MIT-SCNet-starrytong.txt`, `licenses/MIT-ZFTurbo.txt` |
| `app/core/processors/separation/spleeter_separator.py` | [deezer/spleeter](https://github.com/deezer/spleeter) | © 2019-present, Deezer SA. | MIT · `licenses/MIT-Deezer-Spleeter.txt` |

---

## 2. Interfaz: iconos, fuentes y tema

| Componente | Dónde | Licencia | Aviso |
|---|---|---|---|
| Iconos [Lucide](https://lucide.dev) (algunos derivan de Feather) | `app/gui/resources/icons/*.svg` (compilados dentro del programa) | ISC (+ MIT de Feather) | `licenses/ISC-Lucide.txt` |
| [qt-material](https://github.com/UN-GCPDS/qt-material) 2.17 (Dunderlab) | tema Material de toda la interfaz | BSD-2-Clause | `licenses/BSD-2-Clause-qt-material.txt` |
| Fuente Roboto (Google), incluida en qt-material | fuente por defecto | Apache-2.0 | `licenses/Apache-2.0.txt` |
| Iconos Material Design, incluidos en qt-material | flechas y casillas del tema | Apache-2.0 | `licenses/Apache-2.0.txt` |
| Icono de la aplicación, fondo animado, manual, preguntas frecuentes y vídeo explicativo | `app/gui/resources/` | Propios (Apache-2.0, como el resto de SongScanner) | — |

---

## 3. Qt for Python (PySide6) y Qt — LGPL-3.0

SongScanner usa **Qt 6.9 / PySide6 6.9.3** (© The Qt Company Ltd. y otros colaboradores) bajo la
**GNU Lesser General Public License v3** (`licenses/LGPL-3.0.txt`, que remite a `licenses/GPL-3.0.txt`).
Se cumple así:

- **Bibliotecas sustituibles.** El programa se distribuye como carpeta (PyInstaller `--onedir`), nunca como un único
  `.exe`: las bibliotecas de Qt y PySide6 son archivos sueltos dentro de `_internal/` (`Qt6*.dll` / `libQt6*.so*`,
  `PySide6/`, `shiboken6/`) y puedes cambiarlas por otra versión compatible. SongScanner no modifica Qt.
- **Código fuente** de las versiones usadas:
  - Qt 6.9: <https://download.qt.io/official_releases/qt/6.9/> · <https://code.qt.io/>
  - PySide6 / Shiboken6 6.9.3: <https://download.qt.io/official_releases/QtForPython/> · <https://code.qt.io/cgit/pyside/pyside-setup.git/>
- **Módulos usados:** QtCore, QtGui, QtWidgets, QtSvg, QtMultimedia, QtMultimediaWidgets, QtPdf.
  **No se usan ni se incluyen** los módulos de Qt que solo existen con licencia GPL o comercial
  (Qt Charts, Qt Data Visualization, Qt Graphs, Qt Virtual Keyboard, Qt Quick 3D…). La compilación lo comprueba.
- **Componentes de terceros dentro de Qt.** Las bibliotecas de Qt llevan dentro otros proyectos (FreeType, HarfBuzz,
  libpng, libjpeg, zlib, PCRE2, double-conversion, md4c, …), cada uno con su licencia permisiva. La lista completa y
  sus textos están en la documentación oficial: <https://doc.qt.io/qt-6/licenses-used-in-qt.html>.
  Avisos que piden aparecer en la documentación:
  - *Portions of this software are copyright © The FreeType Project (www.freetype.org). All rights reserved.*
    (`licenses/FTL-FreeType.txt`)
  - *This software is based in part on the work of the Independent JPEG Group.*

### FFmpeg dentro de Qt Multimedia — LGPL-2.1+

Qt Multimedia (reproducir audio y el vídeo explicativo) usa las bibliotecas de **FFmpeg 7.1** que vienen con PySide6
(`avcodec`, `avformat`, `avutil`, `swresample`, `swscale`), compiladas por Qt en su configuración **LGPL**
(sin `--enable-gpl` ni `--enable-nonfree`). Licencia: `licenses/LGPL-2.1.txt`. Son archivos sueltos y sustituibles en
`_internal/PySide6/` (Windows) o `_internal/PySide6/Qt/lib/` (Linux). Código fuente: <https://ffmpeg.org/download.html#releases>.

---

## 4. Bibliotecas de Python incluidas en el programa

PyInstaller copia estas bibliotecas dentro de `_internal/`. El texto completo de cada licencia, tal y como lo publica
cada paquete, está en `licenses/python/`. Las de copyleft débil (LGPL) son archivos sueltos y sustituibles.

### Copyleft débil (LGPL)

| Componente | Para qué | Licencia | Código fuente |
|---|---|---|---|
| libsndfile (dentro de `soundfile`) | leer y escribir WAV/FLAC | LGPL-2.1+ | <https://github.com/libsndfile/libsndfile> |
| libsoxr (dentro de `soxr`, lo usa librosa) | cambiar la frecuencia de muestreo | LGPL-2.1+ | <https://github.com/dofuuz/python-soxr> · <https://sourceforge.net/projects/soxr/> |
| pyFluidSynth | sintetizar el MIDI | LGPL-2.1+ (sus metadatos dicen MIT; se trata como LGPL por prudencia) | <https://github.com/nwhitehead/pyfluidsynth> |

### Permisivas

| Componente | Para qué | Licencia |
|---|---|---|
| Basic Pitch (Spotify), con su modelo `nmp.onnx` | transcribir audio a MIDI | Apache-2.0 · su NOTICE en `licenses/NOTICE-basic-pitch.txt` |
| ONNX Runtime (Microsoft) | ejecutar el modelo de Basic Pitch | MIT (incluye avisos de terceros en su `ThirdPartyNotices.txt`) |
| PyTorch (versión CPU) | Mega 53, Spleeter | BSD-3-Clause (incluye avisos de terceros en su `NOTICE`) |
| NumPy, SciPy | cálculo | BSD-3-Clause (los binarios incluyen OpenBLAS — BSD-3 — y runtime de GCC con excepción) |
| scikit-learn, joblib, threadpoolctl | utilidades numéricas | BSD-3-Clause |
| librosa, resampy, audioread | análisis de audio | ISC · ISC · MIT |
| numba, llvmlite | acelerar librosa | BSD-2-Clause (llvmlite incluye LLVM: Apache-2.0 con excepción LLVM) |
| soundfile (enlace Python), soxr (enlace Python) | audio | BSD-3-Clause · LGPL-2.1+ |
| mir_eval, pretty_midi, mido | métricas, MIDI | MIT |
| music21 (sin su corpus de obras) | partituras | BSD-3-Clause |
| museval, musdb, pandas, simplejson | métrica SDR museval | MIT · MIT · BSD-3-Clause · MIT/AFL-2.1 |
| pooch, lazy_loader, platformdirs, packaging, decorator, msgpack | dependencias de librosa | BSD-3 · BSD-3 · MIT · Apache-2.0/BSD-2 · BSD-2 · Apache-2.0 |
| python-dotenv | leer el `.env` | BSD-3-Clause |
| certifi, tqdm (dependencias de PyTorch y de las descargas) | certificados, barras de progreso | MPL-2.0 · MPL-2.0 y MIT. La MPL es *copyleft* por archivo: se incluyen sin modificar, con su licencia, y su código fuente está en <https://pypi.org/project/certifi/> y <https://pypi.org/project/tqdm/> |
| Jinja2, MarkupSafe | plantillas de qt-material | BSD-3-Clause |
| setuptools (`pkg_resources`) | lo pide resampy | MIT |

La lista exacta de esta compilación (con versiones) es `licenses/python/INDEX.md`.

### Python y el ejecutable

| Componente | Licencia | Aviso |
|---|---|---|
| Intérprete de Python 3.11 y su biblioteca estándar (incluye OpenSSL, libffi, zlib, bzip2, xz, expat, SQLite…) | PSF-2.0 (+ licencias de sus componentes, en el mismo archivo) | `licenses/python/Python-LICENSE.txt` (o `licenses/PSF-2.0.txt`) |
| Cargador de PyInstaller (dentro del ejecutable) | GPL-2.0 **con excepción**: permite distribuir el ejecutable con cualquier licencia | `licenses/python/pyinstaller/` |
| Microsoft Visual C++ Runtime (solo Windows: `vcruntime140.dll`, `msvcp140.dll`) | Redistribuible según los términos de Microsoft Visual Studio | — |

---

## 5. Programas externos incluidos en `vendor/`

| Componente | Licencia | Notas |
|---|---|---|
| FFmpeg — compilación **LGPL** de [BtbN](https://github.com/BtbN/FFmpeg-Builds) | LGPL-2.1+ | Se ejecuta como programa aparte. Licencia y origen en `vendor/ffmpeg/LICENSE.txt` y `vendor/ffmpeg/SOURCE.txt`. Código fuente: <https://ffmpeg.org/download.html#releases>. La compilación rechaza un FFmpeg GPL o nonfree. |

### Instaladores (`SongScanner-Setup.exe`, `install.bat`, `install.ps1`, `install.sh`)

Los instaladores son código propio (Apache-2.0). Lo que usan de terceros:

| Componente | Licencia | Notas |
|---|---|---|
| **NSIS** — el programa instalador dentro de `SongScanner-Setup.exe` | zlib/libpng | `licenses/Zlib-NSIS.txt`. Se comprime con zlib (también zlib/libpng), no con LZMA (CPL-1.0). Permisiva y compatible con Apache-2.0. |
| **uv** (Astral) — descarga Python y las dependencias durante la instalación | MIT o Apache-2.0 | Se descarga de sus releases oficiales a una carpeta temporal dentro de la de instalación y se borra al terminar: no queda en SongScanner. |
| Python 3.11 (python-build-standalone, lo descarga uv) | PSF-2.0 | El mismo intérprete del apartado 4. |

No se instalan matplotlib ni scikit-learn (`installer/install-excludes.txt`). Al terminar, `slim.py` borra lo que
SongScanner no usa, igual que la build de PyInstaller: QtWebEngine, los módulos de Qt solo GPL o comerciales (Charts,
Data Visualization, Graphs, Quick 3D…), las herramientas de desarrollo de Qt, el SoundFont `TimGM6mb.sf2` de
pretty_midi (GPL-2.0) y Tcl/Tk del intérprete. De FFmpeg solo se instala `ffmpeg` (ffprobe no se usa).

---

## 6. Lo que NO se incluye: se descarga al usarlo (siempre preguntando antes)

SongScanner no redistribuye estos archivos. La aplicación los descarga en tu equipo, desde su origen oficial, la
primera vez que hacen falta, y quedan sujetos a sus propios términos.

| Componente | Origen | Términos |
|---|---|---|
| Pesos de **MVSep Mega 53** | ZFTurbo, release v1.0.21 | MIT según su autor ([issue #245](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/245)). El autor avisa de que no todo el audio de entrenamiento es de licencia abierta. |
| Pesos de **SCNet** y **SCNet-large** | Releases v.1.0.6 y v1.0.9 de ZFTurbo/Music-Source-Separation-Training (los checkpoints originales de starrytong) | MIT, confirmado por su autor: «the released SCNet and SCNet-large pretrained weights are distributed under the MIT License … You are welcome to redistribute the original checkpoints … with appropriate attribution» ([starrytong/SCNet#35](https://github.com/starrytong/SCNet/issues/35)). Entrenados con MUSDB18-HQ (dataset de uso educativo). |
| Pesos de **Spleeter** 4 y 5 pistas | Deezer, release v1.4.0 | MIT: «Spleeter source code and pre-trained models are available on github and distributed under a MIT license» ([artículo JOSS](https://joss.theoj.org/papers/10.21105/joss.02154.pdf)) |
| **FluidSynth** 2.4.8 (biblioteca nativa, solo Windows) | Releases oficiales de FluidSynth | LGPL-2.1+. Se guarda en archivos sueltos junto a un archivo con su licencia y su código fuente. En Linux la instala el sistema. |
| SoundFont **GeneralUser GS** | [S. Christian Collins](https://www.schristiancollins.com/generaluser) | Licencia propia: uso libre, también comercial, y en software. Texto: <https://github.com/mrbumpy409/GeneralUser-GS/blob/main/documentation/LICENSE.txt> |

---

## 7. Lo que se ha dejado fuera a propósito

| Componente | Motivo |
|---|---|
| SoundFont TimGM6mb (dentro de pretty_midi) | GPL-2: la compilación lo excluye y comprueba que no se ha colado. |
| Corpus de music21 | Obras con licencias diversas (algunas no comerciales) y 60 MB que no se usan. |
| Qt Charts y otros módulos de Qt solo GPL | Los gráficos de SongScanner se dibujan con código propio. |
| TensorFlow | No hace falta (Spleeter se ejecuta con PyTorch y Basic Pitch con ONNX Runtime). Si está instalado al compilar y entra, es Apache-2.0 y su licencia aparece en `licenses/python/`. |

---

## 8. Canciones y datasets

SongScanner **no incluye canciones** para procesar. El vídeo de introducción usa de ejemplo «A Thousand Years», de
Josh Woodward (<https://www.joshwoodward.com>), con licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
en el vídeo suena separada en pistas. Procesa los archivos que aporta el usuario, que es responsable de tener derecho
a usarlos. Los datasets de evaluación (MUSDB18, Slakh2100…) tampoco se incluyen: cada usuario los descarga aceptando
sus condiciones. Las separaciones, transcripciones y partituras son aproximaciones automáticas.

---

*Esto no es asesoramiento legal. Revisado en noviembre de 2026.*
