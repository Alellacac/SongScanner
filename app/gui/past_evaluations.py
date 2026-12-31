from __future__ import annotations

# Evaluaciones anteriores: lee los report.json que el backend ya escribe al evaluar contra ground truth y los
# convierte en el mismo objeto que devuelve una evaluación recién hecha (BenchmarkReport), para enseñarlos (y
# compararlos entre sí) sin volver a calcular nada.
#
#   <DATA_DIR>/benchmarks/<dataset>/<separador>/report.json      (carpeta: BenchmarkService.root)
#   <DATA_DIR>/benchmarks/_comparisons/<fecha>.json               comparaciones de varios modelos
#
# Una comparación guarda una COPIA de cada informe (no solo la ruta): si luego vuelves a evaluar uno de esos
# modelos, su report.json se sobrescribe, pero la comparación se sigue viendo tal como salió.
# Un informe dañado se salta.

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.services.benchmark_service import BenchmarkReport, BenchmarkService, TrackResult

log = logging.getLogger(__name__)

BENCHMARK = "benchmark"
COMPARISON = "comparison"
REPORT = "report.json"
COMPARISONS = "_comparisons"


@dataclass
class PastEvaluation:
    kind: str                          # BENCHMARK o COMPARISON
    path: Path                         # el report.json
    name: str                          # dataset
    models: str                        # separador (o cadena de separadores)
    songs: int
    modified: datetime
    audio_bytes: int                   # lo que ocupan los audios guardados junto al informe (0 = no se guardaron)

    @property
    def folder(self) -> Path:
        return self.path.parent

    @property
    def is_comparison(self) -> bool:
        return self.kind == COMPARISON


def _read(path: Path) -> Optional[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError) as exc:
        log.warning("Informe ilegible %s: %s", path, exc)
        return None


def _audio_bytes(folder: Path) -> int:
    try:
        return sum(f.stat().st_size for f in folder.rglob("*.wav") if f.is_file())
    except OSError:
        return 0


def _modified(path: Path) -> datetime:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime)
    except OSError:
        return datetime.fromtimestamp(0)


def benchmark_root() -> Path:
    return BenchmarkService().root


def list_past(benchmarks: Optional[Path] = None) -> list[PastEvaluation]:
    """Todas las evaluaciones guardadas, de la más reciente a la más antigua."""
    found: list[PastEvaluation] = []
    root = Path(benchmarks) if benchmarks is not None else benchmark_root()
    for path in sorted(root.glob(f"*/*/{REPORT}")) if root.is_dir() else []:
        data = _read(path)
        if data is None or "summary" not in data:
            continue
        summary = data.get("summary") or {}
        found.append(PastEvaluation(BENCHMARK, path, str(data.get("dataset") or path.parent.parent.name),
                                    str(data.get("title") or data.get("separator") or path.parent.name),
                                    int(summary.get("tracks") or len(data.get("tracks") or [])),
                                    _modified(path), _audio_bytes(path.parent)))
    for path in sorted((root / COMPARISONS).glob("*.json")) if (root / COMPARISONS).is_dir() else []:
        data = _read(path)
        if data is None or data.get("kind") != COMPARISON or not data.get("reports"):
            continue
        reports = [r for r in data["reports"] if isinstance(r, dict)]
        names = [str(r.get("name") or r.get("title") or r.get("separator") or "?") for r in reports]
        songs = max((int((r.get("summary") or {}).get("tracks") or len(r.get("tracks") or [])) for r in reports), default=0)
        found.append(PastEvaluation(COMPARISON, path, str(data.get("dataset") or "?"), " · ".join(names), songs,
                                    _modified(path), 0))
    return sorted(found, key=lambda e: e.modified, reverse=True)


def save_comparison(results, root: Optional[Path] = None) -> Optional[Path]:
    """Guarda una comparación de varios modelos (lista de (nombre, BenchmarkReport, carpeta)). Devuelve la ruta."""
    results = [r for r in results if r[1] is not None]
    if len(results) < 2:
        return None
    folder = (Path(root) if root is not None else benchmark_root()) / COMPARISONS
    reports = []
    for name, report, report_folder in results:
        data = report.to_dict()
        data["name"] = name
        data["folder"] = str(report_folder or getattr(report, "folder", "") or "")
        reports.append(data)
    datasets = sorted({str(r.get("dataset") or "") for r in reports})
    stamp = datetime.now()
    payload = {"kind": COMPARISON, "created": stamp.isoformat(timespec="seconds"),
               "dataset": " + ".join(d for d in datasets if d) or "?", "reports": reports}
    try:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{stamp:%Y%m%d-%H%M%S}.json"
        n = 2
        while path.exists():
            path = folder / f"{stamp:%Y%m%d-%H%M%S}-{n}.json"
            n += 1
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    except OSError as exc:
        log.warning("No se pudo guardar la comparación: %s", exc)
        return None


def _report_from(data: dict, fallback_name: str, folder: Path):
    tracks = [TrackResult(str(t.get("name", "")), float(t.get("seconds_audio") or 0),
                          float(t.get("seconds_separation") or 0), dict(t.get("stems") or {}))
              for t in data.get("tracks") or []]
    report = BenchmarkReport(str(data.get("dataset", fallback_name)), str(data.get("separator", "")),
                             folder, tracks, dict(data.get("summary") or {}),
                             title=str(data.get("title") or data.get("separator") or ""))
    if not report.summary:
        from app.services.benchmark_service import summarize
        report.summary = summarize(tracks)
    return report


def load_results(entry: PastEvaluation) -> list[tuple[str, object, Optional[Path]]]:
    """(nombre, informe, carpeta) de cada modelo: uno para una evaluación, varios para una comparación.
    Lanza ValueError si está dañado."""
    if not entry.is_comparison:
        report = load(entry)
        return [(getattr(report, "title", "") or entry.models, report, entry.folder)]
    data = _read(entry.path)
    if data is None:
        raise ValueError(f"No se puede leer {entry.path}")
    out = []
    try:
        for item in data.get("reports") or []:
            folder = Path(item["folder"]) if item.get("folder") else None
            report = _report_from(item, entry.name, folder or entry.folder)
            out.append((str(item.get("name") or report.title or report.separator), report,
                        folder if folder is not None and folder.is_dir() else None))
    except (TypeError, ValueError, AttributeError, KeyError) as exc:
        raise ValueError(f"Comparación dañada ({entry.path}): {exc}") from exc
    if not out:
        raise ValueError(f"Comparación vacía ({entry.path})")
    return out


def load(entry: PastEvaluation):
    """El informe como BenchmarkReport. Lanza ValueError si está dañado."""
    data = _read(entry.path)
    if data is None:
        raise ValueError(f"No se puede leer {entry.path}")
    try:
        tracks = [TrackResult(str(t.get("name", "")), float(t.get("seconds_audio") or 0),
                              float(t.get("seconds_separation") or 0), dict(t.get("stems") or {}))
                  for t in data.get("tracks") or []]
        report = BenchmarkReport(str(data.get("dataset", entry.name)), str(data.get("separator", entry.models)),
                                 entry.folder, tracks, dict(data.get("summary") or {}),
                                 title=str(data.get("title") or data.get("separator") or entry.models))
        if not report.summary:
            from app.services.benchmark_service import summarize
            report.summary = summarize(tracks)
        return report
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError(f"Informe dañado ({entry.path}): {exc}") from exc
