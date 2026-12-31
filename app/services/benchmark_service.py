from __future__ import annotations

# Evaluación de un separador contra GROUND TRUTH (stems reales) en varias canciones: SDR, SIR, SAR, «dB capturados»...
# Los stems separados se guardan para poder retomar una evaluación interrumpida:
#     <datos>/benchmarks/<dataset>/<separador>/<canción>/<stem>.wav     y  report.json / report.csv al terminar.
# Las cifras NO son las de museval (ver app.core.evaluation.metrics); con museval instalado se añade su SDR (opcional, lento).

import csv
import json
import logging
import statistics
import threading
import time
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from app.config.settings import settings
from app.core.audio.decoder import SAMPLE_RATE, decode_audio
from app.core.audio.wav import open_wav_int16, write_wav
from app.core.evaluation import metrics
from app.core.evaluation.datasets import DatasetTrack, discover_dataset, ground_truth
from app.core.processors.separation.base import SeparationCancelled, Separator
from app.core.storage.stem_store import separator_key

log = logging.getLogger(__name__)

METRIC_KEYS = ("sdr", "sir", "sar", "captured_db", "sdr_simple", "si_sdr", "sdr_median_1s",
               "museval_sdr", "museval_sir", "museval_sar")          # museval: vacías si no se calculó


@dataclass
class TrackResult:
    name: str
    seconds_audio: float
    seconds_separation: float
    stems: dict[str, dict[str, Optional[float]]]


@dataclass
class BenchmarkReport:
    dataset: str
    separator: str
    folder: Path
    tracks: list[TrackResult] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    title: str = ""                                      # nombre legible («SCNet (Batería) → Mega 53»)

    def to_dict(self) -> dict:
        return {"dataset": self.dataset, "separator": self.separator, "title": self.title or self.separator,
                "summary": self.summary,
                "tracks": [{"name": t.name, "seconds_audio": t.seconds_audio, "seconds_separation": t.seconds_separation,
                            "stems": t.stems} for t in self.tracks]}


@dataclass
class Estimate:
    tracks: int
    audio_seconds: float
    rtf: float
    seconds: float

    def describe(self) -> str:
        return (f"{self.tracks} canciones, {self.audio_seconds / 3600:.2f} h de audio · velocidad medida "
                f"{self.rtf:.2f}× la duración · tiempo estimado ≈ {format_duration(self.seconds)} (solo separar; "
                "calcular las métricas añade un 5–15 %)")


def format_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    if seconds < 90:
        return f"{seconds} s"
    if seconds < 5400:
        return f"{seconds // 60} min"
    return f"{seconds / 3600:.1f} h"


def _clean(value) -> Optional[float]:
    # None también para ±inf: museval puede dar inf en tramos raros y json.dumps escribiría «Infinity» (JSON no válido)
    return None if value is None or not np.isfinite(value) else round(float(value), 2)


def _read_wav(path: Path) -> np.ndarray:
    data = open_wav_int16(path)
    return np.asarray(data, dtype=np.float32) / 32768.0 if data is not None else decode_audio(path)


def score_track(estimates: dict[str, np.ndarray], truth: dict[str, np.ndarray], use_museval: bool = False) -> dict:
    """Métricas de cada stem que existe a la vez en la estimación y en el ground truth."""
    out: dict[str, dict] = {}
    for stem, estimate in estimates.items():
        if stem not in truth:
            continue
        ref = truth[stem]
        decomposition = metrics.bss_decomposition(truth, estimate, stem)
        out[stem] = {
            **{k: _clean(v) for k, v in decomposition.items()},
            "sdr_simple": _clean(metrics.sdr(ref, estimate)),
            "si_sdr": _clean(metrics.si_sdr(ref, estimate)),
            "sdr_median_1s": _clean(metrics.segment_median_sdr(ref, estimate)),
        }
    if use_museval:
        out = _add_museval(out, estimates, truth)
    return out


_museval_lock = threading.Lock()


def _import_museval():
    """
    Importa museval. museval -> musdb -> stempeg, y stempeg, NADA MÁS IMPORTARSE, exige `ffmpeg` y `ffprobe` en el
    PATH (shutil.which) o lanza RuntimeError. SongScanner solo lleva ffmpeg en vendor/ffmpeg (ffprobe no se usa ni
    se distribuye) y museval.evaluate no los llama nunca (solo numpy/scipy), así que durante el import se le
    indica nuestro ffmpeg para los dos nombres. Lanza ImportError si museval no está instalado.
    """
    import sys
    if "museval" in sys.modules:
        return sys.modules["museval"]
    import shutil
    from app.core.audio.decoder import resolve_ffmpeg_path
    with _museval_lock:                                   # el parche de shutil.which es global: un import a la vez
        try:
            ffmpeg = resolve_ffmpeg_path()
        except FileNotFoundError:
            ffmpeg = None
        real_which = shutil.which

        def which(cmd, *args, **kwargs):
            found = real_which(cmd, *args, **kwargs)
            return found or (ffmpeg if cmd in ("ffmpeg", "ffprobe") else None)

        shutil.which = which
        try:
            import museval
        finally:
            shutil.which = real_which
    return museval


def _museval_inputs(estimates: dict, truth: dict) -> tuple[list[str], np.ndarray, np.ndarray]:
    """Stems que museval puede evaluar y sus matrices (nsrc, frames, 2). museval rechaza con ValueError una fuente
    TOTALMENTE en silencio (de referencia o estimada) y exige formas idénticas, así que se filtran y recortan aquí."""
    names = []
    for s in truth:
        if s not in estimates:
            continue
        ref, est = np.asarray(truth[s]), np.asarray(estimates[s])
        if ref.ndim != 2 or est.ndim != 2 or ref.shape[1] != est.shape[1]:
            log.warning("museval: se omite «%s» (formas %s y %s)", s, ref.shape, est.shape)
            continue
        if not np.any(ref) or not np.any(est):
            log.info("museval: se omite «%s» (stem en silencio)", s)
            continue
        names.append(s)
    if not names:
        return [], np.empty(0), np.empty(0)
    n = min(min(len(truth[s]), len(estimates[s])) for s in names)
    refs = np.stack([truth[s][:n] for s in names]).astype(np.float32)
    ests = np.stack([estimates[s][:n] for s in names]).astype(np.float32)
    return names, refs, ests


def _add_museval(scores: dict, estimates: dict, truth: dict) -> dict:
    """Añade el SDR/SIR/SAR de museval. Si no se puede (no instalado, sin stems válidos, sin memoria...) se avisa en
    el log y la canción se queda con las métricas propias: nunca tumba la evaluación entera."""
    try:
        museval = _import_museval()
    except ImportError:
        return scores
    except Exception:                                     # p. ej. el RuntimeError de stempeg
        log.exception("No se ha podido cargar museval: se continúa sin su SDR")
        return scores
    names, refs, ests = _museval_inputs(estimates, truth)
    if not names:
        return scores
    try:
        sdr, _isr, sir, sar = museval.evaluate(refs, ests, win=SAMPLE_RATE, hop=SAMPLE_RATE)
    except MemoryError:
        log.error("museval: sin memoria para %d stems de %.0f s; se continúa sin su SDR",
                  len(names), refs.shape[1] / SAMPLE_RATE)
        return scores
    except (ValueError, np.linalg.LinAlgError) as exc:
        log.warning("museval no ha podido evaluar esta canción: %s", exc)
        return scores
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)     # nanmedian de un stem con todas las ventanas en silencio
        for i, s in enumerate(names):
            scores[s]["museval_sdr"] = _clean(float(np.nanmedian(sdr[i])))
            scores[s]["museval_sir"] = _clean(float(np.nanmedian(sir[i])))
            scores[s]["museval_sar"] = _clean(float(np.nanmedian(sar[i])))
    return scores


def summarize(tracks: list[TrackResult]) -> dict:
    stems = sorted({s for t in tracks for s in t.stems})
    summary: dict = {"tracks": len(tracks), "stems": {}}
    for s in stems:
        entry = {}
        keys = sorted({k for t in tracks for k in t.stems.get(s, {})})
        for k in keys:
            values = [t.stems[s][k] for t in tracks if s in t.stems and t.stems[s].get(k) is not None]
            if values:
                entry[k] = {"mean": round(statistics.fmean(values), 2), "median": round(statistics.median(values), 2)}
        summary["stems"][s] = entry
    audio = sum(t.seconds_audio for t in tracks)
    spent = sum(t.seconds_separation for t in tracks)
    summary["audio_seconds"] = round(audio, 1)
    summary["separation_seconds"] = round(spent, 1)
    summary["rtf"] = round(spent / audio, 3) if audio else None
    return summary


class BenchmarkService:
    def __init__(self, root: Optional[Path] = None, ffmpeg_path=None) -> None:
        self.root = Path(root) if root else settings.DATA_DIR / "benchmarks"
        self.ffmpeg_path = ffmpeg_path

    def _decode(self, path: Path) -> np.ndarray:
        return decode_audio(path, self.ffmpeg_path)

    def folder_for(self, dataset_root: Path, separator: Separator) -> Path:
        return self.root / (Path(dataset_root).resolve().name or "dataset") / separator_key(separator.describe())

    def estimate(self, dataset_root: str | Path, separator: Separator, *, limit: Optional[int] = None,
                 calibration_seconds: float = 20.0) -> Estimate:
        """Mide la velocidad real de ESTE equipo con un trozo de la primera canción y extrapola al total."""
        tracks = discover_dataset(dataset_root, limit)
        if not tracks:
            raise ValueError("No se encontraron canciones con ground truth en esa carpeta.")
        from app.core.audio.decoder import probe_duration
        durations = [probe_duration(t.mixture, self.ffmpeg_path) or 0.0 for t in tracks]
        mix = self._decode(tracks[0].mixture)
        clip = mix[: int(calibration_seconds * SAMPLE_RATE)]
        separator.prepare()                                    # la carga del modelo no cuenta para la velocidad
        started = time.perf_counter()                          # monotonic() en Windows solo tiene ~15 ms de resolución
        separator.separate(clip, SAMPLE_RATE)
        elapsed = max(time.perf_counter() - started, 1e-6)     # nunca 0: un separador muy rápido no debe estimar 0 s
        rtf = elapsed / (len(clip) / SAMPLE_RATE)
        total = float(sum(durations))
        return Estimate(len(tracks), total, rtf, rtf * total)

    def run(self, dataset_root: str | Path, separator: Separator, *, limit: Optional[int] = None,
            progress: Optional[Callable[[float, str], None]] = None,
            is_cancelled: Optional[Callable[[], bool]] = None, use_museval: bool = False,
            force: bool = False) -> BenchmarkReport:
        tracks = discover_dataset(dataset_root, limit)
        if not tracks:
            raise ValueError("No se encontraron canciones con ground truth en esa carpeta.")
        say = progress or (lambda fraction, message: None)
        cancelled = is_cancelled or (lambda: False)
        folder = self.folder_for(Path(dataset_root), separator)
        report = BenchmarkReport(Path(dataset_root).resolve().name, separator_key(separator.describe()), folder,
                                 title=separator.display_name)
        separator.prepare()
        for index, track in enumerate(tracks):
            if cancelled():
                raise SeparationCancelled()
            low, high = index / len(tracks), (index + 1) / len(tracks)
            say(low, f"[{index + 1}/{len(tracks)}] {track.name}")
            result = self._one(track, separator, folder / track.name, use_museval, force,
                               lambda f, m, lo=low, hi=high, n=track.name: say(lo + (hi - lo) * f * 0.9, f"[{index + 1}/{len(tracks)}] {n}: {m}"),
                               cancelled)
            report.tracks.append(result)
            self._write(report)                                # tras cada canción: una interrupción no pierde lo hecho
        report.summary = summarize(report.tracks)
        self._write(report)
        say(1.0, "Listo")
        return report

    def _one(self, track: DatasetTrack, separator: Separator, folder: Path, use_museval: bool, force: bool,
             progress, cancelled) -> TrackResult:
        names_file = folder / "stems.json"
        mix = self._decode(track.mixture)
        seconds_audio = len(mix) / SAMPLE_RATE
        estimates, spent = None, 0.0
        if names_file.is_file() and not force:
            try:
                estimates = {n: _read_wav(folder / f"{n}.wav") for n in json.loads(names_file.read_text(encoding="utf-8"))}
                spent = json.loads((folder / "time.json").read_text(encoding="utf-8")).get("seconds", 0.0)
            except (OSError, ValueError, TypeError, AttributeError):          # caché dañada: se vuelve a separar
                estimates = None
        if estimates is None:
            started = time.monotonic()
            estimates = separator.separate(mix, SAMPLE_RATE, progress=progress, is_cancelled=cancelled)
            spent = time.monotonic() - started
            folder.mkdir(parents=True, exist_ok=True)
            for n, audio in estimates.items():
                # borrar antes de escribir: si la biblioteca tiene un enlace duro a este WAV (evaluación guardada,
                # app/core/storage/evaluation_store.py), se queda con el suyo en vez de verlo sobrescrito
                (folder / f"{n}.wav").unlink(missing_ok=True)
                write_wav(folder / f"{n}.wav", np.clip(audio, -1.0, 1.0))
            names_file.write_text(json.dumps(list(estimates)), encoding="utf-8")
            (folder / "time.json").write_text(json.dumps({"seconds": round(spent, 2)}), encoding="utf-8")
        truth = ground_truth(track, tuple(estimates), self._decode, SAMPLE_RATE, frames=len(mix))
        return TrackResult(track.name, round(seconds_audio, 1), round(spent, 1), score_track(estimates, truth, use_museval))

    def _write(self, report: BenchmarkReport) -> None:
        report.folder.mkdir(parents=True, exist_ok=True)
        data = report.to_dict()
        if not data["summary"]:
            data["summary"] = summarize(report.tracks)
        (report.folder / "report.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        with open(report.folder / "report.csv", "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["track", "stem", *METRIC_KEYS])
            for t in report.tracks:
                for stem, values in t.stems.items():
                    writer.writerow([t.name, stem, *[values.get(k) for k in METRIC_KEYS]])


def format_benchmark_report(report: BenchmarkReport) -> list[str]:
    s = report.summary or summarize(report.tracks)
    lines = [f"Evaluación de {report.separator} en «{report.dataset}»: {s['tracks']} canciones · velocidad {s.get('rtf')}× la duración",
             "  Mediana entre canciones (media entre paréntesis). SDR/SIR/SAR: tipo BSS-Eval sin filtros (NO museval).",
             f"  {'stem':<12}{'SDR':>14}{'SIR':>14}{'SAR':>14}{'capturado':>14}{'SDR mediano 1s':>18}"]

    def pair(entry, key):
        v = entry.get(key)
        return f"{v['median']:>7.1f} ({v['mean']:>4.1f})" if v else f"{'--':>14}"

    for stem, entry in s["stems"].items():
        lines.append(f"  {stem:<12}{pair(entry, 'sdr'):>14}{pair(entry, 'sir'):>14}{pair(entry, 'sar'):>14}"
                     f"{pair(entry, 'captured_db'):>14}{pair(entry, 'sdr_median_1s'):>18}")
    lines.append("  «capturado»: nivel del stem real que recupera la estimación (0 dB = todo; -3 dB ≈ la mitad de la energía)")
    lines.append(f"  Informe completo: {report.folder / 'report.json'}   ·   tabla: {report.folder / 'report.csv'}")
    return lines
