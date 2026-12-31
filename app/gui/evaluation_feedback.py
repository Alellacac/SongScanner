from __future__ import annotations

# Lectura rápida de los informes de evaluación: para cada medida, el VALOR medido y el RANGO NORMAL, con un
# nivel (bien / algo por debajo / claramente por debajo), y la COMPARATIVA entre varios modelos (quién gana en
# cada pista y por cuánto). Solo LEE los informes del backend (BenchmarkReport); no calcula métricas nuevas.
#
# Los rangos son ORIENTATIVOS y se ajustan aquí:
#   * SDR por pista: de lo que da un modelo ligero (Spleeter) a lo que da uno actual (SCNet) en MUSDB18.
#   * SIR / SAR / capturado / residuos: rangos habituales con esos mismos modelos.
# Las cifras del backend son tipo BSS-Eval sin filtros (no son las de museval), así que sirven para comparar
# modelos entre sí en este equipo, no para compararlas al decimal con las de un artículo.

from dataclasses import dataclass
from typing import Iterable, Optional

from app.gui.i18n import stem_name, translate

GOOD, OK, BAD, INFO = "good", "ok", "bad", "info"

# (mínimo normal, máximo normal) en dB
SDR_NORMAL = {"vocals": (6.0, 9.0), "drums": (6.0, 10.0), "bass": (5.0, 10.0), "other": (4.0, 6.5)}
SDR_NORMAL_DEFAULT = (3.0, 8.0)            # pistas sin referencia publicada (guitarra, piano…)
SIR_NORMAL = (10.0, 20.0)                  # cuánto se cuelan los demás instrumentos
SAR_NORMAL = (5.0, 12.0)                   # artefactos (sonido metálico, burbujeo)
CAPTURED_NORMAL = -1.5                     # dB respecto al stem real; 0 = lo recupera todo, -3 ≈ la mitad
MARGIN = 2.0                               # hasta cuánto por debajo del mínimo cuenta como «algo por debajo»
EQUIVALENT_DB = 2.0                        # diferencia entre modelos por debajo de la cual se consideran iguales


@dataclass(frozen=True)
class Reading:
    level: str          # GOOD / OK / BAD / INFO
    label: str          # «Voz · SDR»
    value: str          # «8.5 dB»
    normal: str         # «6 – 9 dB»


def _median(entry: dict, key: str) -> Optional[float]:
    value = entry.get(key)
    return value.get("median") if isinstance(value, dict) else None


def level_for(value: float, minimum: float, margin: float = MARGIN) -> str:
    """Más alto es mejor: bien si llega al mínimo normal, «algo por debajo» hasta `margin` dB menos."""
    if value >= minimum:
        return GOOD
    return OK if value >= minimum - margin else BAD


def level_below(value: float, good: float, ok: float) -> str:
    """Más bajo es mejor (residuos)."""
    if value < good:
        return GOOD
    return OK if value < ok else BAD


def _db(value: float, signed: bool = False) -> str:
    return f"{value:+.1f} dB" if signed else f"{value:.1f} dB"


def _range(low: float, high: float) -> str:
    return f"{low:g} – {high:g} dB"


def sdr_normal(stem: str) -> tuple[float, float]:
    return SDR_NORMAL.get(stem, SDR_NORMAL_DEFAULT)


def normal_band(stem: str, key: str) -> Optional[tuple[float, float]]:
    """Rango normal de una medida para dibujarlo en los gráficos (None si la medida no tiene)."""
    if key in ("sdr", "museval_sdr", "si_sdr"):
        return sdr_normal(stem)
    if key in ("sir", "museval_sir"):
        return SIR_NORMAL
    if key in ("sar", "museval_sar"):
        return SAR_NORMAL
    if key == "captured_db":
        return (CAPTURED_NORMAL, 0.0)
    return None


def mean_band(stems: list[str], key: str) -> Optional[tuple[float, float]]:
    """Rango normal de la media de varias pistas (media de los rangos)."""
    bands = [b for b in (normal_band(s, key) for s in stems) if b]
    if not bands:
        return None
    return (sum(b[0] for b in bands) / len(bands), sum(b[1] for b in bands) / len(bands))


def _selected(stems: Iterable[str], only: Optional[Iterable[str]]) -> list[str]:
    wanted = set(only) if only else None
    return [s for s in stems if wanted is None or s in wanted]


# ------------------------------------------------------------------------------- contra ground truth

def benchmark_rows(summary: dict, only: Optional[Iterable[str]] = None) -> tuple[list[str], list[list[str]]]:
    """Tabla de resultados: una fila por pista con las medianas entre canciones."""
    stems = summary.get("stems", {})
    keys = ["sdr", "sir", "sar", "captured_db"]
    headers = [translate("Evaluation", "Pista"), "SDR", "SIR", "SAR", translate("Evaluation", "Capturado")]
    if has_museval(summary):                              # se calculó también museval
        keys += ["museval_sdr", "museval_sir", "museval_sar"]
        headers += [metric_label(k) for k in ("museval_sdr", "museval_sir", "museval_sar")]
    headers.append(translate("Evaluation", "SDR normal"))
    rows = []
    for stem in _selected(stems, only):
        cells = [stem_name(stem)]
        for key in keys:
            value = _median(stems[stem], key)
            cells.append("--" if value is None else _db(value))
        cells.append(_range(*sdr_normal(stem)))
        rows.append(cells)
    return headers, rows


def has_museval(summary: dict) -> bool:
    return any(_median(entry, "museval_sdr") is not None for entry in (summary.get("stems") or {}).values())


def benchmark_readings(summary: dict, only: Optional[Iterable[str]] = None) -> list[Reading]:
    out: list[Reading] = []
    stems = summary.get("stems", {})
    for stem in _selected(stems, only):
        entry, name = stems[stem], stem_name(stem)
        sdr, sir, sar, captured = (_median(entry, k) for k in ("sdr", "sir", "sar", "captured_db"))
        if sdr is not None:
            low, high = sdr_normal(stem)
            out.append(Reading(level_for(sdr, low), f"{name} · SDR", _db(sdr), _range(low, high)))
        if sir is not None:
            out.append(Reading(level_for(sir, SIR_NORMAL[0], 5.0), f"{name} · SIR", _db(sir), _range(*SIR_NORMAL)))
        if sar is not None:
            out.append(Reading(level_for(sar, SAR_NORMAL[0]), f"{name} · SAR", _db(sar), _range(*SAR_NORMAL)))
        museval_sdr = _median(entry, "museval_sdr")
        if museval_sdr is not None:
            low, high = sdr_normal(stem)
            out.append(Reading(level_for(museval_sdr, low), translate("Evaluation", "{0} · SDR museval").format(name),
                               _db(museval_sdr), _range(low, high)))
        if captured is not None:
            out.append(Reading(level_for(captured, CAPTURED_NORMAL, 1.5),
                               translate("Evaluation", "{0} · capturado").format(name), _db(captured),
                               f"≥ {CAPTURED_NORMAL:g} dB"))
    values = [v for v in (_median(stems[s], "sdr") for s in _selected(stems, only)) if v is not None]
    if values:
        mean = sum(values) / len(values)
        out.insert(0, Reading(level_for(mean, 5.0), translate("Evaluation", "SDR medio de las pistas"), _db(mean),
                              "5 – 9 dB"))
    rtf = summary.get("rtf")
    if rtf:
        out.append(Reading(INFO, translate("Evaluation", "Velocidad (tiempo / duración)"), f"{rtf:.2f}×",
                           translate("Evaluation", "< 1× = más rápido que la canción")))
    return out


# ------------------------------------------------------------------------------- comparar varios modelos

# Medidas que se pueden comparar: (clave en el informe, nombre). Más alto = mejor en todas.
METRICS = (("sdr", "SDR"), ("sir", "SIR"), ("sar", "SAR"), ("captured_db", "Capturado"),
           ("museval_sdr", "SDR museval"), ("museval_sir", "SIR museval"), ("museval_sar", "SAR museval"),
           ("si_sdr", "SI-SDR"))


def metric_label(key: str) -> str:
    names = {"captured_db": translate("Evaluation", "Capturado"), "museval_sdr": translate("Evaluation", "SDR museval"),
             "museval_sir": translate("Evaluation", "SIR museval"), "museval_sar": translate("Evaluation", "SAR museval")}
    return names.get(key, dict(METRICS).get(key, key))


def is_museval(key: str) -> bool:
    return key.startswith("museval_")


def without_metric(results: list[tuple[str, dict]], key: str) -> list[str]:
    """Modelos que no tienen esa medida en ninguna pista (p. ej. evaluados sin museval)."""
    return [name for name, summary in results
            if all(metric_value(summary, s, key) is None for s in summary.get("stems") or {})]


def available_metrics(summaries: Iterable[dict]) -> list[str]:
    """Las medidas que tiene al menos un informe (museval solo si se calculó)."""
    present = {k for summary in summaries for entry in (summary.get("stems") or {}).values() for k in entry}
    return [key for key, _name in METRICS if key in present]


def metric_value(summary: dict, stem: str, key: str) -> Optional[float]:
    return _median((summary.get("stems") or {}).get(stem, {}), key)


def common_stems(summaries: list[dict], only: Optional[Iterable[str]] = None) -> list[str]:
    """Pistas que aparecen en algún informe (en orden de aparición), filtradas por `only`."""
    names: list[str] = []
    for summary in summaries:
        for stem in summary.get("stems") or {}:
            if stem not in names:
                names.append(stem)
    return _selected(names, only)


def mean_metric(summary: dict, key: str, only: Optional[Iterable[str]] = None) -> Optional[float]:
    values = [v for v in (metric_value(summary, s, key) for s in _selected(summary.get("stems") or {}, only))
              if v is not None]
    return sum(values) / len(values) if values else None


def compare_rows(results: list[tuple[str, dict]], key: str, only: Optional[Iterable[str]] = None
                 ) -> tuple[list[str], list[list[str]], list[Optional[int]]]:
    """
    Tabla comparativa: una fila por pista (y una de media), una columna por modelo y la columna «Mejor».
    Devuelve también, por fila, el índice del modelo ganador (None si empatan o no hay datos) para resaltarlo.
    """
    headers = [translate("Evaluation", "Pista"), *[name for name, _s in results], translate("Evaluation", "Mejor")]
    rows, winners = [], []
    summaries = [summary for _n, summary in results]
    missing = translate("Evaluation", "sin museval") if is_museval(key) else "--"
    for stem in common_stems(summaries, only):
        values = [metric_value(summary, stem, key) for summary in summaries]
        winner = _winner(values)
        rows.append([stem_name(stem), *[missing if v is None else _db(v) for v in values],
                     _winner_label(results, winner, values)])
        winners.append(winner)
    means = [mean_metric(summary, key, only) for summary in summaries]
    if any(v is not None for v in means):
        winner = _winner(means)
        rows.append([translate("Evaluation", "Media"), *[missing if v is None else _db(v) for v in means],
                     _winner_label(results, winner, means)])
        winners.append(winner)
    return headers, rows, winners


def _winner(values: list[Optional[float]]) -> Optional[int]:
    """Índice del mejor si supera al segundo en al menos EQUIVALENT_DB; None si empatan o falta uno."""
    present = sorted(((v, i) for i, v in enumerate(values) if v is not None), reverse=True)
    if len(present) < 2:
        return present[0][1] if len(present) == 1 and len(values) == 1 else None
    (best, index), (second, _j) = present[0], present[1]
    return index if best - second >= EQUIVALENT_DB else None


def _winner_label(results, winner: Optional[int], values: list[Optional[float]]) -> str:
    if len(results) < 2:
        return ""
    if winner is None:
        return "≈" if sum(v is not None for v in values) >= 2 else "--"
    return results[winner][0]


def wins(results: list[tuple[str, dict]], key: str, only: Optional[Iterable[str]] = None) -> list[tuple[str, int]]:
    """Cuántas pistas gana cada modelo (los empates no cuentan). Para el gráfico de pastel.
    Una pista en la que a algún modelo le falta la medida no cuenta (ni como victoria ni como empate)."""
    counts = {name: 0 for name, _s in results}
    summaries = [summary for _n, summary in results]
    ties = 0
    for stem in common_stems(summaries, only):
        values = [metric_value(summary, stem, key) for summary in summaries]
        if None in values:
            continue
        winner = _winner(values)
        if winner is None:
            ties += 1
        else:
            counts[results[winner][0]] += 1
    out = list(counts.items())
    if ties:
        out.append((translate("Evaluation", "Empate"), ties))
    return out


def verdicts(results: list[tuple[str, dict]], key: str, only: Optional[Iterable[str]] = None) -> list[str]:
    """Frases cortas: «SCNet es mejor que Mega 53 en Voz (+1.4 dB de SDR)», empates, media y velocidad."""
    if len(results) < 2:
        return []
    label = metric_label(key)
    summaries = [summary for _n, summary in results]
    out = [translate("Evaluation", "{0} no tiene evaluación de museval").format(name)
           for name in (without_metric(results, key) if is_museval(key) else [])]
    for stem in common_stems(summaries, only):
        values = [metric_value(summary, stem, key) for summary in summaries]
        ranked = sorted(((v, i) for i, v in enumerate(values) if v is not None), reverse=True)
        if len(ranked) < 2:
            continue
        (best, i), (second, j) = ranked[0], ranked[1]
        if best - second >= EQUIVALENT_DB:
            out.append(translate("Evaluation", "{0} es mejor que {1} en {2} (+{3:.1f} dB de {4})").format(
                results[i][0], results[j][0], stem_name(stem), best - second, label))
        else:
            out.append(translate("Evaluation", "{0}: {1} y {2} quedan parecidos (diferencia de {3:.1f} dB)").format(
                stem_name(stem), results[i][0], results[j][0], best - second))
    means = [(mean_metric(summary, key, only), name) for name, summary in results]
    means = sorted((m, n) for m, n in means if m is not None)
    if len(means) >= 2:
        out.append(translate("Evaluation", "En conjunto ({0} medio): {1} con {2:.1f} dB").format(label, means[-1][1], means[-1][0]))
    speeds = sorted((summary.get("rtf"), name) for name, summary in results if summary.get("rtf"))
    if len(speeds) >= 2 and speeds[0][0] > 0:
        factor = speeds[-1][0] / speeds[0][0]
        if factor >= 1.2:
            out.append(translate("Evaluation", "{0} es {1:.1f}× más rápido que {2}").format(speeds[0][1], factor, speeds[-1][1]))
    return out


def level_counts(summary: dict, only: Optional[Iterable[str]] = None) -> list[tuple[str, int]]:
    """Cuántas medidas de la lectura rápida salen bien / algo por debajo / por debajo (gráfico de pastel)."""
    counts = {GOOD: 0, OK: 0, BAD: 0}
    for reading in benchmark_readings(summary, only):
        if reading.level in counts:
            counts[reading.level] += 1
    names = {GOOD: translate("Evaluation", "normal o mejor"), OK: translate("Evaluation", "algo por debajo"),
             BAD: translate("Evaluation", "claramente por debajo")}
    return [(names[level], count) for level, count in counts.items()]
