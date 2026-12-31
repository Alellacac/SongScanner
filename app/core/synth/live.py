from __future__ import annotations

# Síntesis en TIEMPO REAL: una "fuente" que el mezclador lee como si fuese un array de audio, pero cuyas
# muestras las genera FluidSynth en el momento a partir de las notas. No escribe ningún archivo y el
# instrumento se cambia al instante (se oye en el siguiente bloque, ~0,2 s en modo pull).
#
# Cómo encaja: el Mixer hace `track.data[start:end]` y `len(track.data)`. LiveSynthSource implementa justo eso.
#   - Lectura secuencial (lo normal al reproducir): se avanza FluidSynth y se aplican las notas del bloque.
#   - Salto (seek) o pista que estuvo silenciada: se reposiciona y se vuelven a disparar las notas que estarían
#     sonando en ese instante (así un seek en mitad de una nota la sigue oyendo).
# Hilos: lo lee el hilo de audio y lo modifica el principal (set_program): todo pasa por un cerrojo.

import threading
from pathlib import Path
from typing import Iterable, Optional

import numpy as np

from app.core.audio.decoder import SAMPLE_RATE
from app.core.models.note import NoteEvent
from app.core.synth.fluid import DRUM_CHANNEL, SynthUnavailable, _import_fluidsynth, program_for, select_voice

LIVE_GAIN = 0.7                  # un poco por debajo de 1: varias pistas en vivo suman y no deben recortar
MAX_BLOCK = 1 << 15


class LiveSynthSource:
    is_live_source = True

    def __init__(self, notes: Iterable[NoteEvent], soundfont: str | Path, program: int, *,
                 drums: bool = False, total_frames: Optional[int] = None, sample_rate: int = SAMPLE_RATE, gain: float = LIVE_GAIN) -> None:
        soundfont = Path(soundfont)
        if not soundfont.is_file():
            raise SynthUnavailable(f"No existe el SoundFont: {soundfont}")
        notes = sorted(notes, key=lambda n: (n.start, n.pitch))
        self.sample_rate = sample_rate
        self._starts = np.array([n.start for n in notes], dtype=np.float64)
        self._ends = np.array([max(n.end, n.start + 0.01) for n in notes], dtype=np.float64)
        self._pitches = np.array([max(0, min(127, int(n.pitch))) for n in notes], dtype=np.int64)
        self._vels = np.array([max(1, min(127, int(n.velocity))) for n in notes], dtype=np.int64)
        # eventos ordenados: (frame, orden, nota, velocidad); a igual frame, el note-off va antes del note-on
        events = [(int(round(s * sample_rate)), 1, int(p), int(v)) for s, p, v in zip(self._starts, self._pitches, self._vels)]
        events += [(int(round(e * sample_rate)), 0, int(p), 0) for e, p in zip(self._ends, self._pitches)]
        events.sort()
        self._ev_frame = np.array([e[0] for e in events], dtype=np.int64)
        self._events = events
        last = int(self._ev_frame[-1]) if len(events) else 0
        self._total = int(total_frames) if total_frames is not None else last + int(1.5 * sample_rate)
        self._lock = threading.RLock()
        self._program = int(program) & 0x7F
        self.drums = bool(drums)                          # True: canal de percusión; `program` es el kit
        self._channel = DRUM_CHANNEL if self.drums else 0
        fluid = _import_fluidsynth()
        self._synth = fluid.Synth(gain=gain, samplerate=float(sample_rate))
        self._sfid = self._synth.sfload(str(soundfont))
        if self._sfid == -1:
            self._synth.delete()
            self._synth = None
            raise SynthUnavailable(f"FluidSynth no pudo cargar el SoundFont: {soundfont}")
        select_voice(self._synth, self._sfid, self._program, self.drums)
        self._cursor = 0
        self._next_event = 0
        self._held: dict[int, int] = {}

    # ------------------------------------------------------------ interfaz de array (lo que usa el Mixer)

    def __len__(self) -> int:
        return self._total

    @property
    def shape(self) -> tuple[int, int]:
        return (self._total, 2)

    def __getitem__(self, key) -> np.ndarray:
        if not isinstance(key, slice):
            raise TypeError("LiveSynthSource solo se lee por trozos: fuente[inicio:fin]")
        start, stop, _ = key.indices(self._total)
        return self.read(start, max(0, stop - start))

    # ------------------------------------------------------------ síntesis

    @property
    def program(self) -> int:
        return self._program

    def set_program(self, program: int) -> None:
        """Cambia de instrumento al momento; las notas que suenan ahora se re-atacan con el nuevo timbre."""
        with self._lock:
            if self._synth is None:
                return
            self._program = int(program) & 0x7F
            select_voice(self._synth, self._sfid, self._program, self.drums)
            if self.drums:
                return                                    # los golpes ya sonando acaban con el kit anterior; los siguientes, con el nuevo
            held = dict(self._held)
            self._synth.all_sounds_off(self._channel)
            for pitch, velocity in held.items():
                self._synth.noteon(self._channel, pitch, velocity)

    def read(self, start: int, n: int) -> np.ndarray:
        out = np.zeros((max(0, min(n, self._total - start)), 2), dtype=np.float32)
        if len(out) == 0:
            return out
        with self._lock:
            if self._synth is None:
                return out
            if start != self._cursor:
                self._reposition(start)
            end = start + len(out)
            done = 0
            while done < len(out):
                frame = start + done
                nxt = self._next_event
                limit = int(self._ev_frame[nxt]) if nxt < len(self._events) else end
                target = min(end, max(frame, limit))
                if target > frame:
                    self._render(out, done, target - frame)
                    done += target - frame
                    frame = target
                while self._next_event < len(self._events) and self._ev_frame[self._next_event] <= frame:
                    _f, order, pitch, velocity = self._events[self._next_event]
                    self._next_event += 1
                    if order == 1:
                        self._synth.noteon(self._channel, pitch, velocity)
                        self._held[pitch] = velocity
                    else:
                        self._synth.noteoff(self._channel, pitch)
                        self._held.pop(pitch, None)
                if done >= len(out):
                    break
                if target == frame and nxt >= len(self._events):
                    self._render(out, done, len(out) - done)
                    done = len(out)
            self._cursor = end
        return out

    def _render(self, out: np.ndarray, offset: int, count: int) -> None:
        while count > 0:
            k = min(count, MAX_BLOCK)
            samples = np.asarray(self._synth.get_samples(k), dtype=np.int16).reshape(-1, 2)
            out[offset:offset + k] = samples / 32768.0
            offset += k
            count -= k

    def _reposition(self, frame: int) -> None:
        # Tras un salto: silencio, y se disparan las notas que estarían sonando en `frame`.
        self._synth.all_sounds_off(self._channel)
        self._held.clear()
        second = frame / self.sample_rate
        # un golpe de batería no se "sostiene": tras un salto no se re-dispara el que estaba a medias
        active = [] if self.drums else np.nonzero((self._starts <= second) & (self._ends > second))[0]
        for i in active:
            pitch, velocity = int(self._pitches[i]), int(self._vels[i])
            self._synth.noteon(self._channel, pitch, velocity)
            self._held[pitch] = velocity
        # los eventos de ese instante ya están reflejados arriba: se continúa desde el primero posterior
        self._next_event = int(np.searchsorted(self._ev_frame, frame, side="right"))
        self._cursor = frame

    def close(self) -> None:
        with self._lock:
            if self._synth is not None:
                self._synth.delete()
                self._synth = None


def default_program(stem: str, overrides: Optional[dict[str, int]] = None) -> int:
    return program_for(stem, overrides)
