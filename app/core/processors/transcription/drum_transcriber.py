from __future__ import annotations

# Transcripción de BATERÍA: audio de la pista de batería -> golpes (bombo, caja, charles cerrado/abierto).
#
# La batería no tiene altura, así que Basic Pitch no sirve: aquí se detectan GOLPES (onsets) y se decide qué pieza
# es cada uno por su reparto de energía entre graves, cuerpo de caja, medios y agudos. Es procesado de señal clásico
# con numpy (sin modelo de IA, sin dependencias nuevas, determinista, rápido).
#
#   1. Espectrograma STFT (2048 puntos, salto ~5 ms) agrupado en bandas logarítmicas -> dB.
#   2. Función de novedad (spectral flux positivo) -> picos = golpes.
#   3. Por cada golpe se mide cuánto SUBE cada zona del espectro justo después del golpe:
#        graves (35-130 Hz)  -> bombo
#        cuerpo (150-450 Hz) + agudos medios (2-6 kHz) a la vez -> caja
#        aire (6-16 kHz) sin cuerpo ni graves -> charles (o crash si se alarga mucho)
#      Varias piezas pueden sonar a la vez (bombo + charles).
#   4. El charles es abierto o cerrado según lo que tarda en apagarse; la velocidad sale de la energía del golpe.
#
# Límites conocidos: no distingue toms (se pierden o salen como caja/bombo) ni platillos (crash/ride se pierden o salen
# como charles), y un charles que suena EXACTAMENTE bajo una caja queda tapado (se rellena si hay una rejilla regular
# de charles).
# La calidad sobre música real depende de lo limpia que salga la separación de la batería.

from dataclasses import dataclass
from typing import Optional

import numpy as np

from app.core.audio.midi_io import notes_to_midi_bytes
from app.core.models.drums import CLOSED_HAT, KICK, OPEN_HAT, SNARE
from app.core.models.note import NoteEvent
from app.core.processors.transcription.base import (
    CancelCheck, ProgressCallback, Transcriber, Transcription, TranscriptionCancelled)

N_FFT = 2048
HOPS_PER_SECOND = 200                  # ~5 ms
BAND_EDGES_HZ = (35, 130, 150, 450, 500, 2000, 2000, 6000, 6000, 16000)     # parejas (graves, cuerpo, medios, agudos, aire)
FLOOR_DB = -90.0                       # por debajo de esto se considera silencio digital
MIN_GAP_S = 0.025                      # dos golpes más juntos que esto se funden en uno
ONSET_REL = 0.10                       # umbral relativo de novedad (fracción del percentil 99)


F_LOWBODY, F_LEVEL, F_HOLD, F_AIR, F_AIR_SHARE, _, _, _, F_RISE = range(9)
TIMBRE_MERGE = 5.0                    # caja y charles con timbres más parecidos que esto se funden (golpes fuertes y fantasma)
MIN_RISE_DB = 5.0                      # un golpe real sube al menos esto en alguna zona; el ruido estacionario no
MIN_LEVEL_DB = -34.0                                       # golpes más de ~34 dB por debajo de los más fuertes no cuentan
MIN_HAT_AIR_SHARE = -12.0                                  # un charles tiene una parte clara de su energía en el aire


@dataclass
class _Onset:
    frame: int
    strength: float


class DrumTranscriber(Transcriber):
    id = "drums_dsp"
    display_name = "Batería (procesado de señal)"
    description = "Detecta bombo, caja, charles y crash en la pista de batería. Sin IA ni descargas."

    def __init__(self, sensitivity: float = 1.0, kick_rise_db: float = 9.0, snare_rise_db: float = 7.0,
                 hat_rise_db: float = 7.0) -> None:
        # sensitivity > 1: más golpes (más falsos positivos); < 1: solo los claros.
        self.sensitivity = float(sensitivity)
        self.kick_rise_db = float(kick_rise_db)
        self.snare_rise_db = float(snare_rise_db)
        self.hat_rise_db = float(hat_rise_db)

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        return True, ""

    def describe(self) -> dict:
        return {"transcriber": self.id, "drum_sensitivity": self.sensitivity}

    # ------------------------------------------------------------------ API

    def transcribe(self, audio: np.ndarray, sample_rate: int, progress: Optional[ProgressCallback] = None,
                   is_cancelled: Optional[CancelCheck] = None, stem: Optional[str] = None) -> Transcription:
        mono = audio.mean(axis=1) if audio.ndim == 2 else audio
        mono = np.asarray(mono, dtype=np.float32)
        duration = len(mono) / sample_rate if sample_rate else 0.0
        if len(mono) < N_FFT or float(np.max(np.abs(mono), initial=0.0)) < 1e-5:
            return Transcription([], notes_to_midi_bytes([], drums=True), duration, {"stem": stem, "note_count": 0})

        hop = max(1, int(round(sample_rate / HOPS_PER_SECOND)))
        spec = self._spectrogram(mono, sample_rate, hop, progress, is_cancelled)         # (frames, 5 grupos + novedad)
        if progress:
            progress(0.8, "Detectando golpes")
        notes = self._notes_from_spectrogram(spec, hop / sample_rate)
        if progress:
            progress(1.0, "Listo")
        return Transcription(notes, notes_to_midi_bytes(notes, drums=True), duration,
                             {"stem": stem, "note_count": len(notes)})

    # ------------------------------------------------------------------ espectrograma

    def _spectrogram(self, mono, sr, hop, progress, is_cancelled) -> dict[str, np.ndarray]:
        window = np.hanning(N_FFT).astype(np.float32)
        norm = 1.0 / float(window.sum())
        freqs = np.fft.rfftfreq(N_FFT, 1.0 / sr)
        # 24 bandas logarítmicas (35 Hz - 16 kHz) para la novedad, y 5 zonas para clasificar
        edges = np.geomspace(35.0, min(16000.0, sr / 2 - 1), 25)
        band_of_bin = np.digitize(freqs, edges) - 1                         # -1 y 24 = fuera
        fine = np.zeros((len(freqs), 24), dtype=np.float32)
        for b in range(24):
            fine[band_of_bin == b, b] = 1.0
        zones_hz = [(35, 130), (150, 450), (500, 2000), (2000, 6000), (6000, min(16000, sr / 2 - 1))]
        zones = np.zeros((len(freqs), len(zones_hz)), dtype=np.float32)
        for z, (lo, hi) in enumerate(zones_hz):
            zones[(freqs >= lo) & (freqs < hi), z] = 1.0

        pad = np.pad(mono, (N_FFT // 2, N_FFT // 2))
        frames = 1 + (len(pad) - N_FFT) // hop
        fine_db = np.empty((frames, 24), dtype=np.float32)
        zone_e = np.empty((frames, len(zones_hz)), dtype=np.float32)
        step = 1024
        for start in range(0, frames, step):
            if is_cancelled is not None and is_cancelled():
                raise TranscriptionCancelled()
            stop = min(frames, start + step)
            idx = (np.arange(start, stop)[:, None] * hop) + np.arange(N_FFT)[None, :]
            power = (np.abs(np.fft.rfft(pad[idx] * window, axis=1)) * norm) ** 2
            fine_db[start:stop] = 10.0 * np.log10(power @ fine + 1e-12)
            zone_e[start:stop] = power @ zones
            if progress:
                progress(0.75 * stop / frames, "Analizando espectro")
        np.maximum(fine_db, FLOOR_DB, out=fine_db)
        flux = np.maximum(0.0, np.diff(fine_db, axis=0, prepend=fine_db[:1])).sum(axis=1)
        return {"flux": flux, "zone_e": zone_e}

    # ------------------------------------------------------------------ golpes

    def _notes_from_spectrogram(self, spec, frame_s: float) -> list[NoteEvent]:
        flux, zone_e = spec["flux"], spec["zone_e"]
        onsets = [o for o in self._pick_onsets(flux, frame_s) if 8 < o.frame < len(zone_e) - 14]
        if not onsets:
            return []
        zone_db = 10.0 * np.log10(zone_e + 1e-12)
        p99 = 10.0 * np.log10(float(np.percentile(zone_e.sum(axis=1), 99)) + 1e-12)
        feats = np.array([self._features(o.frame, zone_e, zone_db, p99) for o in onsets])   # (n, 8)
        # descartar golpes inaudibles frente a los más fuertes de la pista (ruido, colas, sangrado)
        audible = ((feats[:, F_LEVEL] > MIN_LEVEL_DB - 6.0 * np.log2(max(self.sensitivity, 1e-3)))
                   & (feats[:, F_RISE] >= MIN_RISE_DB / max(self.sensitivity, 1e-3)))
        onsets, feats = [o for o, a in zip(onsets, audible) if a], feats[audible]
        if not onsets:
            return []

        labels = self._cluster(feats)                                       # 0 bombo, 1 caja, 2 charles
        air = feats[:, F_AIR]
        hat_air = float(np.median(air[labels == 2])) if np.any(labels == 2) else None
        notes: list[NoteEvent] = []
        hat_times: list[float] = []
        ring_until, ring_air = -1.0, 0.0                                 # un charles abierto sonando: sus colas no son golpes
        for idx, (onset, f, label) in enumerate(zip(onsets, feats, labels)):
            t0 = onset.frame * frame_s
            next_frame = onsets[idx + 1].frame if idx + 1 < len(onsets) else None
            velocity = int(round(np.clip(64 + 63 * (f[F_LEVEL] / 20.0) + (8 if label == 0 else 0), 30, 127)))
            if label == 0:
                notes.append(NoteEvent(t0, t0 + 0.1, KICK, velocity))
                if hat_air is not None and f[F_AIR] >= hat_air - 4.0 and f[F_AIR_SHARE] > -25.0:
                    hat_times.append(t0)                                    # bombo + charles a la vez
                    notes.append(self._hat_note(onset.frame, zone_db[:, 4], frame_s, velocity=velocity - 25, limit=next_frame))
            elif label == 1:
                notes.append(NoteEvent(t0, t0 + 0.1, SNARE, velocity))
            else:
                if t0 < ring_until and f[F_AIR] < ring_air - 3.0:
                    continue
                hat = self._hat_note(onset.frame, zone_db[:, 4], frame_s, velocity=velocity, limit=next_frame)
                if hat.pitch == OPEN_HAT:
                    ring_until, ring_air = hat.end, float(f[F_AIR])
                hat_times.append(t0)
                notes.append(hat)
        notes.extend(self._fill_hats_under_snare(notes, hat_times, zone_db, frame_s))
        return sorted(notes, key=lambda n: (n.start, n.pitch))

    @staticmethod
    def _features(t: int, zone_e: np.ndarray, zone_db: np.ndarray, p99_db: float) -> np.ndarray:
        # Cuánto SUBE cada zona justo tras el golpe (energía lineal nueva) y cuánto se mantiene después.
        pre = zone_e[t - 8:t - 1].mean(axis=0)
        post = zone_e[t:t + 7].max(axis=0)
        delta = np.maximum(post - pre, 0.0) + 1e-12
        d_db = 10.0 * np.log10(delta)
        level = 10.0 * np.log10(delta.sum()) - p99_db                       # 0 = tan fuerte como los golpes más fuertes
        hi = t + int(np.argmax(zone_db[t:t + 7, 3]))
        ai = t + int(np.argmax(zone_db[t:t + 7, 4]))
        end = min(len(zone_db) - 1, hi + 12), min(len(zone_db) - 1, ai + 12)       # 60 ms después
        hold = 0.5 * ((zone_db[end[0], 3] - zone_db[hi, 3]) + (zone_db[end[1], 4] - zone_db[ai, 4]))
        return np.array([
            # graves - cuerpo: alto = bombo. Si los graves que suben son despreciables frente a los golpes fuertes, no cuenta
            float(np.clip(d_db[0] - d_db[1], -20, 20)) if d_db[0] - p99_db > -30.0 else -30.0,
            float(np.clip(level, -45, 3)),                     # fuerza del golpe
            float(np.clip(hold, -30, 0)),                      # cuánto se mantienen los agudos: caja > charles cerrado
            float(d_db[4]),                                    # aire (para saber si hay charles bajo un bombo)
            float(np.clip(d_db[4] - 10.0 * np.log10(delta.sum()), -40, 0)),   # parte de la energía que es aire
            float(d_db[1]), float(d_db[0]), float(d_db[3]),
            float(10.0 * np.log10((post[np.argmax(delta)] + 1e-12) / (pre[np.argmax(delta)] + 1e-12))),   # subida (dB) de la zona que más aporta
        ])

    @staticmethod
    def _kmeans(x: np.ndarray, k: int) -> np.ndarray:
        # k-means con varios arranques deterministas (el primer centro cambia de fuerza, los demás son los más
        # lejanos); gana el de menor error. Sin azar: la misma pista da siempre el mismo resultado.
        n = len(x)
        best_inertia, best = np.inf, np.zeros(n, dtype=int)
        order = np.argsort(x[:, 0])
        for q in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
            chosen = [x[order[int(q * (n - 1))]]]
            for _ in range(k - 1):
                dist = np.min([np.linalg.norm(x - c, axis=1) for c in chosen], axis=0)
                chosen.append(x[int(np.argmax(dist))])
            centers = np.stack(chosen)
            for _ in range(40):
                labels = np.argmin(np.linalg.norm(x[:, None, :] - centers[None], axis=2), axis=1)
                new = np.stack([x[labels == j].mean(axis=0) if np.any(labels == j) else centers[j] for j in range(k)])
                if np.allclose(new, centers):
                    break
                centers = new
            labels = np.argmin(np.linalg.norm(x[:, None, :] - centers[None], axis=2), axis=1)
            inertia = float(np.sum((x - centers[labels]) ** 2))
            if inertia < best_inertia - 1e-9:
                best_inertia, best = inertia, labels
        return best

    @classmethod
    def _cluster(cls, feats: np.ndarray) -> np.ndarray:
        # 0 = bombo, 1 = caja, 2 = charles. Cada decisión usa su propio rasgo, y SIN umbrales absolutos de timbre
        # (cada SoundFont o grabación suena distinto):
        #   1) bombo / resto: el reparto graves-cuerpo (el bombo tiene los graves por encima del cuerpo, la caja no).
        #      Se parte en dos por el mayor salto; solo cuenta si el salto es claro.
        #   2) caja / charles, entre el resto: fuerza, cuánto se mantienen los agudos y qué parte de la energía es aire.
        n = len(feats)
        labels = np.full(n, 1)
        lowbody = feats[:, F_LOWBODY]

        present = lowbody > -29.0                                 # hay graves nuevos de verdad (el charles no)
        kick = np.zeros(n, dtype=bool)
        clear_split = False
        if present.sum() >= 4:
            values = np.sort(lowbody[present])
            gaps = np.diff(values)
            cut = int(np.argmax(gaps))
            low_mean, high_mean = values[:cut + 1].mean(), values[cut + 1:].mean()
            if gaps[cut] >= 4.0 and high_mean - low_mean >= 8.0:
                kick = lowbody > (values[cut] + values[cut + 1]) / 2
                clear_split = True
        if not clear_split:
            # Sin un salto claro en los graves (p. ej. kits electrónicos, o una pista solo con bombos): el bombo es el golpe
            # con graves cuyos agudos se apagan enseguida; la caja los mantiene más tiempo.
            kick = present & (feats[:, F_HOLD] < -12.0)
        labels[kick] = 0

        rest = np.nonzero(~kick)[0]
        if len(rest) == 0:
            return labels
        sub = feats[rest]
        if len(rest) < 6:
            labels[rest] = np.where(sub[:, F_LEVEL] < -10.0, 2, 1)
            return labels
        x = sub[:, [F_LEVEL, F_HOLD, F_AIR_SHARE]] / np.array([20.0, 10.0, 6.0])
        assign = cls._kmeans(x, 2)
        means = np.stack([sub[assign == j].mean(axis=0) if np.any(assign == j) else sub.mean(axis=0) for j in range(2)])
        hat = int(np.argmax(means[:, F_AIR_SHARE]))
        snare = 1 - hat
        timbre_gap = float(np.hypot(means[snare, F_HOLD] - means[hat, F_HOLD],
                                    means[snare, F_AIR_SHARE] - means[hat, F_AIR_SHARE]))
        if means[hat, F_AIR_SHARE] < MIN_HAT_AIR_SHARE:
            labels[rest] = 1                                  # ningún grupo suena a charles (sin agudos): todo es caja
        elif timbre_gap < TIMBRE_MERGE:
            # un solo timbre: golpes fuertes y suaves (fantasma) de la misma pieza
            only = 2 if means[:, F_AIR_SHARE].mean() > -4.0 else 1
            labels[rest] = only
        else:
            labels[rest] = np.where(assign == hat, 2, 1)
        return labels

    def _hat_note(self, frame, air_db, frame_s, *, velocity, limit=None) -> NoteEvent:
        pitch, length = self._hat_kind(frame, air_db, frame_s, limit)
        t0 = frame * frame_s
        return NoteEvent(t0, t0 + length, pitch, int(np.clip(velocity, 30, 127)))

    @staticmethod
    def _fill_hats_under_snare(notes, hat_times, zone_db, frame_s) -> list[NoteEvent]:
        # Un charles justo bajo la caja queda tapado. Si los charles forman una rejilla regular, se rellenan los huecos
        # que coinciden con una caja y tienen charles a ambos lados.
        if len(hat_times) < 8:
            return []
        times = np.array(sorted(hat_times))
        gaps = np.diff(times)
        gaps = gaps[(gaps > 0.06) & (gaps < 1.0)]
        if len(gaps) < 6:
            return []
        step = float(np.median(gaps))
        if float(np.median(np.abs(gaps - step))) > 0.12 * step:
            return []                                                        # no es una rejilla regular
        out = []
        for n in notes:
            if n.pitch != SNARE:
                continue
            near = lambda x: np.any(np.abs(times - x) < 0.35 * step)
            if not near(n.start) and near(n.start - step) and near(n.start + step):
                out.append(NoteEvent(n.start, n.start + 0.05, CLOSED_HAT, 55))
        return out

    def _pick_onsets(self, flux: np.ndarray, frame_s: float) -> list[_Onset]:
        if len(flux) < 5:
            return []
        smooth = np.convolve(flux, np.array([0.25, 0.5, 0.25]), mode="same")
        top = float(np.percentile(smooth, 99.0))
        if top <= 1e-6:
            return []
        threshold = max(ONSET_REL * top / self.sensitivity, 1.5 / self.sensitivity)
        # máximo local en ±3 fotogramas (±15 ms) y por encima del umbral
        radius = 3
        padded = np.pad(smooth, radius, mode="edge")
        windows = np.lib.stride_tricks.sliding_window_view(padded, 2 * radius + 1)
        is_peak = (smooth >= windows.max(axis=1)) & (smooth > threshold)
        gap = max(1, int(round(MIN_GAP_S / frame_s)))
        picks: list[_Onset] = []
        for i in np.nonzero(is_peak)[0]:
            if picks and i - picks[-1].frame < gap:
                if smooth[i] > picks[-1].strength:
                    picks[-1] = _Onset(int(i), float(smooth[i]))
                continue
            picks.append(_Onset(int(i), float(smooth[i])))
        return picks

    @staticmethod
    def _hat_kind(frame: int, air_db: np.ndarray, frame_s: float, limit: Optional[int] = None) -> tuple[int, float]:
        # Cuánto tarda el aire en caer 15 dB desde su pico: corto = charles cerrado, largo = abierto. Se mide solo hasta
        # el siguiente golpe (`limit`, en fotogramas): si el siguiente llega antes de poder decidir, se deja cerrado.
        peak_i = frame + int(np.argmax(air_db[frame:frame + 6]))
        peak = air_db[peak_i]
        horizon = int(0.6 / frame_s)
        if limit is not None:
            horizon = min(horizon, max(1, limit - peak_i))
        tail = air_db[peak_i:peak_i + horizon]
        below = np.nonzero(tail < peak - 15.0)[0]
        if len(below):
            decay = below[0] * frame_s
        elif limit is not None and horizon < int(0.16 / frame_s):
            return CLOSED_HAT, 0.05                      # cortado por el siguiente golpe antes de poder decidir
        else:
            decay = len(tail) * frame_s
        if decay >= 0.16:
            return OPEN_HAT, float(min(0.5, decay))
        return CLOSED_HAT, 0.05
