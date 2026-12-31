<div align="center">

<img src="app/gui/resources/app_icon/app.png" width="120" alt="Icono de SongScanner">

# SongScanner

**Separa cualquier canción en pistas, conviértela en MIDI y partitura, y escucha cada instrumento por separado.**<br>
Todo en tu ordenador: tus canciones no salen de él.

**Español** · [English](README.en.md)

[![Versión](https://img.shields.io/badge/versión-1.0.0-5b8cff)](https://github.com/Alellacac/SongScanner/releases)
[![Licencia](https://img.shields.io/badge/licencia-Apache_2.0-b79bff)](LICENSE)
![Plataformas](https://img.shields.io/badge/Windows_·_Linux-1a1d2e)
![Python](https://img.shields.io/badge/Python-3.11-1a1d2e)

[Descargar](#instalación) · [Cómo funciona](#cómo-funciona) · [Modelos](#modelos-de-separación) · [Desarrollo](#desarrollo) · [Licencias](#licencias)

<img src=".github/images/reproductor.png" width="900" alt="Reproductor de SongScanner con la batería en piano roll, el bajo en partitura y el resto de pistas en ondas">

</div>

## Qué puedes hacer

- **Separar** una canción en voz, batería, bajo, piano, guitarra y otros, con varios modelos de IA a elegir.
- **Encadenar separadores** para sacar más instrumentos de lo que deja el anterior.
- **Transcribir** cada pista a MIDI y verla como *piano roll* o como partitura.
- **Escuchar** la pista original o sus notas sintetizadas con otro instrumento, y silenciar las que no quieras.
- **Exportar** el MIDI, los *piano rolls* y tu propia mezcla.
- **Evaluar** qué separador funciona mejor si tienes las pistas reales (SDR, SIR, SAR y museval).

Está en español e inglés, e incluye un manual y un vídeo de introducción.

> [!NOTE]
> Las separaciones, transcripciones y partituras son aproximaciones automáticas: pueden contener errores.

## Instalación

Descarga la última versión desde [**Releases**](https://github.com/Alellacac/SongScanner/releases).

| Sistema | Archivo | Cómo se instala |
|---|---|---|
| **Windows** 10/11 (64 bits) | `SongScanner-Setup.exe` | Doble clic y sigue el asistente. No necesita administrador. Requiere [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe). |
| **Linux** x86_64 (glibc 2.28 o posterior) | `SongScanner-instalador.zip` | Descomprime y ejecuta `bash install.sh` |

El instalador de Windows no está firmado, así que puede salir el aviso de SmartScreen. Para continuar: **Más información →
Ejecutar de todas formas**.

No hace falta tarjeta gráfica. Hace falta Internet para instalar y, la primera vez que usas un modelo, para descargarlo
(siempre se te pregunta antes). Después funciona sin conexión.

## Cómo funciona

<div align="center">
<img src=".github/images/demo.gif" width="800" alt="Sintetizar el bajo con otro instrumento y duplicar la pista">
</div>

| 1 · Procesar | 2 · Aprender |
|---|---|
| <img src=".github/images/procesar.png" alt="Elegir el separador y las pistas"> | <img src=".github/images/inicio.png" alt="Manual incluido en la aplicación"> |
| Elige la canción, el separador y las pistas que quieres. | Si es la primera vez, el manual te guía paso a paso. |

1. **Procesar**: elige una canción y un separador, y marca si quieres transcribirla.
2. **Biblioteca**: aquí se guardan todas tus canciones procesadas.
3. **Reproductor**: escucha, mira las notas y exporta lo que necesites.

## Modelos de separación

| Modelo | Pistas | Descarga | Pesos |
|---|---|---|---|
| [SCNet](https://github.com/starrytong/SCNet) | voz, batería, bajo, otros | 42 MB | MIT |
| SCNet-large | voz, batería, bajo, otros | 169 MB | MIT |
| [MVSep Mega 53](https://github.com/ZFTurbo/Music-Source-Separation-Training) | hasta 53 instrumentos | 1,37 GB | MIT, según su autor |
| [Spleeter](https://github.com/deezer/spleeter) 4 pistas | voz, batería, bajo, otros | 146 MB | MIT |
| Spleeter 5 pistas | las anteriores y piano | 183 MB | MIT |

La transcripción usa [Basic Pitch](https://github.com/spotify/basic-pitch) y un transcriptor propio para la batería.

**¿Quieres añadir otro modelo?** Copia
[`example_separator.py`](app/core/processors/separation/example_separator.py) y rellena la plantilla: aparece solo en toda
la aplicación, sin tocar ningún otro archivo.

## Opiniones y errores

¿Algo falla o no se entiende? [Cuéntamelo aquí](https://github.com/Alellacac/SongScanner/issues/new/choose).

## Desarrollo

Hace falta Python 3.11 y [FFmpeg](https://ffmpeg.org).

```bash
git clone https://github.com/Alellacac/SongScanner.git
cd SongScanner
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-dev.txt

python -m app.main                     # la aplicación
python -m app.cli                      # la versión de terminal
python -m pytest                       # los tests
```

| Carpeta | Contenido |
|---|---|
| `app/core` | audio, separación, transcripción, partituras, síntesis y métricas |
| `app/services` | casos de uso: une el núcleo con la interfaz |
| `app/gui` · `app/terminal` | la aplicación con ventanas y la de terminal |
| `installer` · `scripts` | instaladores y compilación |

Para crear los instaladores: `python scripts/fetch_ffmpeg.py` y después `python scripts/make_installer.py`. Las versiones
exactas de todo están en [VERSIONES.md](VERSIONES.md).

## Licencias

SongScanner es software libre con licencia [Apache 2.0](LICENSE). Los componentes de otras personas conservan la suya: están
todos en [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) y [NOTICE](NOTICE).

Los modelos no se incluyen: se descargan de su web oficial cuando los usas. La aplicación tampoco incluye canciones para
procesar, y cada usuario es responsable de tener derecho a usar las suyas.

## Autor

**Àlex Llamas Cáceres** · [@Alellacac](https://github.com/Alellacac)

Trabajo de Fin de Grado en Ingeniería Informática, especialidad de Computación.
Facultat d'Informàtica de Barcelona (FIB), Universitat Politècnica de Catalunya, 2026-2027.
