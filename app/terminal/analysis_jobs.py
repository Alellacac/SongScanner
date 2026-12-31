from __future__ import annotations

# Tareas largas del modo «Analizar» en la terminal: encadenado de dos separadores y evaluación contra ground truth.

from pathlib import Path
from typing import Optional

from app.core.processors.separation.base import SeparationCancelled, Separator, SeparatorUnavailable
from app.services.benchmark_service import BenchmarkReport, BenchmarkService, Estimate, format_benchmark_report
from app.services.chain_analysis import ChainAnalysisService, ChainReport, format_chain_report
from app.terminal.console import Console, JobStuck

_RECOVERABLE = (SeparatorUnavailable, FileNotFoundError, RuntimeError, ValueError, OSError)


def _run(console: Console, title: str, work) -> Optional[object]:
    console.write(f"\n{title}   (Ctrl+C cancela)")
    with console.cancellable() as cancelled:
        try:
            result = console.run_background(lambda progress, is_cancelled, line: work(progress, is_cancelled), cancel=cancelled)
        except JobStuck as exc:
            console.progress_done()
            console.write(f"  {exc}. Cierra y vuelve a abrir el programa si sigue ocupado.")
            return None
        except SeparationCancelled:
            console.progress_done()
            console.write("  Cancelado. Lo ya calculado queda guardado y se reutilizará.")
            return None
        except _RECOVERABLE as exc:
            console.progress_done()
            console.write(f"  ERROR: {exc}")
            return None
    console.progress_done()
    return result


def run_chain(console: Console, service: ChainAnalysisService, song: Path, a: Separator, b: Separator,
              *, force: bool = False) -> Optional[ChainReport]:
    report = _run(console, f"Analizando '{song.name}': {a.display_name}  ↔  {b.display_name}",
                  lambda progress, cancelled: service.run(song, a, b, progress=progress, is_cancelled=cancelled, force=force))
    if report is not None:
        for line in format_chain_report(report):
            console.write(line)
    return report


def run_estimate(console: Console, service: BenchmarkService, dataset: Path, separator: Separator,
                 limit: Optional[int]) -> Optional[Estimate]:
    estimate = _run(console, "Midiendo la velocidad de este equipo con 20 s de la primera canción",
                    lambda progress, cancelled: service.estimate(dataset, separator, limit=limit))
    if estimate is not None:
        console.write(f"  {estimate.describe()}")
    return estimate


def run_benchmark(console: Console, service: BenchmarkService, dataset: Path, separator: Separator, *,
                  limit: Optional[int], use_museval: bool, force: bool = False) -> Optional[BenchmarkReport]:
    report = _run(console, f"Evaluando {separator.display_name} contra el ground truth de «{dataset.name}»",
                  lambda progress, cancelled: service.run(dataset, separator, limit=limit, progress=progress,
                                                          is_cancelled=cancelled, use_museval=use_museval, force=force))
    if report is not None:
        for line in format_benchmark_report(report):
            console.write(line)
    return report
