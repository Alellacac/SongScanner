# Versiones fijadas de SongScanner

El instalador **no usa nada «latest»**: cada componente tiene una versión exacta, así que dos instalaciones hechas en días
distintos quedan idénticas. FFmpeg va dentro del instalador porque BtbN borra las compilaciones antiguas.

## Componentes

| Componente | Versión fijada | Dónde se fija | Versiones compatibles |
|---|---|---|---|
| uv (instala Python y paquetes) | **0.13.8** | `installer/install.ps1` y `install.sh` (`UvVersion` / `UV_VERSION`) | El lock se ha resuelto con 0.13.8; para cambiarlo hay que regenerar el lock |
| Python | **3.11.18** | `install.ps1` y `install.sh` (`PyVersion` / `PY_VERSION`) | Solo **3.11.x**: es para lo que está resuelto y probado el lock (Basic Pitch 0.4.0 con numpy 1.26.4 no se ha probado en 3.12) |
| Paquetes de Python (74, contando los transitivos) | ver abajo | `requirements.lock` | Los del lock. `make_installer.py` rechaza el instalador si se instalaría algún paquete que no está en el lock o con otra versión |
| PyTorch | **2.15.0 CPU** (`2.15.0+cpu`) | `requirements.lock` + `--torch-backend cpu` | Solo builds CPU; las CUDA (`+cu…`) se rechazan |
| FFmpeg | **rama n9.1**, compilación LGPL estática de BtbN. La compilación exacta y su SHA-256 quedan en `installer/ffmpeg.lock.json` | `scripts/fetch_ffmpeg.py` (`FFMPEG_BRANCH`) | La app solo decodifica audio a PCM (`-i … -vn -f f32le/s16le -ar -ac`), así que valen las ramas actuales de BtbN (**9.1 y 8.1**) y en general cualquier FFmpeg ≥ 4. Tiene que ser **LGPL**: GPL o nonfree se rechazan |

**FFmpeg ya no se descarga al instalar: va dentro del instalador** (`SongScanner/installer/ffmpeg/<sistema>/`).
El `.exe` solo lleva el de Windows (~59 MB en total) y el zip lleva los dos.

## Cómo se mantiene

- **Primera vez y cada vez que quieras otro FFmpeg:** `python scripts/fetch_ffmpeg.py`. Descarga la rama fijada,
  deja `ffmpeg.exe`, `ffmpeg` y `LICENSE.txt` en `vendor/ffmpeg/` y escribe `installer/ffmpeg.lock.json`. Después
  haz **commit del `.json`** y **guarda una copia de `vendor/ffmpeg/`** (no va a git), porque BtbN recompila a diario
  y a los pocos días ya no podrás volver a descargar ese mismo binario.
- **Si ya tienes un FFmpeg bueno en `vendor/ffmpeg/`:** `python scripts/fetch_ffmpeg.py --from-vendor` lo fija sin descargar nada.
- **`python scripts/make_installer.py`** no crea el instalador si `vendor/ffmpeg/` no coincide con el `.json` (también
  con `--no-check`). Sin `--no-check`, además comprueba que el lock está completo y coincide en Windows y Linux.
- **Actualizar paquetes:** solo a propósito. El comando está en la cabecera de `requirements.lock`.
- **Requisitos del sistema** (no se descargan): Windows 10/11 x64 con Visual C++ Redistributable 2015-2022, o Linux
  x86_64. El instalador lo comprueba y avisa.

## Paquetes de Python

Directos (17): `basic-pitch==0.4.0`, `librosa==0.11.0`, `mido==1.3.3`, `museval==0.4.1`, `music21==10.5.0`, `numpy==1.26.4`, `onnxruntime==1.32.0`, `pretty-midi==0.2.11.post0`, `pyfluidsynth==1.4.0`, `pyside6==6.9.3`, `python-dotenv==1.2.4`, `qt-material==2.17`, `resampy==0.4.2`, `scipy==1.17.1`, `setuptools==80.10.2`, `soundfile==0.14.0`, `torch==2.15.0`

Transitivos (56): `attrs==26.1.0`, `audioread==3.1.0`, `certifi==2026.11.20`, `cffi==2.1.1`, `chardet==7.7.0`, `charset-normalizer==3.5.3`, `cloudpickle==3.1.3`, `colorama==0.4.6 (solo Windows)`, `decorator==5.3.2`, `ffmpeg-python==0.2.0`, `filelock==4.3.2`, `flatbuffers==25.12.19`, `fsspec==2026.9.0`, `future==1.0.0`, `idna==3.20`, `importlib-resources==7.1.0`, `jinja2==3.1.6`, `joblib==1.6.0`, `jsonpickle==4.1.4`, `jsonschema==4.26.0`, `jsonschema-specifications==2025.9.1`, `lazy-loader==0.6`, `llvmlite==0.50.0`, `markupsafe==3.0.4`, `mir-eval==0.8.2`, `more-itertools==11.2.1`, `mpmath==1.3.0`, `msgpack==1.2.4`, `musdb==0.4.3`, `networkx==3.6.1`, `numba==0.68.1`, `packaging==26.4`, `pandas==3.0.6`, `platformdirs==4.14.9`, `pooch==1.9.0`, `protobuf==7.36.2`, `pyaml==26.7.0`, `pycparser==3.12`, `pyside6-addons==6.9.3`, `pyside6-essentials==6.9.3`, `python-dateutil==4.0.0`, `pyyaml==6.0.4`, `referencing==0.37.0`, `requests==2.34.2`, `rpds-py==2026.9.1`, `shiboken6==6.9.3`, `simplejson==4.3.0`, `six==1.17.0`, `soxr==1.2.0`, `stempeg==0.2.6`, `sympy==1.14.0`, `tqdm==4.70.1`, `typing-extensions==4.16.0`, `tzdata==2026.6`, `urllib3==2.8.0`, `webcolors==25.10.0`
