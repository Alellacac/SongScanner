from __future__ import annotations

# Ejecuta en segundo plano los análisis de la ventana (encadenado, estimación y evaluación contra ground truth).
# Señales (de JobController): progress(fracción, mensaje), finished(resultado), failed(texto), cancelled().

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject

from app.core.processors.separation.base import Separator, SeparationCancelled
from app.services.benchmark_service import BenchmarkService
from app.services.chain_analysis import ChainAnalysisService
from app.services.job_controller import JobController


class AnalysisController(JobController):
    CANCELLED_EXCEPTIONS = (SeparationCancelled,)

    def __init__(self, chain: Optional[ChainAnalysisService] = None, benchmark: Optional[BenchmarkService] = None,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._chain = chain or ChainAnalysisService()
        self._benchmark = benchmark or BenchmarkService()

    def start_chain(self, song: Path, a: Separator, b: Separator, *, force: bool = False) -> bool:
        return self._submit("El análisis encadenado", lambda progress, cancelled: self._chain.run(
            song, a, b, progress=progress, is_cancelled=cancelled, force=force))

    def start_estimate(self, dataset: Path, separator: Separator, limit: Optional[int]) -> bool:
        return self._submit("La estimación", lambda progress, cancelled: self._benchmark.estimate(dataset, separator, limit=limit))

    def start_benchmark(self, dataset: Path, separator: Separator, limit: Optional[int], use_museval: bool) -> bool:
        return self._submit("La evaluación", lambda progress, cancelled: self._benchmark.run(
            dataset, separator, limit=limit, progress=progress, is_cancelled=cancelled, use_museval=use_museval))
