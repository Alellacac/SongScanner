from __future__ import annotations

# Evaluaciones guardadas en la BIBLIOTECA (pestaña «Evaluaciones»): al evaluar con «Guardar», cada evaluación queda
# como una carpeta con sus modelos y, dentro de cada modelo, las canciones separadas, para escucharlas en el
# reproductor como cualquier canción.
#
#   <DATA_DIR>/evaluations/<id>/evaluation.json                       título, dataset, fecha, modelos, canciones
#   <DATA_DIR>/evaluations/<id>/<canción>/song.json                   (formato de StemStore: el reproductor lo abre
#   <DATA_DIR>/evaluations/<id>/<canción>/stems/<modelo>/<stem>.wav    con StemStore(<carpeta de la evaluación>))
#
# Cada evaluación es una carpeta NUEVA (<fecha>-<dataset>, y «-2», «-3»… si ya existe): varias evaluaciones del
# mismo dataset con los mismos modelos nunca se pisan. Dentro, dos modelos con la misma clave (el mismo separador
# dos veces) y dos canciones con el mismo nombre una vez «limpio» también se numeran.
#
# Los WAV no se copian: son ENLACES DUROS a los de la evaluación (<DATA_DIR>/benchmarks/…), así no ocupan el doble.
# Si el sistema de archivos no los admite (FAT/exFAT, otra unidad), se copian. BenchmarkService borra un WAV antes
# de reescribirlo, así una evaluación nueva nunca cambia lo guardado aquí.

import json
import logging
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.config.settings import settings
from app.core.storage.atomic import make_temp_dir, read_json_object, write_text_atomic
from app.core.storage.stem_store import LibrarySong, StemStore

log = logging.getLogger(__name__)

EVALUATION_FILE = "evaluation.json"
_SAFE = re.compile(r"[^A-Za-z0-9_\-]+")
_STEM = re.compile(r"[A-Za-z0-9_\-]+")
MAX_SLUG = 48


def slug(text: str, fallback: str = "x") -> str:
    """Nombre seguro para una carpeta (solo letras, números, «-» y «_»), como exige StemStore."""
    clean = _SAFE.sub("_", str(text)).strip("_-")[:MAX_SLUG]
    return clean or fallback


def unique_name(base: str, taken) -> str:
    """`base`, o `base-2`, `base-3`… el primero que no esté en `taken` (sin distinguir mayúsculas: Windows)."""
    used = {t.casefold() for t in taken}
    name, number = base, 2
    while name.casefold() in used:
        name = f"{base}-{number}"
        number += 1
    return name


def link_or_copy(source: Path, target: Path) -> None:
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


@dataclass
class EvaluationModel:
    key: str                                   # carpeta de la separación (como la clave de StemStore)
    name: str                                  # «SCNet (Batería) → Mega 53 (Guitarra)»
    separator: str = ""                        # clave del separador en la evaluación (report.separator)


@dataclass
class StoredEvaluation:
    eval_id: str
    folder: Path
    dataset: str
    created: datetime
    models: list[EvaluationModel] = field(default_factory=list)
    songs: dict[str, str] = field(default_factory=dict)       # nombre de la canción en el dataset → carpeta

    @property
    def store(self) -> StemStore:
        return StemStore(self.folder)

    def model(self, key: str) -> Optional[EvaluationModel]:
        return next((m for m in self.models if m.key == key), None)

    def model_songs(self, key: str) -> list[LibrarySong]:
        """Las canciones de un modelo, listas para abrir en el reproductor (store_root = esta evaluación)."""
        songs = [s for s in self.store.list_songs() if key in s.separations]
        for song in songs:
            song.store_root = self.folder
        return songs

    def to_dict(self) -> dict:
        return {"id": self.eval_id, "dataset": self.dataset, "created": self.created.isoformat(timespec="seconds"),
                "models": [{"key": m.key, "name": m.name, "separator": m.separator} for m in self.models],
                "songs": dict(self.songs)}


def default_root() -> Path:
    return settings.DATA_DIR / "evaluations"


class EvaluationStore:
    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = Path(root) if root else default_root()

    # ------------------------------------------------------------------ leer

    def list(self) -> list[StoredEvaluation]:
        """Todas las evaluaciones guardadas, de la más reciente a la más antigua. Las dañadas se saltan."""
        if not self.root.is_dir():
            return []
        found = [e for e in (self.load(p.name) for p in self.root.iterdir() if p.is_dir() and not p.name.startswith("."))
                 if e is not None]
        return sorted(found, key=lambda e: (e.created, e.eval_id), reverse=True)

    def load(self, eval_id: str) -> Optional[StoredEvaluation]:
        folder = self.root / eval_id
        data = read_json_object(folder / EVALUATION_FILE)
        if data is None:
            return None
        try:
            created = datetime.fromisoformat(str(data.get("created")))
        except ValueError:
            created = datetime.fromtimestamp(0)
        models = [EvaluationModel(str(m["key"]), str(m.get("name") or m["key"]), str(m.get("separator") or ""))
                  for m in data.get("models", []) if isinstance(m, dict) and _STEM.fullmatch(str(m.get("key", "")))]
        songs = {str(k): str(v) for k, v in (data.get("songs") or {}).items() if _STEM.fullmatch(str(v))}
        return StoredEvaluation(eval_id, folder, str(data.get("dataset") or ""), created, models, songs)

    # ------------------------------------------------------------------ escribir

    def create(self, dataset: str, created: Optional[datetime] = None) -> StoredEvaluation:
        """Carpeta nueva y vacía para una evaluación. Nunca reutiliza una que exista."""
        created = (created or datetime.now()).replace(microsecond=0)
        base = f"{created:%Y%m%d-%H%M%S}-{slug(dataset, 'dataset')}"
        self.root.mkdir(parents=True, exist_ok=True)
        number = 1
        while True:                                    # mkdir sin exist_ok: si dos la crean a la vez, una sigue buscando
            eval_id = base if number == 1 else f"{base}-{number}"
            try:
                (self.root / eval_id).mkdir()
                break
            except FileExistsError:
                number += 1
        evaluation = StoredEvaluation(eval_id, self.root / eval_id, dataset, created)
        self._write(evaluation)
        return evaluation

    def add_model(self, evaluation: StoredEvaluation, name: str, report, mixtures: dict[str, Path]) -> EvaluationModel:
        """Añade un modelo evaluado: enlaza sus WAV (report.folder/<canción>/<stem>.wav) como canciones de la
        evaluación. `mixtures`: nombre de la canción → mezcla original del dataset (para la pista «Mezcla»)."""
        key = unique_name(slug(getattr(report, "separator", "") or name, "modelo"), [m.key for m in evaluation.models])
        model = EvaluationModel(key, name, str(getattr(report, "separator", "") or ""))
        store = evaluation.store
        for track in report.tracks:
            source = Path(report.folder) / track.name
            names = self._stem_names(source)
            if not names:
                log.warning("Evaluación %s: sin audios para «%s» (%s)", evaluation.eval_id, track.name, source)
                continue
            song_id = evaluation.songs.get(track.name)
            if song_id is None:                         # la misma canción en todos los modelos = una sola carpeta
                song_id = unique_name(slug(track.name, "cancion"), evaluation.songs.values())
                evaluation.songs[track.name] = song_id
                mixture = mixtures.get(track.name)
                store.write_song_meta(song_id, track.name, Path(mixture) if mixture else Path(""),
                                      float(getattr(track, "seconds_audio", 0.0) or 0.0))
            target = store.separation_dir(song_id, key)
            temp = make_temp_dir(target.parent, key)
            try:
                for stem in names:
                    link_or_copy(source / f"{stem}.wav", temp / f"{stem}.wav")
                info = {"stems": names, "separator": model.separator, "model": name, "evaluation": evaluation.eval_id}
                (temp / StemStore.INFO_FILE).write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
                os.replace(temp, target)
            except BaseException:
                shutil.rmtree(temp, ignore_errors=True)
                raise
        evaluation.models.append(model)
        self._write(evaluation)
        return model

    def delete(self, eval_id: str) -> None:
        if eval_id and "/" not in eval_id and "\\" not in eval_id and eval_id not in (".", ".."):
            shutil.rmtree(self.root / eval_id, ignore_errors=True)

    @staticmethod
    def _stem_names(folder: Path) -> list[str]:
        try:
            names = json.loads((folder / "stems.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(names, list):
            return []
        return [n for n in names if isinstance(n, str) and _STEM.fullmatch(n) and (folder / f"{n}.wav").is_file()]

    def _write(self, evaluation: StoredEvaluation) -> None:
        write_text_atomic(evaluation.folder / EVALUATION_FILE,
                          json.dumps(evaluation.to_dict(), indent=2, ensure_ascii=False))
