from __future__ import annotations

# Análisis musical a partir de NoteEvent (sin Qt ni music21): tempo, compás, tonalidad y cuantización.
# Es una ESTIMACIÓN: las notas vienen de un transcriptor (Basic Pitch) y el audio de una canción real
# casi nunca tiene tempo perfectamente constante. Por eso cada resultado lleva una `confidence` (0-1)
# y todo se puede forzar a mano (p. ej. con el BPM de la fase 11 o el que escriba el usuario).

import math
from dataclasses import dataclass, field
from typing import Iterable, Optional

import numpy as np

from app.core.models.note import NoteEvent
from app.core.models.drums import is_drum_stem

NOTE_NAMES_SHARP = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
NOTE_NAMES_FLAT = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
# Tonalidades mayores/menores que se escriben con bemoles (por tónica en pitch class)
_FLAT_MAJOR = {5, 10, 3, 8, 1}          # F, Bb, Eb, Ab, Db
_FLAT_MINOR = {2, 7, 0, 5, 10}          # D, G, C, F, Bb

# Perfiles de Krumhansl-Kessler (1982) para detectar la tonalidad.
_KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def pitch_name(pitch: int, flats: bool = False) -> str:
    # 60 -> 'C4'
    names = NOTE_NAMES_FLAT if flats else NOTE_NAMES_SHARP
    return f"{names[pitch % 12]}{pitch // 12 - 1}"


@dataclass(frozen=True)
class KeyEstimate:
    tonic: int                  # 0-11 (0 = do)
    mode: str                   # 'major' | 'minor'
    confidence: float           # 0-1 (diferencia entre la mejor y la segunda mejor correlación)

    @property
    def uses_flats(self) -> bool:
        return self.tonic in (_FLAT_MAJOR if self.mode == "major" else _FLAT_MINOR)

    @property
    def name(self) -> str:
        names = NOTE_NAMES_FLAT if self.uses_flats else NOTE_NAMES_SHARP
        return f"{names[self.tonic]} {'mayor' if self.mode == 'major' else 'menor'}"

    @property
    def fifths(self) -> int:
        # Alteraciones de la armadura: + sostenidos, - bemoles (do mayor = 0)
        major_tonic = self.tonic if self.mode == "major" else (self.tonic + 3) % 12
        sharps = (major_tonic * 7) % 12                    # 0..11
        return sharps if sharps <= 6 else sharps - 12


@dataclass(frozen=True)
class TempoEstimate:
    bpm: float
    beat_origin: float          # segundos del primer pulso (fase)
    confidence: float


@dataclass(frozen=True)
class MeterEstimate:
    beats_per_bar: int          # 3 o 4
    downbeat_beat: int          # cuál de los pulsos es el 1 (0..beats_per_bar-1) respecto a beat_origin
    confidence: float

    @property
    def signature(self) -> str:
        return f"{self.beats_per_bar}/4"


@dataclass
class MusicAnalysis:
    # Resultado completo para una canción (todas las pistas transcritas juntas)
    tempo: TempoEstimate
    meter: MeterEstimate
    key: KeyEstimate
    grid: int = 4                                    # subdivisiones por pulso (4 = semicorcheas)
    stems: dict[str, int] = field(default_factory=dict)   # nº de notas por stem analizado
    forced: list[str] = field(default_factory=list)       # campos fijados a mano ('bpm', 'key'...)

    @property
    def seconds_per_beat(self) -> float:
        return 60.0 / self.tempo.bpm

    @property
    def bar_origin(self) -> float:
        # Tiempo (s) del primer tiempo fuerte (inicio del compás 1)
        return self.tempo.beat_origin + self.meter.downbeat_beat * self.seconds_per_beat

    def to_dict(self) -> dict:
        return {
            "tempo": {"bpm": round(self.tempo.bpm, 3), "beat_origin": round(self.tempo.beat_origin, 4),
                      "confidence": round(self.tempo.confidence, 3)},
            "meter": {"beats_per_bar": self.meter.beats_per_bar, "downbeat_beat": self.meter.downbeat_beat,
                      "confidence": round(self.meter.confidence, 3)},
            "key": {"tonic": self.key.tonic, "mode": self.key.mode, "name": self.key.name,
                    "confidence": round(self.key.confidence, 3)},
            "grid": self.grid, "stems": self.stems, "forced": self.forced,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MusicAnalysis":
        t, m, k = data["tempo"], data["meter"], data["key"]
        return cls(
            TempoEstimate(float(t["bpm"]), float(t["beat_origin"]), float(t.get("confidence", 0))),
            MeterEstimate(int(m["beats_per_bar"]), int(m["downbeat_beat"]), float(m.get("confidence", 0))),
            KeyEstimate(int(k["tonic"]), str(k["mode"]), float(k.get("confidence", 0))),
            int(data.get("grid", 4)), dict(data.get("stems", {})), list(data.get("forced", [])),
        )


# ------------------------------------------------------------------ utilidades


def _weights(notes: list[NoteEvent]) -> np.ndarray:
    return np.array([max(1, n.velocity) for n in notes], dtype=float) / 127.0


def _all_notes(notes_by_stem: dict[str, list[NoteEvent]]) -> list[NoteEvent]:
    # Solo notas con altura: en la batería "pitch" es la pieza (36 bombo, 38 caja...) y falsearía la tonalidad.
    return [n for stem, notes in notes_by_stem.items() if not is_drum_stem(stem) for n in notes]


# ------------------------------------------------------------------ tempo


def estimate_tempo(notes: Iterable[NoteEvent], bpm_range: tuple[float, float] = (60.0, 180.0)) -> TempoEstimate:
    # Busca el periodo p que más "alinea" los inicios de nota con una rejilla de pulsos (y de medios pulsos).
    # Para cada BPM candidato mide la coherencia de fase |sum(w * exp(2*pi*i*t/p))|; la fase del ganador
    # da el origen del primer pulso. Para evitar la ambigüedad de octava (60 vs 120) se prefiere ligeramente
    # el entorno de 100 BPM.
    notes = sorted(notes, key=lambda n: n.start)
    if len(notes) < 4:
        return TempoEstimate(120.0, notes[0].start if notes else 0.0, 0.0)

    t = np.array([n.start for n in notes])
    w = _weights(notes)
    candidates = np.arange(bpm_range[0], bpm_range[1] + 0.25, 0.25)
    scores = np.zeros(len(candidates))
    phases = np.zeros(len(candidates))
    for i, bpm in enumerate(candidates):
        period = 60.0 / bpm
        z1 = np.sum(w * np.exp(2j * math.pi * t / period))
        z2 = np.sum(w * np.exp(2j * math.pi * t / (period / 2)))        # corcheas
        score = (abs(z1) + 0.5 * abs(z2)) / (1.5 * w.sum())
        prior = math.exp(-0.5 * (math.log2(bpm / 100.0) / 0.9) ** 2)    # prior suave, no manda
        scores[i] = score * (0.75 + 0.25 * prior)
        phases[i] = np.angle(z1)

    best = int(np.argmax(scores))
    bpm = float(candidates[best])
    period = 60.0 / bpm
    origin = (phases[best] / (2 * math.pi)) * period                   # instante donde la fase es 0
    first = t[0]
    origin = origin + round((first - origin) / period) * period         # el pulso más cercano a la primera nota
    contrast = (scores[best] - np.median(scores)) / max(scores[best], 1e-9)
    return TempoEstimate(bpm, float(origin), float(max(0.0, min(1.0, contrast))))


# ------------------------------------------------------------------ compás


def estimate_meter(notes: Iterable[NoteEvent], tempo: TempoEstimate) -> MeterEstimate:
    # Prueba compases de 3 y 4 pulsos con cada posible "tiempo 1" y se queda con el que concentra más
    # energía (inicios de nota con peso por duración, que marca los tiempos fuertes) en el primer pulso.
    notes = list(notes)
    if len(notes) < 8:
        return MeterEstimate(4, 0, 0.0)
    spb = 60.0 / tempo.bpm
    beat_pos = np.array([(n.start - tempo.beat_origin) / spb for n in notes])
    on_beat = np.abs(beat_pos - np.round(beat_pos)) < 0.2
    idx = np.round(beat_pos).astype(int)
    w = _weights(notes) * (1.0 + np.minimum([n.duration / spb for n in notes], 4.0))
    results: dict[int, float] = {}
    for n_beats in (3, 4):
        sums = np.array([w[on_beat & (idx % n_beats == k)].sum() for k in range(n_beats)])
        if sums.sum() <= 0:
            continue
        share = sums / sums.sum()
        # Contraste normalizado por lo esperado con reparto uniforme (1/n)
        results[n_beats] = (share.max() - 1.0 / n_beats) / (1.0 - 1.0 / n_beats)
    if not results:
        return MeterEstimate(4, 0, 0.0)
    # 4/4 es el valor por defecto: 3/4 solo gana con ventaja clara
    if 3 in results and results[3] > results.get(4, 0.0) + 0.15:
        n_beats = 3
    else:
        n_beats = 4
    sums = np.array([w[on_beat & (idx % n_beats == k)].sum() for k in range(n_beats)])
    return MeterEstimate(n_beats, int(np.argmax(sums)), float(max(0.0, min(1.0, results[n_beats]))))


# ------------------------------------------------------------------ tonalidad


def estimate_key(notes: Iterable[NoteEvent]) -> KeyEstimate:
    # Krumhansl-Schmuckler: histograma de clases de altura ponderado por duración x velocidad,
    # correlacionado con los 24 perfiles (12 mayores + 12 menores).
    hist = np.zeros(12)
    for n in notes:
        hist[n.pitch % 12] += max(n.duration, 0.02) * max(1, n.velocity)
    if hist.sum() <= 0:
        return KeyEstimate(0, "major", 0.0)

    scored: list[tuple[float, int, str]] = []
    for tonic in range(12):
        for mode, profile in (("major", _KK_MAJOR), ("minor", _KK_MINOR)):
            r = np.corrcoef(hist, np.roll(profile, tonic))[0, 1]
            scored.append((float(0 if np.isnan(r) else r), tonic, mode))
    scored.sort(reverse=True)
    (r1, tonic, mode), (r2, _, _) = scored[0], scored[1]
    return KeyEstimate(tonic, mode, float(max(0.0, min(1.0, (r1 - r2) * 4))))


# ------------------------------------------------------------------ todo junto


def analyze(
        notes_by_stem: dict[str, list[NoteEvent]],
        *,
        bpm: Optional[float] = None,
        beats_per_bar: Optional[int] = None,
        key: Optional[tuple[int, str]] = None,
        grid: int = 4,
        rhythm_stems: Iterable[str] = ("bass", "other", "guitar", "piano", "vocals", "drums"),
) -> MusicAnalysis:
    # Analiza una canción. `bpm`, `beats_per_bar` y `key` (tónica, modo) fuerzan el valor en lugar de estimarlo.
    # La tonalidad usa todos los stems con altura; el tempo, los que llevan ritmo (incluida la batería, que no tiene tonalidad).
    all_notes = _all_notes(notes_by_stem)
    rhythm = [n for s in rhythm_stems for n in notes_by_stem.get(s, [])] or all_notes
    forced: list[str] = []

    tempo = estimate_tempo(rhythm)
    if bpm:
        # Mismo origen de fase pero con el BPM impuesto: se recalcula la fase con ese periodo
        tempo = _tempo_with_bpm(rhythm, float(bpm))
        forced.append("bpm")

    if beats_per_bar:
        base = estimate_meter(rhythm, tempo)
        meter = MeterEstimate(int(beats_per_bar), base.downbeat_beat % int(beats_per_bar), base.confidence)
        forced.append("meter")
    else:
        meter = estimate_meter(rhythm, tempo)

    if key:
        est = KeyEstimate(key[0] % 12, key[1], 1.0)
        forced.append("key")
    else:
        est = estimate_key(all_notes)

    return MusicAnalysis(tempo, meter, est, grid, {s: len(v) for s, v in notes_by_stem.items()}, forced)


def _tempo_with_bpm(notes: list[NoteEvent], bpm: float) -> TempoEstimate:
    if not notes:
        return TempoEstimate(bpm, 0.0, 1.0)
    period = 60.0 / bpm
    t = np.array([n.start for n in notes])
    w = _weights(notes)
    phase = np.angle(np.sum(w * np.exp(2j * math.pi * t / period)))
    origin = (phase / (2 * math.pi)) * period
    origin += round((t.min() - origin) / period) * period
    return TempoEstimate(bpm, float(origin), 1.0)


# ------------------------------------------------------------------ cuantización


@dataclass(frozen=True)
class QuantizedNote:
    # Nota en unidades musicales: offset y duración en negras (quarterLength de music21)
    offset: float
    length: float
    pitch: int
    velocity: int


def quantize(notes: Iterable[NoteEvent], analysis: MusicAnalysis, *, min_length: Optional[float] = None) -> list[QuantizedNote]:
    # Ajusta inicio y fin a la rejilla (1/grid de negra). Toda nota dura al menos una celda.
    # Los tiempos se miden desde el inicio del primer compás (`bar_origin`): las notas anteriores
    # (anacrusa) se desplazan al compás anterior cuando hace falta, sumando compases enteros.
    cell = 1.0 / analysis.grid
    min_length = cell if min_length is None else min_length
    spb = analysis.seconds_per_beat
    bar_beats = analysis.meter.beats_per_bar
    notes = sorted(notes, key=lambda n: (n.start, n.pitch))
    out: list[QuantizedNote] = []
    for n in notes:
        start = (n.start - analysis.bar_origin) / spb
        end = (n.end - analysis.bar_origin) / spb
        q_start = round(start / cell) * cell
        q_end = max(q_start + min_length, round(end / cell) * cell)
        out.append(QuantizedNote(q_start, q_end - q_start, n.pitch, n.velocity))
    if out:
        lowest = min(q.offset for q in out)
        if lowest < 0:                                   # anacrusa: mover todo un nº entero de compases
            shift = math.ceil(-lowest / bar_beats) * bar_beats
            out = [QuantizedNote(q.offset + shift, q.length, q.pitch, q.velocity) for q in out]
    return out
