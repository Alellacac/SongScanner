"""
Métricas de transcripción a nivel de NOTA ("capacidad de detectar correctamente las notas
presentes y precisión de las generadas respecto a las originales"). Usa mir_eval, el estándar de la
comunidad, que se instala junto a Basic Pitch.

Una nota estimada es correcta si coincide con una de la referencia en:
  - tono (por defecto, dentro de 50 céntimos = medio semitono),
  - inicio (por defecto, dentro de ±50 ms),
  - y, opcionalmente, fin (dentro del 20 % de la duración, mínimo 50 ms).
Precisión = correctas / estimadas; exhaustividad (recall) = correctas / de la referencia.
"""
from __future__ import annotations

from typing import Optional, Sequence

import numpy as np

from app.core.models.note import NoteEvent


def _hz(pitch: int) -> float:
    return 440.0 * 2.0 ** ((pitch - 69) / 12.0)


def _arrays(notes: Sequence[NoteEvent]) -> tuple[np.ndarray, np.ndarray]:
    intervals = np.array([[n.start, max(n.end, n.start + 1e-3)] for n in notes], dtype=float).reshape(-1, 2)
    pitches = np.array([_hz(n.pitch) for n in notes], dtype=float)
    return intervals, pitches


def note_scores(
        reference: Sequence[NoteEvent],
        estimate: Sequence[NoteEvent],
        onset_tolerance: float = 0.05,
        offset_ratio: Optional[float] = None,
        pitch_tolerance_cents: float = 50.0,
) -> dict:
    """
    `offset_ratio=None`: solo cuentan tono e inicio. `offset_ratio=0.2`: además debe coincidir el fin.
    Devuelve {"precision", "recall", "f1", "n_reference", "n_estimate"}.
    """
    result = {"n_reference": len(reference), "n_estimate": len(estimate)}
    if not reference or not estimate:
        return {**result, "precision": 0.0, "recall": 0.0, "f1": 0.0}

    import mir_eval
    ref_intervals, ref_pitches = _arrays(reference)
    est_intervals, est_pitches = _arrays(estimate)
    precision, recall, f1, _overlap = mir_eval.transcription.precision_recall_f1_overlap(
        ref_intervals, ref_pitches, est_intervals, est_pitches,
        onset_tolerance=onset_tolerance, pitch_tolerance=pitch_tolerance_cents, offset_ratio=offset_ratio,
    )
    return {**result, "precision": float(precision), "recall": float(recall), "f1": float(f1)}
