"""
Métricas sencillas para evaluar la separación.

IMPORTANTE: son SDR/SI-SDR "simples" sobre la señal completa, NO el SDR de BSS-Eval/museval
que usan los artículos de referencia (ese descompone el error en interferencia, ruido y
artefactos). Sirven para comparar modelos entre sí en tus mismas canciones, pero no para
comparar tus cifras con las publicadas.
"""
from __future__ import annotations

import numpy as np

EPS = 1e-12
MAX_DB = 100.0          # tope para señales idénticas (evita infinitos en los informes)


def _align(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = min(len(a), len(b))
    return np.asarray(a[:n], dtype=np.float64), np.asarray(b[:n], dtype=np.float64)


def sdr(reference: np.ndarray, estimate: np.ndarray) -> float:
    """SDR (dB) = 10·log10( ||ref||² / ||ref − est||² ). Mayor = mejor; 0 dB = el error iguala a la señal."""
    ref, est = _align(reference, estimate)
    signal = float(np.sum(ref ** 2))
    noise = float(np.sum((ref - est) ** 2))
    if signal < EPS:
        return float("nan")                 # referencia en silencio: la métrica no tiene sentido
    if noise < EPS:
        return MAX_DB
    return float(min(MAX_DB, 10.0 * np.log10(signal / noise)))


def si_sdr(reference: np.ndarray, estimate: np.ndarray) -> float:
    """SI-SDR (dB): como el SDR pero invariante a la ganancia (un stem más bajo no se penaliza)."""
    ref, est = _align(reference, estimate)
    ref_energy = float(np.sum(ref ** 2))
    if ref_energy < EPS:
        return float("nan")
    alpha = float(np.sum(est * ref)) / ref_energy
    target = alpha * ref
    noise = est - target
    target_energy, noise_energy = float(np.sum(target ** 2)), float(np.sum(noise ** 2))
    if target_energy < EPS:
        return -MAX_DB
    if noise_energy < EPS:
        return MAX_DB
    return float(max(-MAX_DB, min(MAX_DB, 10.0 * np.log10(target_energy / noise_energy))))


def reconstruction_snr(mix: np.ndarray, stems: dict[str, np.ndarray]) -> float:
    """
    ¿Suman los stems la mezcla original? SNR (dB) de la mezcla frente a (mezcla − suma de stems).
    Muchos modelos no garantizan la suma exacta; un valor muy bajo indica que se pierde o inventa señal.
    """
    total = None
    for data in stems.values():
        total = data.astype(np.float64) if total is None else total[: len(data)] + data[: len(total)]
    return sdr(mix, total)


def rms_dbfs(x: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(np.asarray(x, dtype=np.float64)))))
    return -MAX_DB if rms < EPS else float(20.0 * np.log10(rms))


def energy_shares(stems: dict[str, np.ndarray]) -> dict[str, float]:
    """Porcentaje de la energía total que aporta cada stem."""
    energy = {k: float(np.sum(np.square(v.astype(np.float64)))) for k, v in stems.items()}
    total = sum(energy.values()) or 1.0
    return {k: 100.0 * e / total for k, e in energy.items()}


def stem_correlations(stems: dict[str, np.ndarray]) -> dict[str, dict[str, float]]:
    """
    Correlación (Pearson, en mono) entre cada par de stems. Valores altos entre dos stems
    que deberían ser distintos son un indicio de "sangrado" (un instrumento aparece en el
    stem de otro). Es un indicador tosco, no una medida de calidad.
    """
    mono = {k: v.mean(axis=1).astype(np.float64) for k, v in stems.items()}
    names = list(mono)
    result: dict[str, dict[str, float]] = {k: {} for k in names}
    for a in names:
        for b in names:
            if a == b:
                continue
            x, y = _align(mono[a], mono[b])
            denom = float(np.std(x) * np.std(y))
            result[a][b] = float(np.mean((x - x.mean()) * (y - y.mean())) / denom) if denom > EPS else 0.0
    return result


# ---------------------------------------------------------------------------------------------------------------
# Descomposición tipo BSS-Eval SIN filtros (1 toma): separa el error en interferencia (se cuela otra fuente) y
# artefactos (lo que mete el propio modelo). Aproxima SDR/SIR/SAR de BSS-Eval pero NO es museval: no permite el
# pequeño filtrado que museval tolera, así que sus cifras no se pueden comparar con las de los artículos.

_CHUNK = 1 << 20


def _flat(x: np.ndarray, start: int, stop: int) -> np.ndarray:
    return np.asarray(x[start:stop], dtype=np.float64).reshape(-1)


def bss_decomposition(references: dict[str, np.ndarray], estimate: np.ndarray, target: str) -> dict[str, float]:
    """
    references: stems reales {nombre: audio (frames, canales)}; estimate: lo que el modelo dice que es `target`.
    Devuelve sdr, sir, sar y captured_db (cuánto del nivel real del stem recupera la estimación: 0 dB = todo,
    -3 dB = la mitad de la energía; ver nota arriba sobre en qué se parece y en qué no a museval).
    """
    if target not in references:
        raise KeyError(f"No hay referencia para «{target}»")
    names = list(references)
    k = len(names)
    n = min(len(estimate), *(len(v) for v in references.values()))
    gram = np.zeros((k, k))
    cross = np.zeros(k)
    ee = 0.0
    for start in range(0, n, _CHUNK):
        stop = min(n, start + _CHUNK)
        block = np.stack([_flat(references[name], start, stop) for name in names], axis=1)       # (m, k)
        e = _flat(estimate, start, stop)
        gram += block.T @ block
        cross += block.T @ e
        ee += float(e @ e)
    t = names.index(target)
    if gram[t, t] < EPS:
        return {"sdr": float("nan"), "sir": float("nan"), "sar": float("nan"), "captured_db": float("nan")}
    energy_target = cross[t] ** 2 / gram[t, t]                                  # ||proyección sobre la referencia||²
    coefficients = np.linalg.pinv(gram) @ cross
    energy_all = float(max(energy_target, cross @ coefficients))                # ||proyección sobre todas las referencias||²
    energy_interf = max(0.0, energy_all - energy_target)
    energy_artif = max(0.0, ee - energy_all)

    def db(num: float, den: float) -> float:
        if num < EPS:
            return -MAX_DB
        return MAX_DB if den < EPS else float(max(-MAX_DB, min(MAX_DB, 10.0 * np.log10(num / den))))

    return {
        "sdr": db(energy_target, energy_interf + energy_artif),
        "sir": db(energy_target, energy_interf),
        "sar": db(energy_target + energy_interf, energy_artif),
        "captured_db": db(energy_target, float(gram[t, t])),
    }


def segment_median_sdr(reference: np.ndarray, estimate: np.ndarray, sample_rate: int = 44100,
                       seconds: float = 1.0) -> float:
    """Mediana del SDR por trozos de `seconds` (ignora los trozos donde la referencia es silencio)."""
    ref, est = _align(reference, estimate)
    size = max(1, int(seconds * sample_rate))
    values = []
    for start in range(0, len(ref) - size + 1, size):
        value = sdr(ref[start:start + size], est[start:start + size])
        if not np.isnan(value):
            values.append(value)
    return float(np.median(values)) if values else float("nan")


def energy_ratio_db(signal: np.ndarray, reference: np.ndarray) -> float:
    """10·log10(energía de `signal` / energía de `reference`). Muy negativo = `signal` es despreciable."""
    a = float(np.sum(np.asarray(signal, dtype=np.float64) ** 2))
    b = float(np.sum(np.asarray(reference, dtype=np.float64) ** 2))
    if b < EPS:
        return float("nan")
    if a < EPS:
        return -MAX_DB
    return float(max(-MAX_DB, 10.0 * np.log10(a / b)))
