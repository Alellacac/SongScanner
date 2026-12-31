from __future__ import annotations

# Análisis por ENCADENADO de dos separadores, sin necesitar stems reales:
#
#       mezcla ──A──▶ A[vocals, drums, bass, other] ──(other de A)──B──▶ «B sobre el resto de A»
#       mezcla ──B──▶ B[vocals, drums, bass, other] ──(other de B)──A──▶ «A sobre el resto de B»
#
# Si A extrajo bien la voz, el «other» de A no debería contener voz y B no encontrará casi nada: lo que B
# encuentra ahí es audio residual que A dejó pasar (y viceversa). Además se comparan A[s] y B[s] entre sí
# (¿se parecen las dos aproximaciones iniciales?) y si sumar a A lo que B rescata lo acerca a B.
# Salida: WAV por cada paso y un JSON (report.json) con todas las métricas, en <datos>/analysis/chain/<canción>/<A>__<B>/.

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from app.config.settings import settings
from app.core.audio.decoder import SAMPLE_RATE, decode_audio
from app.core.audio.wav import open_wav_int16, write_wav
from app.core.evaluation import metrics
from app.core.processors.separation.base import SeparationCancelled, Separator
from app.core.storage.stem_store import compute_song_id, separator_key

log = logging.getLogger(__name__)

REPORT = "report.json"
SKIP_FOR_LEAK = ("other",)


@dataclass
class ChainReport:
    song: str
    key_a: str
    key_b: str
    folder: Path
    stems: dict[str, list[str]]                          # paso -> stems que se guardaron
    metrics: dict = field(default_factory=dict)
    seconds: dict[str, float] = field(default_factory=dict)
    from_cache: dict[str, bool] = field(default_factory=dict)
    compared: list[str] = field(default_factory=list)                  # stems que se comparan (los que tienen los dos)
    merged: dict[str, list[str]] = field(default_factory=dict)         # {"A": [...], "B": [...]} fusionados en «other»

    def to_dict(self) -> dict:
        return {"song": self.song, "A": self.key_a, "B": self.key_b, "stems": self.stems,
                "compared": self.compared, "merged_into_other": self.merged,
                "metrics": self.metrics, "seconds": self.seconds, "from_cache": self.from_cache}


def _read(path: Path) -> np.ndarray:
    data = open_wav_int16(path)
    if data is not None:
        return np.asarray(data, dtype=np.float32) / 32768.0
    return decode_audio(path)


def _load_step(folder: Path) -> Optional[dict[str, np.ndarray]]:
    info = folder / "stems.json"
    if not info.is_file():
        return None
    try:
        names = json.loads(info.read_text(encoding="utf-8"))
        return {n: _read(folder / f"{n}.wav") for n in names}
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def _save_step(folder: Path, stems: dict[str, np.ndarray]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, audio in stems.items():
        write_wav(folder / f"{name}.wav", np.clip(audio, -1.0, 1.0))
    (folder / "stems.json").write_text(json.dumps(list(stems)), encoding="utf-8")


def chain_metrics(a: dict, b: dict, b_on_other_a: dict, a_on_other_b: dict, mix: np.ndarray) -> dict:
    """Todas las cifras del análisis a partir de los cuatro conjuntos de stems (puro, sin disco)."""
    shared = [s for s in a if s in b and s not in SKIP_FOR_LEAK]
    out: dict = {"leak": {"A_missed_by": {}, "B_missed_by": {}}, "agreement": {}, "refined": {}, "other_energy": {}}
    for s in shared:
        # dB de lo que el SEGUNDO modelo encuentra en el «other» del primero, respecto a lo que el primero sacó
        out["leak"]["A_missed_by"][s] = _clean(metrics.energy_ratio_db(b_on_other_a.get(s, np.zeros((1, 2))), a[s]))
        out["leak"]["B_missed_by"][s] = _clean(metrics.energy_ratio_db(a_on_other_b.get(s, np.zeros((1, 2))), b[s]))
        out["agreement"][s] = {
            "sdr_a_vs_b": _clean(metrics.sdr(b[s], a[s])),
            "si_sdr_a_vs_b": _clean(metrics.si_sdr(b[s], a[s])),
            "sdr_b_vs_a": _clean(metrics.sdr(a[s], b[s])),
            "si_sdr_b_vs_a": _clean(metrics.si_sdr(a[s], b[s])),
            "energy_a_db": _clean(metrics.rms_dbfs(a[s])), "energy_b_db": _clean(metrics.rms_dbfs(b[s])),
        }
        if s in b_on_other_a and s in a_on_other_b:
            refined_a = _sum(a[s], b_on_other_a[s])
            refined_b = _sum(b[s], a_on_other_b[s])
            before = metrics.si_sdr(b[s], a[s])
            after_a = metrics.si_sdr(b[s], refined_a)
            out["refined"][s] = {
                "a_plus_rescue_vs_b_si_sdr": _clean(after_a), "gain_db": _clean(after_a - before),
                "b_plus_rescue_vs_a_si_sdr": _clean(metrics.si_sdr(a[s], refined_b)),
                "gain_b_db": _clean(metrics.si_sdr(a[s], refined_b) - metrics.si_sdr(a[s], b[s])),
            }
    total = metrics.rms_dbfs(mix)
    out["other_energy"] = {"A_other_db_vs_mix": _clean(metrics.rms_dbfs(a["other"]) - total) if "other" in a else None,
                           "B_other_db_vs_mix": _clean(metrics.rms_dbfs(b["other"]) - total) if "other" in b else None}
    out["reconstruction_snr_db"] = {"A": _clean(metrics.reconstruction_snr(mix, a)), "B": _clean(metrics.reconstruction_snr(mix, b))}
    return out


def common_stems(a: Separator, b: Separator) -> list[str]:
    """Stems que tienen los dos modelos (sin «other»), en el orden de A."""
    return [s for s in a.stems if s in b.stems and s != "other"]


def adapt_pair(a: Separator, b: Separator) -> tuple[Separator, Separator]:
    """
    Si uno de los modelos deja elegir sus pistas (como Mega 53), tiene las de por defecto y el otro saca MENOS stems,
    pasa a sacar solo los del otro (no calcula lo que no se va a comparar, y su «other» queda equivalente al del otro).
    Si ya tiene una selección propia, o los dos son el mismo separador, no se toca.
    """
    def adapt(flexible: Separator, other: Separator) -> Separator:
        cls = type(flexible)
        if not cls.selectable_stems() or getattr(other, "id", "") == getattr(flexible, "id", None):
            return flexible
        if set(flexible.stems) - {"other"} != set(cls.default_stems):
            return flexible                                       # el usuario eligió instrumentos: se respeta
        wanted = [s for s in other.stems if s != "other"]
        if not wanted or not set(wanted) <= set(cls.selectable_stems()) or set(wanted) >= set(cls.default_stems):
            return flexible
        return flexible.with_stems(wanted)

    return adapt(a, b), adapt(b, a)


def coarsen(stems: dict[str, np.ndarray], keep: list[str]) -> tuple[dict[str, np.ndarray], list[str]]:
    """
    Reduce un resultado a los stems `keep` + «other»: lo demás (p. ej. guitarra y piano de un modelo de 6 stems)
    se suma a «other». Devuelve (resultado reducido, stems que se fusionaron en «other»).
    """
    merged = [s for s in stems if s not in keep and s != "other"]
    out = {s: stems[s] for s in keep if s in stems}
    other = stems.get("other")
    for s in merged:
        other = stems[s] if other is None else _sum(other, stems[s])
    if other is not None:
        out["other"] = other
    return out, merged


def _sum(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    n = max(len(x), len(y))
    out = np.zeros((n, 2), dtype=np.float32)
    out[:len(x)] += x
    out[:len(y)] += y
    return out


def _clean(value: float) -> Optional[float]:
    return None if value is None or (isinstance(value, float) and np.isnan(value)) else round(float(value), 2)


class ChainAnalysisService:
    def __init__(self, root: Optional[Path] = None, ffmpeg_path=None) -> None:
        self.root = Path(root) if root else settings.DATA_DIR / "analysis" / "chain"
        self.ffmpeg_path = ffmpeg_path

    def folder_for(self, song: Path, a: Separator, b: Separator) -> Path:
        a, b = adapt_pair(a, b)
        return self.root / compute_song_id(song) / f"{separator_key(a.describe())}__{separator_key(b.describe())}"

    def run(self, song: str | Path, a: Separator, b: Separator, *,
            progress: Optional[Callable[[float, str], None]] = None,
            is_cancelled: Optional[Callable[[], bool]] = None, force: bool = False) -> ChainReport:
        song = Path(song)
        say = progress or (lambda fraction, message: None)
        cancelled = is_cancelled or (lambda: False)
        a, b = adapt_pair(a, b)
        keep = common_stems(a, b)
        if not keep:
            raise ValueError(f"Los dos modelos no tienen ningún stem en común ({', '.join(a.stems)} / {', '.join(b.stems)}).")
        folder = self.folder_for(song, a, b)
        key_a, key_b = separator_key(a.describe()), separator_key(b.describe())
        say(0.0, "Decodificando la canción")
        mix = decode_audio(song, self.ffmpeg_path)
        steps = [("A", a, None), ("B", b, None), ("A_then_B", b, "A"), ("B_then_A", a, "B")]     # (carpeta, modelo, entrada = «other» de)
        results: dict[str, dict[str, np.ndarray]] = {}
        seconds: dict[str, float] = {}
        cached: dict[str, bool] = {}
        merged: dict[str, list[str]] = {}
        for index, (name, model, source) in enumerate(steps):
            if cancelled():
                raise SeparationCancelled()
            low, high = 0.05 + 0.95 * index / 4, 0.05 + 0.95 * (index + 1) / 4
            label = {"A": f"A ({key_a}) sobre la mezcla", "B": f"B ({key_b}) sobre la mezcla",
                     "A_then_B": "B sobre el «other» de A", "B_then_A": "A sobre el «other» de B"}[name]
            existing = None if force else _load_step(folder / name)
            if existing is not None:
                raw, cached[name], seconds[name] = existing, True, 0.0
                say(high, f"{label}: reutilizado")
            else:
                audio = mix if source is None else results[source]["other"]
                started = time.monotonic()
                model.prepare()
                raw = model.separate(
                    audio, SAMPLE_RATE,
                    progress=lambda f, m, lo=low, hi=high, lb=label: say(lo + (hi - lo) * f, f"{lb}: {m}"),
                    is_cancelled=cancelled)
                seconds[name] = round(time.monotonic() - started, 1)
                cached[name] = False
                _save_step(folder / name, raw)                  # en disco, todos los stems que sacó el modelo
            # Para comparar y encadenar solo se usan los stems comunes; el resto pasa a «other»
            results[name], extra = coarsen(raw, keep)
            if name in ("A", "B"):
                merged[name] = extra
        # Canción RESIDUAL de cada encadenado: lo que queda del «other» del primer modelo cuando el segundo ya ha
        # sacado sus stems. Si el segundo modelo no encuentra nada, es idéntico a ese «other».
        residuals = {}
        for name, source in (("A_then_B", "A"), ("B_then_A", "B")):
            leftover = results[source]["other"] - sum((results[name][s] for s in keep if s in results[name]),
                                                      np.zeros_like(results[source]["other"]))
            residuals[name] = leftover.astype(np.float32)
            write_wav(folder / f"residual_{name.replace('_then_', '_luego_')}.wav", np.clip(residuals[name], -1.0, 1.0))
        report = ChainReport(song.name, key_a, key_b, folder, {k: list(v) for k, v in results.items()},
                             chain_metrics(results["A"], results["B"], results["A_then_B"], results["B_then_A"], mix),
                             seconds, cached, compared=keep, merged=merged)
        total_db = metrics.rms_dbfs(mix)
        report.metrics["residual_vs_mix_db"] = {name: _clean(metrics.rms_dbfs(r) - total_db) for name, r in residuals.items()}
        folder.mkdir(parents=True, exist_ok=True)
        (folder / REPORT).write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        say(1.0, "Listo")
        return report


def leak_label(db) -> str:
    """Lectura rápida de un audio residual en dB (orientativa, no un estándar)."""
    if not isinstance(db, (int, float)):
        return ""
    if db < -40:
        return "despreciable"
    if db < -25:
        return "muy tenue"
    if db < -15:
        return "se oye solo"
    return "relevante"


def _mmss(seconds) -> str:
    seconds = int(round(seconds or 0))
    return f"{seconds // 60}:{seconds % 60:02d}"


def format_chain_report(report: ChainReport) -> list[str]:
    """Texto legible (para la terminal y para la ventana). Cada bloque dice qué compara y cómo leerlo."""
    m = report.metrics
    bar = "─" * 76

    def cell(value, width=8, signed=False):
        if not isinstance(value, (int, float)):
            return f"{'--':>{width}}"
        value = 0.0 if abs(value) < 0.05 else value                      # evita «-0.0»
        return f"{value:>+{width}.1f}" if signed else f"{value:>{width}.1f}"

    lines = [f"Análisis encadenado de «{report.song}»", bar,
             f"  A = {report.key_a}      (1.er modelo)",
             f"  B = {report.key_b}      (2.º modelo)"]
    if report.compared:
        lines.append(f"  Stems comparados (los que tienen los dos): {', '.join(report.compared)}")
        for name, extra in report.merged.items():
            if extra:
                lines.append(f"  {name} también separó {', '.join(extra)}: se suma a su «other» (así es equivalente al del otro)")
    if report.seconds:
        names = {"A": "A", "B": "B", "A_then_B": "B sobre el other de A", "B_then_A": "A sobre el other de B"}
        parts = [f"{names.get(k, k)} {'(caché)' if report.from_cache.get(k) else _mmss(v)}" for k, v in report.seconds.items()]
        lines.append("  Tiempos: " + " · ".join(parts))

    # 1) residual -----------------------------------------------------------------------------------------
    lines += ["", "1) Audio residual: ¿qué se le escapó a cada modelo?", bar,
              "   Se pasa el «other» de un modelo al otro: lo que halla ahí es audio que el 1.º dejó sin sacar. "
              "Valor = energía de lo hallado frente al stem del 1.º (dB). MÁS NEGATIVO = MEJOR.",
              "   Referencias: -40 dB = 0,01 % de energía · -30 = 0,1 % · -20 = 1 % · -10 = 10 % · 0 = tanto como el stem.",
              f"   {'stem':<9}{'A dejó pasar':>14}  {'lectura':<13}{'B dejó pasar':>14}  {'lectura':<13}"]
    for s in m["leak"]["A_missed_by"]:
        a_db, b_db = m["leak"]["A_missed_by"][s], m["leak"]["B_missed_by"][s]
        lines.append(f"   {s:<9}{cell(a_db, 14)}  {leak_label(a_db):<13}{cell(b_db, 14)}  {leak_label(b_db):<13}")
    lines += ["   «A dejó pasar» = lo que B halla en el «other» de A.",
              "   «B dejó pasar» = lo que A halla en el «other» de B."]

    # 2) acuerdo ------------------------------------------------------------------------------------------
    lines += ["", "2) Acuerdo entre las dos aproximaciones iniciales (A[stem] frente a B[stem])", bar,
              "   Sin ground truth: mide cuánto se PARECEN, no cuál acierta. MÁS ALTO = más parecidos "
              "(0 dB = la diferencia entre ambos es tan grande como el stem).",
              "   Se calcula en los dos sentidos: A vs B (B hace de referencia y A de estimación) y B vs A (al revés).",
              f"   {'stem':<9}{'SDR A vs B':>11}{'SDR B vs A':>12}{'SI-SDR A/B':>12}{'SI-SDR B/A':>12}{'diferencia':>12}",
              f"   {'':<9}{'(dB)':>11}{'(dB)':>12}{'(dB)':>12}{'(dB)':>12}{'(% energía)':>12}"]
    for s, v in m["agreement"].items():
        sdr_ab = v.get("sdr_a_vs_b")
        diff = f"{100 * 10 ** (-sdr_ab / 10):.1f}" if isinstance(sdr_ab, (int, float)) else "--"
        lines.append(f"   {s:<9}{cell(sdr_ab, 11)}{cell(v.get('sdr_b_vs_a'), 12)}{cell(v.get('si_sdr_a_vs_b'), 12)}"
                     f"{cell(v.get('si_sdr_b_vs_a'), 12)}{diff:>12}")
    lines += ["   SI-SDR ignora diferencias de volumen.",
              "   «diferencia» = energía de (B - A) como % de la energía de B."]
    lines += ["", f"   {'nivel (dBFS)':<14}" + "".join(f"{s:>10}" for s in m["agreement"])]
    lines.append(f"   {'  A':<14}" + "".join(cell(v["energy_a_db"], 10) for v in m["agreement"].values()))
    lines.append(f"   {'  B':<14}" + "".join(cell(v["energy_b_db"], 10) for v in m["agreement"].values()))

    # 3) rescate ------------------------------------------------------------------------------------------
    if m["refined"]:
        lines += ["", "3) Si a un modelo se le suma lo que el otro rescata, ¿se parece más al otro?", bar,
                  "   «A + resto de B» = A más lo que B halló en el other de A, comparado con B (y al revés). "
                  "Cambio de SI-SDR en dB: + = se acerca · 0,0 = lo rescatado es tan poco que no cambia nada.",
                  f"   {'stem':<9}{'A + resto de B':>16}{'B + resto de A':>16}"]
        for s, v in m["refined"].items():
            lines.append(f"   {s:<9}{cell(v.get('gain_db'), 16, True)}{cell(v.get('gain_b_db'), 16, True)}")

    # 4) resumen ------------------------------------------------------------------------------------------
    oe, rec = m["other_energy"], m["reconstruction_snr_db"]
    lines += ["", "4) Resumen general", bar,
              f"   «other» respecto a la mezcla (dB):               A {cell(oe['A_other_db_vs_mix'], 6)}    B {cell(oe['B_other_db_vs_mix'], 6)}",
              f"   Los stems suman la mezcla (SNR en dB, 100=exacto): A {cell(rec['A'], 6)}    B {cell(rec['B'], 6)}"]
    rv = m.get("residual_vs_mix_db")
    if rv:
        lines += [f"   Canción residual tras encadenar (dB vs mezcla):   A→B {cell(rv.get('A_then_B'), 6)}    B→A {cell(rv.get('B_then_A'), 6)}",
                  "     guardada como residual_A_luego_B.wav y residual_B_luego_A.wav"]
    lines += ["", f"  Archivos y report.json en: {report.folder}"]
    return _wrap_long(lines)


def _wrap_long(lines: list[str], width: int = 80) -> list[str]:
    """Las frases explicativas se parten a `width` columnas (la terminal por defecto es de 80); las tablas ya caben."""
    import textwrap
    out: list[str] = []
    for line in lines:
        if len(line) <= width or line.lstrip().startswith("Archivos"):
            out.append(line)
            continue
        indent = len(line) - len(line.lstrip())
        pieces = textwrap.wrap(line.strip(), width - indent - 2, break_long_words=False)
        out.append(" " * indent + pieces[0])
        out.extend(" " * (indent + 2) + piece for piece in pieces[1:])
    return out
