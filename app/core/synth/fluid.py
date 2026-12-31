from __future__ import annotations

# Fase 9: MIDI -> audio con FluidSynth, SIN tarjeta de sonido y sin tiempo real: se "renderiza" a un
# array. Así es determinista, rápido (más que el tiempo real) y funciona igual en un servidor o en tests.
# pyfluidsynth (MIT) es solo el enlace; la librería nativa FluidSynth (LGPL-2.1) la instala el sistema:
#     Linux:   sudo apt install libfluidsynth3
#     Windows: DLLs de FluidSynth en el PATH (ver Fase9_Sintesis.md)

import logging
from pathlib import Path
from typing import Callable, Iterable, Optional

import numpy as np

from app.core.audio.decoder import SAMPLE_RATE
from app.core.models.drums import nearest_kit
from app.core.models.note import NoteEvent

log = logging.getLogger(__name__)

# Instrumento General MIDI (programa 0-127) por stem
STEM_PROGRAMS = {
    "vocals": 54,      # Synth Voice
    "bass": 33,        # Electric Bass (finger)
    "guitar": 25,      # Acoustic Guitar (steel)
    "piano": 0,        # Acoustic Grand Piano
    "other": 48,       # String Ensemble
    # Cabezas extra de MVSep Mega 53 -> instrumento General MIDI parecido (las de percusión sin altura, un tom melódico)
    "accordion": 21, "acoustic-guitar": 25, "back-vocal": 53, "banjo": 105, "bassoon": 70, "bells": 14,
    "bowed_strings": 48, "brass": 61, "cello": 42, "clarinet": 71, "congas": 117, "digital-piano": 4, "dobro": 25,
    "double-bass": 32, "electric-guitar": 27, "flute": 73, "french-horn": 60, "glockenspiel": 9, "harmonica": 22,
    "harp": 46, "harpsichord": 6, "hh": 117, "keys": 4, "kick": 117, "lead-vocal": 54, "mandolin": 25, "marimba": 12,
    "oboe": 68, "organ": 19, "percussion": 117, "saxophone": 65, "sitar": 104, "snare": 117, "strings": 48,
    "synth": 80, "tambourine": 117, "timpani": 47, "toms": 117, "triangle": 112, "trombone": 57, "trumpet": 56,
    "tuba": 58, "ukulele": 24, "viola": 41, "violin": 40, "vocal": 54, "wind": 73, "wind-chimes": 98, "woodwind": 73,
}
DEFAULT_PROGRAM = 0
DRUM_CHANNEL = 9                 # canal 10 de MIDI: el de percusión; sus notas son piezas (36 bombo, 38 caja...)
DRUM_BANK = 128                  # banco de percusión de los SoundFont General MIDI; el "programa" es el kit
TAIL_SECONDS = 1.5               # tiempo extra al final para que se apague la última nota (release)
PEAK_LIMIT = 0.98
CHUNK_FRAMES = SAMPLE_RATE // 2  # se renderiza en trozos para poder cancelar y dar progreso


class SynthUnavailable(RuntimeError):
    # Falta pyfluidsynth, la librería nativa o el SoundFont; el mensaje explica cómo arreglarlo.
    pass


class SynthesisCancelled(Exception):
    # El usuario canceló la síntesis.
    pass


def _import_fluidsynth():
    from app.core.synth.provision import register_local_fluidsynth
    register_local_fluidsynth()                       # si SongScanner descargó FluidSynth, que pyfluidsynth la encuentre
    try:
        import fluidsynth
    except ImportError as exc:
        msg = str(exc)
        if "pyfluidsynth" in msg or "No module named" in msg:
            raise SynthUnavailable("Falta pyfluidsynth: pip install pyfluidsynth==1.4.0") from exc
        raise SynthUnavailable(
            "pyfluidsynth no encuentra la librería nativa FluidSynth. En Linux: sudo apt install "
            "libfluidsynth3. En Windows: usa «synth» en la terminal, que ofrece descargarla, o añade la carpeta «bin» de FluidSynth al PATH."
            f" (detalle: {msg})") from exc
    except OSError as exc:
        raise SynthUnavailable(f"No se pudo cargar la librería FluidSynth: {exc}") from exc
    _quiet_fluidsynth_warnings(fluidsynth)
    return fluidsynth


_LOG_QUIETED = False


def _quiet_fluidsynth_warnings(fluidsynth) -> None:
    # La FluidSynth de Windows imprime en cada Synth «SDL3 not initialized, SDL3 audio driver won't be usable»:
    # no usamos ningún controlador de audio de FluidSynth (el audio lo saca Qt), así que ese aviso solo ensucia
    # la terminal. Se silencian los niveles WARN e INFO; los errores (ERR/PANIC) se siguen viendo.
    global _LOG_QUIETED
    if _LOG_QUIETED:
        return
    try:
        import ctypes
        lib = fluidsynth._fl                              # el CDLL que usa pyfluidsynth
        lib.fluid_set_log_function.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        for level in (2, 3):                             # FLUID_WARN, FLUID_INFO
            lib.fluid_set_log_function(level, None, None)
        _LOG_QUIETED = True
    except Exception as exc:                             # cosmético: si esta versión no lo permite, no pasa nada
        log.debug("No se pudo silenciar el registro de FluidSynth: %s", exc)


def fluidsynth_available() -> tuple[bool, str]:
    # (disponible, motivo si no)
    try:
        _import_fluidsynth()
    except SynthUnavailable as exc:
        return False, str(exc)
    return True, ""


def program_for(stem: str, overrides: Optional[dict[str, int]] = None) -> int:
    # Para un stem de batería devuelve el KIT (0 = Standard), no un instrumento melódico.
    from app.core.models.stems import base_stem          # una copia ("bass~2") empieza con el de su stem
    table = {**STEM_PROGRAMS, **(overrides or {})}
    return int(table.get(stem, table.get(base_stem(stem), DEFAULT_PROGRAM))) & 0x7F


def select_voice(synth, sfid: int, program: int, drums: bool) -> None:
    # Instrumento melódico en el canal 0 o kit de batería en el canal 9 (banco 128). Si el SoundFont no tiene
    # ese kit se usa el estándar más cercano en lugar de quedarse mudo.
    if drums:
        kit = int(program) & 0x7F
        if not synth.sfpreset_name(sfid, DRUM_BANK, kit):
            kit = nearest_kit(kit)
            if not synth.sfpreset_name(sfid, DRUM_BANK, kit):
                kit = 0
        synth.program_select(DRUM_CHANNEL, sfid, DRUM_BANK, kit)
    else:
        synth.program_select(0, sfid, 0, int(program) & 0x7F)
    synth.cc(DRUM_CHANNEL if drums else 0, 7, 127)


def _events(notes: Iterable[NoteEvent]) -> list[tuple[float, int, int, int]]:
    # (segundo, orden, nota, velocidad): a igual instante el note-off va ANTES del note-on (orden 0 < 1)
    events = []
    for n in notes:
        pitch = max(0, min(127, int(n.pitch)))
        end = max(n.end, n.start + 0.01)
        events.append((float(n.start), 1, pitch, max(1, min(127, int(n.velocity)))))
        events.append((float(end), 0, pitch, 0))
    events.sort()
    return events


class FluidSynthesizer:
    # Sintetiza notas con un SoundFont. Una instancia = un SoundFont cargado (cargarlo cuesta ~1 s);
    # sirve para sintetizar varios stems seguidos. Ciérrala con close() (o `with`).
    #
    #    with FluidSynthesizer(sf2) as synth:
    #        audio = synth.render(notes, program=33)       # float32 (frames, 2), 44,1 kHz

    def __init__(self, soundfont: str | Path, sample_rate: int = SAMPLE_RATE, gain: float = 1.0) -> None:
        soundfont = Path(soundfont)
        if not soundfont.is_file():
            raise SynthUnavailable(f"No existe el SoundFont: {soundfont}")
        fluid = _import_fluidsynth()
        self.sample_rate = sample_rate
        self.soundfont = soundfont
        self._synth = fluid.Synth(gain=gain, samplerate=float(sample_rate))
        self._sfid = self._synth.sfload(str(soundfont))
        if self._sfid == -1:
            self._synth.delete()
            raise SynthUnavailable(f"FluidSynth no pudo cargar el SoundFont: {soundfont}")

    def close(self) -> None:
        if self._synth is not None:
            self._synth.delete()
            self._synth = None

    def __enter__(self) -> "FluidSynthesizer":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def render(
            self,
            notes: Iterable[NoteEvent],
            program: int = DEFAULT_PROGRAM,
            *,
            drums: bool = False,
            duration: Optional[float] = None,
            progress: Optional[Callable[[float], None]] = None,
            is_cancelled: Optional[Callable[[], bool]] = None,
    ) -> np.ndarray:
        # Devuelve audio float32 (frames, 2). `duration` fuerza la longitud (p. ej. la de la canción) para
        # que la pista sintetizada y las originales terminen a la vez; si no, acaba TAIL_SECONDS tras la última nota.
        if self._synth is None:
            raise RuntimeError("El sintetizador está cerrado")
        events = _events(notes)
        synth, rate = self._synth, self.sample_rate
        synth.system_reset()
        channel = DRUM_CHANNEL if drums else 0
        select_voice(synth, self._sfid, program, drums)       # volumen del canal al máximo (el nivel lo fija `gain`)

        last = events[-1][0] if events else 0.0
        total = int(round((duration if duration is not None else last + TAIL_SECONDS) * rate))
        total = max(total, 1)
        out = np.zeros((total, 2), dtype=np.float32)

        cursor = 0
        for time_s, order, pitch, velocity in events:
            target = min(total, int(round(time_s * rate)))
            cursor = self._advance(out, cursor, target, progress, total, is_cancelled)
            if target >= total and order == 1:
                break                                         # una nota que empieza fuera de la duración no suena
            if order == 1:
                synth.noteon(channel, pitch, velocity)
            else:
                synth.noteoff(channel, pitch)
        self._advance(out, cursor, total, progress, total, is_cancelled)
        synth.all_notes_off(channel)
        if progress:
            progress(1.0)
        return out

    def _advance(self, out, cursor, target, progress, total, is_cancelled) -> int:
        # Renderiza desde `cursor` hasta `target` (en trozos) y devuelve la nueva posición.
        while cursor < target:
            if is_cancelled and is_cancelled():
                raise SynthesisCancelled()
            n = min(CHUNK_FRAMES, target - cursor)
            samples = self._synth.get_samples(n)              # int16 intercalado L R L R...
            out[cursor:cursor + n] = (np.asarray(samples, dtype=np.int16).reshape(-1, 2) / 32768.0)
            cursor += n
            if progress:
                progress(cursor / total)
        return cursor


def prevent_clipping(audio: np.ndarray, limit: float = PEAK_LIMIT) -> tuple[np.ndarray, float]:
    # Si el pico pasa de `limit`, baja TODO el audio con una ganancia común (no cambia el timbre).
    # Devuelve (audio, ganancia aplicada).
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak <= limit:
        return audio, 1.0
    gain = limit / peak
    return (audio * gain).astype(np.float32), gain
