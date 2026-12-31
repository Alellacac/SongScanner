from __future__ import annotations

import logging
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from app.core.models.stems import stem_display_name
from app.core.synth import provision
from app.core.synth.fluid import fluidsynth_available
from app.core.synth.soundfont import find_soundfont
from app.config.settings import settings as app_settings
from app.core.processors.separation.base import SeparatorUnavailable, WeightsError
from app.core.processors.separation.registry import get_separator, options_for, release_separators, separator_class
from app.core.processors.transcription.registry import get_transcriber, release_transcribers
from app.core.storage.stem_store import LibrarySong, StemStore
from app.core.storage.transcription_store import TranscriptionStore
from app.services.benchmark_service import BenchmarkService
from app.services.chain_analysis import ChainAnalysisService
from app.services.library_service import SUPPORTED_AUDIO_EXTENSIONS, LibraryService
from app.services.midi_export import export_midi_files
from app.services.synth_playback import (
    attach_live_sources, build_live_synth_sources, live_is_drums, live_programs, live_total_frames, set_live_program)
from app.services.score_service import ScoreService, parse_score_args
from app.services.playback_loader import load_playback_audio
from app.services.separation_service import SeparationService
from app.services.transcription_service import TranscriptionService
from app.terminal import analysis_jobs
from app.terminal.catalog import CatalogItem, model_items, separator_items, transcriber_items
from app.terminal.console import Console, ExitApp, GoBack, JobStuck, Option
from app.terminal.installers import can_install, plan_for, run_plan
from app.terminal.jobs import fmt_time, preload_transcriber, run_separation, run_transcription
from app.terminal.player import TerminalPlayer

log = logging.getLogger(__name__)

BANNER = """
SongScanner · terminal
  quit   vuelve al menú anterior (en el menú principal, sale del programa)
  exit   sale del programa desde cualquier sitio
"""

INSTALLED_NOT_INSTALLED = ("Instalados:", "Disponibles pero NO instalados — se instalarán si los seleccionas:")
CHAIN_ITEM = CatalogItem("chain", "Encadenar varios algoritmos en serie…", True,
                         "cada uno separa el «other» del anterior; sus stems se suman o se añaden (p. ej. Spleeter → Mega 53)")
DOWNLOADED_NOT_DOWNLOADED = ("Descargados:", "Disponibles pero NO descargados — se descargarán si los seleccionas:")


def download_weights(separator_id: str, model: Optional[str], folder: Optional[Path] = None, progress=None):
    """Descarga los pesos de un modelo con lo que declara su separador (fetch_weights en base.py)."""
    cls = separator_class(separator_id)
    if cls is None:
        raise WeightsError(f"Separador desconocido: {separator_id}")
    cls.fetch_weights(model, progress, folder)


def selectable(separator_id: str) -> tuple[str, ...]:
    """Pistas entre las que deja elegir el separador (Mega 53: sus 53 instrumentos); vacío si no deja."""
    cls = separator_class(separator_id)
    return cls.selectable_stems() if cls else ()


def short_name(label: str) -> str:
    """«SCNet (IA)» → «SCNet»: para títulos como «modelo de SCNet»."""
    return label.split(" (")[0]


@dataclass
class Dependencies:
    """Todo lo que el menú usa del exterior. Se puede sustituir entero en las pruebas."""

    store: StemStore = field(default_factory=StemStore)
    transcription_store: Optional[TranscriptionStore] = None
    weights_dir: Optional[Path] = None                 # otra carpeta de pesos (None = la de cada separador)
    ffmpeg_path: object = None
    separator_items: Callable = separator_items
    model_items: Callable = model_items
    transcriber_items: Callable = transcriber_items
    get_separator: Callable = get_separator
    get_transcriber: Callable = get_transcriber
    can_install: Callable = can_install
    plan_for: Callable = plan_for
    run_plan: Callable = run_plan
    download_model: Callable = download_weights
    download_fluidsynth: Callable = provision.download_fluidsynth
    download_soundfont: Callable = provision.download_soundfont
    fluidsynth_available: Callable = fluidsynth_available
    find_soundfont: Callable = find_soundfont
    engine_factory: Optional[Callable] = None
    chain_service: Optional[object] = None             # ChainAnalysisService (se crea al usarlo si es None)
    benchmark_service: Optional[object] = None         # BenchmarkService

    def __post_init__(self) -> None:
        if self.transcription_store is None:
            self.transcription_store = TranscriptionStore(self.store.root)


@dataclass
class ProcessSettings:
    separator: Optional[CatalogItem] = None
    model: Optional[str] = None
    has_models: bool = False
    transcriber: Optional[CatalogItem] = None
    instruments: Optional[list[str]] = None          # si el separador deja elegir pistas: None = las de por defecto
    chain: list = field(default_factory=list)        # separador «chain»: los algoritmos en serie, ya creados


@dataclass
class PlayerContext:
    """Lo que el reproductor sabe de una canción de la biblioteca (para midi / transcribe / export)."""

    title: str
    song_path: Optional[Path]
    song_id: str
    separator_key: str
    midi: dict[str, Path] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)


def resolve_audio_paths(text: str) -> tuple[list[Path], list[str]]:
    """Archivo, carpeta (sus archivos de audio, sin entrar en subcarpetas) o varios archivos entre comillas."""
    text = text.strip()
    candidates = [text.strip("\"'")]
    try:
        parts = shlex.split(text, posix=not sys.platform.startswith("win"))
        if len(parts) > 1:
            candidates = [p.strip("\"'") for p in parts]
    except ValueError:
        pass

    paths: list[Path] = []
    messages: list[str] = []
    for candidate in candidates:
        path = user_path(candidate)
        if is_dir(path):
            try:
                found = sorted(f for f in path.iterdir() if f.is_file() and f.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS)
            except OSError as exc:                                   # p. ej. sin permiso para leerla
                messages.append(f"No se puede leer la carpeta: {exc}")
                continue
            if not found:
                messages.append(f"La carpeta no contiene audio ({', '.join(sorted(SUPPORTED_AUDIO_EXTENSIONS))}): {path}")
            paths += found
        elif is_file(path):
            if path.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS:
                paths.append(path)
            else:
                messages.append(f"Formato no soportado ({path.suffix or 'sin extensión'}): {path.name}")
        else:
            messages.append(f"No existe: {candidate}")
    return paths, messages


def user_path(text: str) -> Optional[Path]:
    """La ruta que ha escrito el usuario (sin comillas, con ~). None si no puede ser una ruta («~nadie»)."""
    try:
        return Path(text.strip().strip("\"'")).expanduser()
    except RuntimeError:
        return None


def is_dir(path: Optional[Path]) -> bool:
    try:
        return path is not None and path.is_dir()
    except (OSError, ValueError):                      # nombre demasiado largo, caracteres no válidos, sin permiso…
        return False


def is_file(path: Optional[Path]) -> bool:
    try:
        return path is not None and path.is_file()
    except (OSError, ValueError):
        return False


class TerminalApp:
    """
    Menú interactivo de SongScanner.

        Menú principal ─┬─ Procesar canciones: separador → modelo → transcripción → canciones
                        └─ Cargar canciones:   lista → (separación) → reproductor

    `quit` sube un nivel (en el principal, sale) y `exit` sale desde cualquier sitio (ver Console).
    """

    def __init__(self, console: Console, deps: Optional[Dependencies] = None) -> None:
        self.console = console
        self.deps = deps or Dependencies()
        self.separation = SeparationService(self.deps.store, self.deps.ffmpeg_path)
        self.transcription = TranscriptionService(self.deps.store, self.deps.transcription_store, self.deps.ffmpeg_path)
        self.library = LibraryService()
        self._engine = None

    # ============================================================== principal

    def run(self) -> int:
        self.console.write(BANNER)
        try:
            self._root()
        except ExitApp:
            pass
        finally:
            self._shutdown()
        self.console.write("Hasta luego.")
        return 0

    def _root(self) -> None:
        while True:
            try:
                screen = self.console.choose("Menú principal", [
                    Option("Procesar canciones", self._process, "separar en stems y, si quieres, transcribir a MIDI"),
                    Option("Cargar canciones", self._load, "escuchar y explorar lo ya procesado"),
                    Option("Analizar", self._analyze, "comparar modelos encadenados o evaluar contra ground truth"),
                ], footer="Escribe el número.  'quit' o 'exit' para salir.")
            except GoBack:
                return                                   # `quit` en la raíz: salir
            screen()

    def _shutdown(self) -> None:
        if self._engine is not None:
            self._engine.close()
        release_separators()
        release_transcribers()

    # ============================================================== procesar

    def _process(self) -> None:
        """Asistente de 4 pasos; `quit` retrocede un paso y, en el primero, vuelve al menú principal."""
        settings = ProcessSettings()
        steps = [self._step_separator, self._step_model, self._step_transcriber, self._step_songs]
        index = 0
        while 0 <= index < len(steps):
            try:
                steps[index](settings)
            except GoBack:
                index -= 1
                if index >= 0 and steps[index] == self._step_model and not settings.has_models:
                    index -= 1                          # el paso de modelo no existe para este separador
                continue
            index += 1

    def _step_separator(self, s: ProcessSettings) -> None:
        while True:
            items = self.deps.separator_items()
            groups = self._groups(items, INSTALLED_NOT_INSTALLED)
            groups.append(("Avanzado:", [Option(CHAIN_ITEM.label, CHAIN_ITEM, CHAIN_ITEM.detail)]))
            item = self.console.choose_groups(
                "Procesar · 1/4 · Separador", groups,
                footer="Escribe el número.  'quit' vuelve al menú principal.")
            if item.id == "chain":
                steps = self._ask_chain_steps("Procesar · 1/4 · Encadenar")       # 'quit' dentro vuelve a esta lista
                if not steps:
                    continue
                s.chain = steps
                s.separator = CatalogItem("chain", "Encadenado: " + " → ".join(x.display_name for x in steps), True, "")
                s.model, s.instruments, s.has_models = None, None, False
                return
            if not item.installed:
                item = self._ensure_installed(item, self.deps.separator_items)
                if item is None:
                    continue
            s.separator = item
            s.chain = []
            s.model = None
            s.instruments = None
            s.has_models = bool(self.deps.model_items(item.id, self.deps.weights_dir)) or bool(selectable(item.id))
            return

    def _step_instruments(self, s: ProcessSettings, title: str = "") -> None:
        """Pistas que se le piden a un separador que deja elegirlas (como los 53 instrumentos de Mega 53)."""
        from app.core.models.stems import stem_display_name
        c = self.console
        cls = separator_class(s.separator.id)
        names = list(cls.selectable_stems())
        title = title or f"Procesar · 2/4 · Instrumentos de {short_name(cls.display_name)}"
        c.write(f"\n=== {title} ===")
        c.write("  Se entrega siempre además «other» (mezcla menos lo pedido). Pedir menos instrumentos es más rápido.")
        for number, name in enumerate(names, 1):
            mark = "*" if name in cls.default_stems else " "
            c.write(f"  {number:3d}{mark} {name:<16} {stem_display_name(name)}")
        c.write("  (* = por defecto)")
        while True:
            text = c.ask("Números o nombres separados por comas; Enter = por defecto; 'todos' = los "
                         f"{len(names)}; 'quit' vuelve atrás: ").strip()
            if not text:
                s.instruments = None
                return
            if text.lower() in ("todos", "all"):
                s.instruments = names
                return
            chosen = []
            for token in [t for t in text.replace(";", ",").replace(" ", ",").split(",") if t]:
                chosen.append(names[int(token) - 1] if token.isdigit() and 1 <= int(token) <= len(names) else token)
            try:
                cls(**cls.options(stems=chosen))           # el propio separador valida los nombres
            except ValueError as exc:
                c.write(f"  {exc}")
                continue
            s.instruments = chosen
            return

    def _step_model(self, s: ProcessSettings) -> None:
        if s.separator is not None and s.separator.id == "chain":
            self.console.write("  (Los modelos ya se eligieron al montar la cadena.)")
            return
        if s.separator is not None and selectable(s.separator.id):
            self._step_instruments(s)
            return
        if not s.has_models:
            self.console.write("  (Este separador no tiene modelos que elegir.)")
            s.model = None
            return
        while True:
            items = self.deps.model_items(s.separator.id, self.deps.weights_dir)
            item = self.console.choose_groups(
                f"Procesar · 2/4 · Modelo de {s.separator.label}",
                self._groups(items, DOWNLOADED_NOT_DOWNLOADED),
                footer="Escribe el número.  'quit' vuelve al paso anterior.")
            if not item.installed and not self._download(s.separator.id, item):
                continue
            s.model = item.id
            return

    def _step_transcriber(self, s: ProcessSettings) -> None:
        s.transcriber = self._pick_transcriber(allow_none=True, title="Procesar · 3/4 · Transcripción a MIDI")

    def _step_songs(self, s: ProcessSettings) -> None:
        model = f" · modelo {s.model}" if s.model else ""
        if s.instruments:
            model += f" · instrumentos: {', '.join(s.instruments)}"
        transcription = f" · transcripción: {s.transcriber.label}" if s.transcriber else " · sin transcripción"
        self.console.write(f"\n=== Procesar · 4/4 · Canciones ===\n Ajustes: {s.separator.label}{model}{transcription}")
        while True:
            text = self.console.ask(
                "Archivo de audio, carpeta o varios archivos entre comillas ('quit' vuelve al paso anterior): ")
            if not text:
                continue
            paths, messages = resolve_audio_paths(text)
            for message in messages:
                self.console.write(f"  {message}")
            for path in paths:
                self._process_song(path, s)

    def _process_song(self, path: Path, s: ProcessSettings) -> None:
        try:
            song = self.library.import_song(path)
        except (FileNotFoundError, ValueError) as exc:
            self.console.write(f"  ERROR: {exc}")
            return

        if s.separator.id == "chain":
            separator = self._make_chain(s.chain, song.path)
        else:
            separator = self._separator(s.separator.id, s.model, s.instruments)
        report = run_separation(self.console, self.separation, song.path, separator)
        if report is not None and s.separator.id == "chain" and not report.from_cache:
            from app.config.settings import settings
            from app.core.storage.stem_store import compute_song_id
            self.console.write(f"  Resultado de cada paso (con su «other») en: {settings.DATA_DIR / 'analysis' / 'serial' / compute_song_id(song.path)}")
        if report is None or s.transcriber is None:
            return
        run_transcription(self.console, self.transcription, song.path, self.deps.get_transcriber(s.transcriber.id),
                          separator_key=report.separator_key)

    # ----------------------------------------------------- elegir / instalar

    @staticmethod
    def _groups(items: list[CatalogItem], headings: tuple[str, str]) -> list[tuple[str, list[Option]]]:
        def option(item: CatalogItem) -> Option:
            return Option(item.label, item, item.detail if item.installed else "no instalado")
        return [(headings[0], [option(i) for i in items if i.installed]),
                (headings[1], [option(i) for i in items if not i.installed])]

    def _ensure_installed(self, item: CatalogItem, refresh: Callable[[], list[CatalogItem]]) -> Optional[CatalogItem]:
        """Avisa de lo que se va a instalar, pide confirmación y lo instala. None si no se instaló."""
        c = self.console
        c.write(f"\n  «{item.label}» NO está instalado: se instalará ahora si continúas.")
        plan = self.deps.plan_for(item.id)
        if plan is None:
            c.write(f"  No sé instalarlo automáticamente. {item.detail}")
            return None
        c.write("  Se ejecutará:")
        for command in plan.commands:
            c.write(f"    {' '.join(command)}")
        if plan.note:
            c.write(f"  {plan.note}")
        possible, reason = self.deps.can_install()
        if not possible:
            c.write(f"  {reason}")
            return None
        if not c.confirm("  ¿Instalarlo ahora?"):
            return None
        if not self.deps.run_plan(plan, c):
            c.write("  La instalación falló; no se ha instalado.")
            return None
        refreshed = next((i for i in refresh() if i.id == item.id), None)
        if refreshed is None or not refreshed.installed:
            c.write(f"  Se instaló, pero todavía no se puede usar: {refreshed.detail if refreshed else ''}")
            return None
        c.write("  Instalado correctamente.")
        return refreshed

    def _separator(self, separator_id: str, model: Optional[str] = None, stems: Optional[list[str]] = None):
        """El separador con el modelo y las pistas elegidas (cada separador dice cómo en su `options`)."""
        return self.deps.get_separator(separator_id, **options_for(separator_id, model, stems, self.deps.weights_dir))

    def _download(self, separator_id: str, item: CatalogItem) -> bool:
        c = self.console
        c.write(f"\n  El modelo «{item.id}» NO está descargado: se descargará ahora si continúas.")
        c.write(f"  Destino: {self.deps.weights_dir or app_settings.MODELS_DIR}   (necesita conexión a Internet)")
        if not c.confirm("  ¿Descargarlo ahora?"):
            return False
        try:
            self.deps.download_model(separator_id, item.id, self.deps.weights_dir,
                                     progress=lambda f, m="": c.progress(f, m))
        except (WeightsError, SeparatorUnavailable) as exc:
            c.progress_done()
            c.write(f"  ERROR: {exc}")
            return False
        c.progress_done()
        c.write("  Descargado correctamente.")
        return True

    def _pick_transcriber(self, *, allow_none: bool, title: str) -> Optional[CatalogItem]:
        while True:
            items = self.deps.transcriber_items()
            groups = self._groups(items, INSTALLED_NOT_INSTALLED)
            if allow_none:
                groups.insert(0, ("", [Option("No transcribir (solo separar)", None,
                                              "podrás hacerlo después desde «Cargar canciones»")]))
            choice = self.console.choose_groups(title, groups, footer="Escribe el número.  'quit' vuelve al paso anterior.")
            if choice is None:
                return None
            if choice.installed:
                return choice
            ensured = self._ensure_installed(choice, self.deps.transcriber_items)
            if ensured is not None:
                return ensured

    # ============================================================== cargar

    def _load(self) -> None:
        c = self.console
        while True:
            songs = self.deps.store.list_songs()
            c.write("\n=== Cargar canciones ===")
            if songs:
                c.write(" Canciones procesadas:")
                for number, song in enumerate(songs, start=1):
                    c.write(f"   {number}) {song.title}   {fmt_time(song.duration) if song.duration else '--:--'}"
                            f"   separaciones: {', '.join(song.separations)}"
                            f"   MIDI: {'sí' if self._has_midi(song) else 'no'}")
            else:
                c.write(" Todavía no hay canciones procesadas (usa «Procesar canciones»).")
            try:
                text = c.ask("Número de canción, o ruta de un archivo de audio para reproducirlo tal cual "
                             "('quit' vuelve al menú principal): ")
            except GoBack:
                return
            if not text:
                continue
            if text.isdigit():
                if 1 <= int(text) <= len(songs):
                    self._open_library_song(songs[int(text) - 1])
                else:
                    c.write(f"  Elige un número entre 1 y {len(songs)}.")
                continue
            paths, messages = resolve_audio_paths(text)
            for message in messages:
                c.write(f"  {message}")
            for path in paths:
                self.play_sources(path.stem, {"0": path})

    # ============================================================ analizar

    def _analyze(self) -> None:
        while True:
            try:
                screen = self.console.choose("Analizar", [
                    Option("Comparar dos modelos encadenados (A→B y B→A)", self._analyze_chain,
                           "qué audio residual deja cada modelo, sin necesitar stems reales"),
                    Option("Evaluar contra ground truth (carpeta de canciones con sus stems)", self._analyze_truth,
                           "SDR, SIR, SAR por stem, con estimación de tiempo"),
                    Option("Encadenar algoritmos en serie (refinar y ampliar los stems)", self._analyze_serial,
                           "cada algoritmo trabaja sobre el «other» del anterior; el resultado se guarda como una separación más"),
                ], footer="Escribe el número.  'quit' vuelve al menú principal.")
            except GoBack:
                return
            screen()

    def _choose_analysis_separator(self, title: str, ask_instruments: bool = False):
        """Elige un separador (los no instalados se ofrecen para instalar) y su modelo si tiene varios. Los que dejan
        elegir pistas (Mega 53) salen con las de por defecto y el análisis las ajusta a las del otro modelo."""
        while True:
            item = self.console.choose_groups(title, self._groups(self.deps.separator_items(), INSTALLED_NOT_INSTALLED),
                                              footer="Escribe el número.  'quit' vuelve atrás.")
            if not item.installed:
                item = self._ensure_installed(item, self.deps.separator_items)
                if item is None:
                    continue
            model = None
            if self.deps.model_items(item.id, self.deps.weights_dir):
                model = self._choose_analysis_model(title, item)
                if model is None:
                    continue
            stems = None
            if ask_instruments and selectable(item.id):
                temp = ProcessSettings(separator=item)
                self._step_instruments(temp, f"{title} · instrumentos de {short_name(item.label)}")
                stems = temp.instruments
            return self._separator(item.id, model, stems)

    def _choose_analysis_model(self, title: str, separator: CatalogItem) -> Optional[str]:
        """Pregunta qué modelo usar (descargándolo si hace falta). None si el usuario no quiere seguir con él."""
        while True:
            items = self.deps.model_items(separator.id, self.deps.weights_dir)
            item = self.console.choose_groups(f"{title} · modelo de {short_name(separator.label)}",
                                              self._groups(items, DOWNLOADED_NOT_DOWNLOADED),
                                              footer="Escribe el número.  'quit' vuelve atrás.")
            if not item.installed and not self._download(separator.id, item):
                continue
            return item.id

    def _analyze_chain(self) -> None:
        c = self.console
        c.write("\n=== Analizar · modelos encadenados ===")
        c.write("  Se separa con A y con B, y el «other» de cada uno se pasa al otro modelo: lo que este encuentra es audio residual.")
        c.write("  Si los modelos tienen distintos stems (p. ej. 4 y 6), se comparan los comunes y el resto se suma a «other»;")
        c.write("  Mega 53 con sus instrumentos por defecto solo calcula los que tiene el otro modelo.")
        try:
            path = self._ask_analysis_song()
            if path is None:
                return
            a = self._choose_analysis_separator("Analizar · modelo A")
            b = self._choose_analysis_separator("Analizar · modelo B")
        except GoBack:
            return
        service = self.deps.chain_service or ChainAnalysisService(ffmpeg_path=self.deps.ffmpeg_path)
        analysis_jobs.run_chain(c, service, path, a, b)

    def _ask_analysis_song(self) -> Optional[Path]:
        """Pregunta qué canción analizar: de la biblioteca, un archivo o una canción de un dataset de ground truth."""
        c = self.console
        songs = self.deps.store.list_songs()
        for number, song in enumerate(songs, start=1):
            c.write(f"   {number}) {song.title}   {fmt_time(song.duration) if song.duration else '--:--'}")
        text = c.ask("Número de canción de la biblioteca, ruta de un archivo, o carpeta de un dataset de ground truth ('quit' vuelve atrás): ")
        if text.isdigit() and 1 <= int(text) <= len(songs):
            path = songs[int(text) - 1].source_path
            if path is None or not path.is_file():
                c.write("  El archivo original de esa canción ya no está.")
                return None
            return path
        if is_dir(user_path(text)):
            return self._pick_dataset_song(user_path(text))
        paths, messages = resolve_audio_paths(text)
        for message in messages:
            c.write(f"  {message}")
        if len(paths) != 1:
            c.write("  Indica un solo archivo.")
            return None
        return paths[0]

    def _ask_chain_steps(self, title: str) -> list:
        """Pregunta los algoritmos de una cadena (tantos como se quieran). Lista vacía si el usuario se echa atrás."""
        c = self.console
        steps: list = []
        while True:
            try:
                steps.append(self._choose_analysis_separator(f"{title} · algoritmo {len(steps) + 1}", ask_instruments=True))
            except GoBack:
                if not steps:
                    return []                       # sin ningún algoritmo: se cancela la cadena
                steps.pop()                         # con alguno: 'quit' quita el último y pregunta de nuevo
                c.write("  (Último algoritmo quitado.)")
                if not steps:
                    return []
                continue
            c.write(f"\n  Cadena: {' → '.join(s.display_name for s in steps)}")
            if not c.confirm("  ¿Añadir otro algoritmo a la cadena?"):
                return steps

    def _make_chain(self, steps: list, song_path: Path):
        """ChainedSeparator que, además de devolver el resultado, guarda lo que sacó cada paso para poder analizarlo."""
        from app.config.settings import settings
        from app.core.processors.separation.chained_separator import ChainedSeparator
        from app.core.storage.stem_store import compute_song_id, separator_key
        folder = settings.DATA_DIR / "analysis" / "serial" / compute_song_id(song_path)

        def save_step(index: int, step, output: dict, _entry) -> None:
            from app.core.audio.wav import write_wav
            target = folder / f"paso{index + 1}_{separator_key(step.describe())}"
            target.mkdir(parents=True, exist_ok=True)
            for stem, data in output.items():
                write_wav(target / f"{stem}.wav", np.clip(data, -1.0, 1.0))      # «other» = lo que deja ese paso

        return ChainedSeparator(steps, on_step=save_step)

    def _analyze_serial(self) -> None:
        """Encadena N algoritmos en serie: cada uno recibe el «other» del anterior; sus stems se suman o se añaden."""
        from app.config.settings import settings
        from app.core.storage.stem_store import compute_song_id
        c = self.console
        c.write("\n=== Analizar · encadenar algoritmos en serie ===")
        c.write("  El 1.º separa la mezcla. El 2.º separa el «other» del 1.º: sus stems repetidos se SUMAN a los del 1.º")
        c.write("  (lo refinan) y los nuevos (p. ej. guitarra y piano) se AÑADEN. Y así con los que quieras.")
        c.write("  El resultado se guarda en la biblioteca como una separación más (se puede escuchar y transcribir).")
        try:
            path = self._ask_analysis_song()
            if path is None:
                return
            steps = self._ask_chain_steps("Encadenar")
        except GoBack:
            return
        if not steps:
            return
        folder = settings.DATA_DIR / "analysis" / "serial" / compute_song_id(path)
        chained = self._make_chain(steps, path)
        c.write(f"\n  Stems finales: {', '.join(chained.stems)}")
        try:
            song = self.library.import_song(path)
        except (FileNotFoundError, ValueError) as exc:
            c.write(f"  ERROR: {exc}")
            return
        report = run_separation(c, self.separation, song.path, chained)
        if report is None:
            return
        c.write(f"  Guardado en la biblioteca como «{report.separator_key}». Ábrelo desde «Cargar canciones».")
        if not report.from_cache:
            c.write(f"  Resultado de cada paso (incluido su «other») y el residual final, en: {folder}")

    def _pick_dataset_song(self, folder: Path):
        """Lista las canciones con ground truth de `folder` y devuelve la mezcla de la elegida (None si no hay o se anula)."""
        from app.core.evaluation.datasets import discover_dataset
        c = self.console
        tracks = discover_dataset(folder)
        if not tracks:
            c.write("  No he encontrado canciones con stems reales en esa carpeta.")
            return None
        for number, track in enumerate(tracks[:40], start=1):
            c.write(f"   {number}) {track.name}")
        if len(tracks) > 40:
            c.write(f"   … y {len(tracks) - 40} más (escribe su número igualmente)")
        text = c.ask("Número de canción del dataset: ").strip()
        if text.isdigit() and 1 <= int(text) <= len(tracks):
            return tracks[int(text) - 1].mixture
        c.write("  Número no válido.")
        return None

    def _analyze_truth(self) -> None:
        c = self.console
        c.write("\n=== Analizar · ground truth ===")
        c.write("  Carpeta con una subcarpeta por canción: mixture.wav + vocals.wav, drums.wav, bass.wav, other.wav (formato MUSDB18),")
        c.write("  o el formato de Slakh2100. Ver Datasets_Evaluacion.md para dónde conseguirlos y sus licencias.")
        try:
            text = c.ask("Carpeta del dataset ('quit' vuelve atrás): ")
            from app.core.evaluation.datasets import discover_dataset
            dataset = user_path(text)
            try:
                tracks = discover_dataset(dataset) if dataset is not None else []
            except OSError as exc:                     # no existe, nombre demasiado largo, sin permiso…
                c.write(f"  {exc}")
                return
            if not tracks:
                c.write("  No he encontrado canciones con stems reales en esa carpeta.")
                return
            c.write(f"  {len(tracks)} canciones ({tracks[0].kind}). Ejemplo: {tracks[0].name} con stems {', '.join(tracks[0].stems)}")
            limit_text = c.ask(f"¿Cuántas canciones usar? (Enter = las {len(tracks)}): ").strip()
            limit = int(limit_text) if limit_text.isdigit() and int(limit_text) > 0 else None
            separator = self._choose_analysis_separator("Analizar · modelo a evaluar")
        except GoBack:
            return
        service = self.deps.benchmark_service or BenchmarkService(ffmpeg_path=self.deps.ffmpeg_path)
        estimate = analysis_jobs.run_estimate(c, service, dataset, separator, limit)
        if estimate is None:
            return
        use_museval = False
        import importlib.util
        if importlib.util.find_spec("museval") is not None:
            use_museval = c.confirm("  ¿Calcular también el SDR de museval (el de los artículos)? Es más lento")
        else:
            c.write("  (Para añadir el SDR de museval, el de los artículos: pip install museval)")
        if not c.confirm("  ¿Empezar la evaluación?", default=True):
            return
        analysis_jobs.run_benchmark(c, service, dataset, separator, limit=limit, use_museval=use_museval)

    def _has_midi(self, song: LibrarySong) -> bool:
        return any(self.deps.transcription_store.list_transcriptions(song.song_id, key) for key in song.separations)

    def _open_library_song(self, song: LibrarySong) -> None:
        key = song.separations[0]
        if len(song.separations) > 1:
            try:
                key = self.console.choose(f"¿Qué separación de «{song.title}»?",
                                          [Option(k, k) for k in song.separations],
                                          footer="'quit' vuelve a la lista de canciones.")
            except GoBack:
                return
        stored = self.deps.store.load(song.song_id, key)
        if stored is None:
            self.console.write("  Esos resultados están dañados o incompletos.")
            return

        sources: dict[str, Path] = {}
        if song.source_exists:
            sources["mix"] = song.source_path
        else:
            self.console.write("  (La canción original ya no está en su sitio: solo se cargarán los stems.)")
        sources.update(stored.stems)

        ctx = PlayerContext(song.title, song.source_path if song.source_exists else None, song.song_id, key)
        self._load_midi(ctx)
        self.play_sources(song.title, sources, ctx)

    def _load_midi(self, ctx: PlayerContext) -> None:
        ctx.midi, ctx.counts = {}, {}
        store = self.deps.transcription_store
        for key in sorted(store.list_transcriptions(ctx.song_id, ctx.separator_key), key=lambda k: k.startswith("demo")):
            stored = store.load(ctx.song_id, ctx.separator_key, key)
            if stored:
                ctx.midi = {stem: v.midi_path for stem, v in stored.stems.items()}
                ctx.counts = {stem: v.note_count for stem, v in stored.stems.items()}
                return

    # ============================================================ reproductor

    def _get_engine(self):
        if self._engine is None:
            if self.deps.engine_factory is not None:
                self._engine = self.deps.engine_factory()
            else:
                from app.gui.qt_app import ensure_qt_app      # QApplication: así también se pueden dibujar imágenes
                app = ensure_qt_app()
                self.console.pump = app.processEvents          # mientras esperas una línea, el audio sigue sonando
                from app.core.audio.audio_engine import AudioEngine
                self._engine = AudioEngine()
        return self._engine

    def play_sources(self, title: str, sources: dict[str, Path], ctx: Optional[PlayerContext] = None) -> None:
        """Carga las pistas y abre el reproductor. `quit` vuelve a quien lo llamó."""
        c = self.console
        engine = self._get_engine()
        engine.clear()
        for track_id, path in sources.items():
            try:
                engine.add_track(track_id, stem_display_name(track_id, path.stem),
                                 load_playback_audio(path, self.deps.ffmpeg_path))
            except Exception as exc:                            # una pista mala no debe tumbar el resto
                log.warning("No se pudo cargar %s: %s", path, exc)
                c.write(f"  ERROR al cargar {path.name}: {exc}")
        if not engine.tracks:
            c.write("  No se pudo cargar ninguna pista.")
            return
        if "mix" in sources and len(engine.tracks) > 1:
            engine.set_muted("mix", True)                       # la original ya es la suma de los stems

        c.write(f"\n=== {title} ===   {fmt_time(engine.duration)}")
        player = TerminalPlayer(engine, c, self._extras(ctx))
        player.print_status()
        if "mix" in sources and len(engine.tracks) > 1:
            c.write("  La original empieza SILENCIADA (suena la suma de los stems): 'mute 0' la activa.")
        c.write("  Escribe 'help' para ver los comandos.  'quit' vuelve atrás.")
        engine.play()
        try:
            while True:
                player.handle(c.ask("> "))
        except GoBack:
            pass
        finally:
            player.close()
            engine.stop()
            engine.clear()

    def _extras(self, ctx: Optional[PlayerContext]) -> dict:
        if ctx is None:
            return {}
        return {
            "midi": ("notas transcritas y archivos MIDI", lambda args: self._cmd_midi(ctx)),
            "transcribe": ("transcribe esta canción a MIDI", lambda args: self._cmd_transcribe(ctx)),
            "export": ("<carpeta>  copia los MIDI a esa carpeta", lambda args: self._cmd_export(ctx, args)),
            "score": ("[bpm N] [compas 3|4] [tono Sol mayor]  tempo, compás y tonalidad + partitura", lambda args: self._cmd_score(ctx, args)),
            "synth": ("[bass=violin] [sf ruta.sf2]  igual que «live»: sintetiza en tiempo real, sin crear archivos", lambda args: self._cmd_synth(ctx, args)),
            "musicxml": ("<carpeta>  exporta la partitura MusicXML", lambda args: self._cmd_musicxml(ctx, args)),
            "live": ("[bass=violin] [sf ruta.sf2]  sintetiza en tiempo real, sin archivos", lambda args: self._cmd_live(ctx, args)),
            "instr": ("[pista instrumento]  cambia el instrumento de una pista en vivo (sin argumentos: lista; 'instr list flute' busca)", lambda args: self._cmd_instr(args)),
            "roll": ("<carpeta>  guarda el piano roll completo como imagen PNG", lambda args: self._cmd_roll(ctx, args)),
        }

    def _cmd_score(self, ctx: PlayerContext, args: list[str]) -> None:
        if not ctx.midi:
            self.console.write("  Esta canción aún no está transcrita: usa 'transcribe'.")
            return
        try:
            kwargs = parse_score_args(args)
        except ValueError as exc:
            self.console.write(f"  {exc}")
            return
        try:
            # el cálculo (tempo, tonalidad, MusicXML) va en un hilo; las imágenes usan Qt y se dibujan en el principal
            service = ScoreService()
            result = self._background(lambda progress, is_cancelled, line: service.build(
                ctx.midi, ctx.title, **{**kwargs, "images": False}))
            if kwargs.get("images", True):
                notes = self._background(lambda progress, is_cancelled, line: ScoreService().analyze_song(ctx.midi)[1])
                service.write_images(ctx.midi, result.analysis, notes, ctx.title, refresh=not result.from_cache)
        except Exception as exc:
            self.console.write(f"  ERROR: {exc}")
            return
        a = result.analysis
        self.console.write(f"  {result.summary}   (confianza: tempo {a.tempo.confidence:.0%}, "
                           f"compás {a.meter.confidence:.0%}, tono {a.key.confidence:.0%})")
        if a.forced:
            self.console.write(f"  Valores fijados a mano: {', '.join(a.forced)}")
        self.console.write("  Es una estimación: si no cuadra, fíjala: 'score bpm 120', 'score compas 3', 'score tono Re menor'.")
        if result.musicxml_path:
            self.console.write(f"  Partitura: {result.musicxml_path}")

    def _cmd_synth(self, ctx: PlayerContext, args: list[str]) -> None:
        """«synth» es lo mismo que «live»: la síntesis es siempre EN TIEMPO REAL, sin generar archivos de audio."""
        self._cmd_live(ctx, [w for w in args if w.lower() != "force"])      # «force» ya no tiene sentido: no hay caché

    def _cmd_live(self, ctx: PlayerContext, args: list[str]) -> None:
        from app.core.models.drums import DRUM_KITS, is_drum_stem, resolve_kit
        from app.core.synth.fluid import SynthUnavailable
        from app.core.synth.gm import program_name, resolve_program
        if not ctx.midi:
            self.console.write("  Esta canción aún no está transcrita: usa 'transcribe'.")
            return
        if self._engine is None:
            return
        programs, soundfont = {}, None
        i = 0
        while i < len(args):
            word = args[i]
            if word.lower() in ("sf", "soundfont") and i + 1 < len(args):
                soundfont = " ".join(args[i + 1:])
                break
            stem, sep, value = word.partition("=")
            if not sep:
                self.console.write(f"  No entiendo {word!r}. Uso: live [bass=violin] [vocals=54] [drums=jazz] [sf ruta.sf2]   (o «synth», es lo mismo)")
                return
            try:
                programs[stem.lower()] = resolve_kit(value) if is_drum_stem(stem.lower()) else resolve_program(value)
            except ValueError as exc:
                self.console.write(f"  {exc}")
                return
            i += 1
        if not self._ensure_synth_ready(soundfont):
            return
        total = live_total_frames(self._engine)
        try:
            # cargar el SoundFont de cada pista tarda: en un hilo, y la música sigue sonando mientras tanto
            self.console.write("  Preparando el sintetizador (la música sigue sonando)...")
            built = self._background(lambda progress, is_cancelled, line: build_live_synth_sources(
                ctx.midi, total_frames=total, soundfont=soundfont, programs=programs))
            added = attach_live_sources(self._engine, built)
        except (SynthUnavailable, ValueError) as exc:
            self.console.write(f"  {exc}")
            return
        except JobStuck as exc:
            self.console.write(f"  {exc}")
            return
        names = {t.id: n for n, t in enumerate(self._engine.tracks)}
        self.console.write("  Pistas en vivo (sin archivos; empiezan SILENCIADAS para no duplicar el sonido):")
        for track_id, program in added.items():
            n = names[track_id]
            if track_id.split("_synth")[0] in ("drums",):
                label = f"kit {DRUM_KITS.get(program, program)}"
                self.console.write(f"    {n}  {track_id:<14} {program:3d} {label}   ->  'mute {n}' la activa · 'instr {track_id} jazz' cambia el kit")
            else:
                self.console.write(f"    {n}  {track_id:<14} {program:3d} {program_name(program)}   ->  'mute {n}' la activa · 'instr {track_id} violin' cambia el instrumento")

    def _cmd_instr(self, args: list[str]) -> None:
        from app.core.models.drums import DRUM_KITS, find_kits, resolve_kit
        from app.core.synth.gm import GM_NAMES, find_programs, program_name, resolve_program
        if args and args[0].lower() in ("list", "lista"):
            query = " ".join(args[1:])
            matches = find_programs(query) if query else list(range(128))
            for program in matches:
                self.console.write(f"  {program:3d}  {GM_NAMES[program]}")
            kits = find_kits(query)
            if kits:
                self.console.write("  Kits de batería (para la pista de batería):")
                for kit in kits:
                    self.console.write(f"  {kit:3d}  {DRUM_KITS[kit]}")
            if not matches and not kits:
                self.console.write("  Nada con ese nombre.")
            return
        engine = self._engine
        current = live_programs(engine) if engine is not None else {}
        if not current:
            self.console.write("  No hay pistas en vivo: usa 'live' primero.")
            return
        if not args:
            self.console.write("  Pistas en vivo:")
            for track_id, program in current.items():
                if live_is_drums(engine, track_id):
                    self.console.write(f"    {track_id:<14} {program:3d} kit {DRUM_KITS.get(program, program)}")
                else:
                    self.console.write(f"    {track_id:<14} {program:3d} {program_name(program)}")
            self.console.write("  Cambiar: instr <pista> <número o nombre>   ·   Buscar: instr list <texto>")
            return
        if len(args) < 2:
            self.console.write("  Uso: instr <pista> <número o nombre>   (ej. instr bass_synth electric bass)")
            return
        wanted = args[0].lower()
        track_id = next((t for t in current if t == wanted or t == wanted + "_synth" or t.split("_synth")[0] == wanted), None)
        if track_id is None:
            tracks = {str(n): t.id for n, t in enumerate(engine.tracks)}
            track_id = tracks.get(args[0]) if tracks.get(args[0]) in current else None
        if track_id is None:
            self.console.write(f"  No hay una pista en vivo «{args[0]}». Pistas: {', '.join(current)}")
            return
        drums = live_is_drums(engine, track_id)
        try:
            program = resolve_kit(" ".join(args[1:])) if drums else resolve_program(" ".join(args[1:]))
        except ValueError as exc:
            self.console.write(f"  {exc}")
            return
        set_live_program(engine, track_id, program)
        self.console.write(f"  {track_id}: {program} " + (f"kit {DRUM_KITS[program]}" if drums else program_name(program)))

    def _ensure_synth_ready(self, soundfont: Optional[str]) -> bool:
        """Comprueba lo que necesita la síntesis y ofrece descargar lo que falte. False si no se puede seguir."""
        import importlib.util
        c, d = self.console, self.deps
        if importlib.util.find_spec("fluidsynth") is None:
            plan = d.plan_for("pyfluidsynth")
            if plan is None or not self._offer_install("pyfluidsynth", plan):
                return False
        ok, reason = d.fluidsynth_available()
        if not ok:
            if not provision.can_download_fluidsynth():
                c.write(f"  {reason}")
                return False
            c.write(f"\n  Falta la librería nativa FluidSynth (LGPL-2.1). Se descargará FluidSynth {provision.FLUIDSYNTH_VERSION} "
                    f"(~{provision.FLUIDSYNTH_BYTES / 1e6:.1f} MB) a «{provision.fluidsynth_dir()}».")
            c.write(f"  Origen: {provision.FLUIDSYNTH_URL}")
            if not c.confirm("  ¿Descargarla ahora?"):
                return False
            try:
                self._background(lambda progress, is_cancelled, line: d.download_fluidsynth(progress))
            except (provision.ProvisionError, JobStuck) as exc:
                c.progress_done()
                c.write(f"  ERROR: {exc}")
                return False
            c.progress_done()
            ok, reason = d.fluidsynth_available()
            if not ok:
                c.write(f"  Se descargó, pero todavía no se puede usar: {reason}")
                return False
            c.write("  FluidSynth lista.")
        if d.find_soundfont(soundfont) is None:
            if soundfont:
                c.write(f"  No existe el SoundFont «{soundfont}».")
                return False
            c.write(f"\n  No hay ningún SoundFont (.sf2). Se descargará GeneralUser GS (~{provision.SOUNDFONT_BYTES / 1e6:.0f} MB) "
                    f"a «{provision.soundfont_dir()}».")
            c.write("  Su licencia permite usarlo (también comercialmente) y modificarlo; algunas muestras proceden de otras "
                    "fuentes gratuitas.")
            c.write(f"  Origen: {provision.SOUNDFONT_URL}")
            if not c.confirm("  ¿Descargarlo ahora?"):
                return False
            try:
                self._background(lambda progress, is_cancelled, line: d.download_soundfont(progress))
            except (provision.ProvisionError, JobStuck) as exc:
                c.progress_done()
                c.write(f"  ERROR: {exc}")
                return False
            c.progress_done()
            c.write("  SoundFont listo.")
        return True

    def _background(self, work):
        """Ejecuta `work(progress, is_cancelled, line)` en un hilo mientras la terminal sigue atendiendo el audio."""
        with self.console.cancellable() as cancelled:
            try:
                return self.console.run_background(work, cancel=cancelled)
            finally:
                self.console.progress_done()

    def _offer_install(self, name: str, plan) -> bool:
        c = self.console
        c.write(f"\n  Falta {plan.title}. Se ejecutará:")
        for command in plan.commands:
            c.write(f"    {' '.join(command)}")
        possible, reason = self.deps.can_install()
        if not possible:
            c.write(f"  {reason}")
            return False
        if not c.confirm("  ¿Instalarlo ahora?"):
            return False
        if not self.deps.run_plan(plan, c):
            c.write("  La instalación falló.")
            return False
        return True

    def _cmd_musicxml(self, ctx: PlayerContext, args: list[str]) -> None:
        if not ctx.midi:
            self.console.write("  Esta canción aún no está transcrita: usa 'transcribe'.")
            return
        if not args:
            self.console.write("  Uso: musicxml <carpeta>")
            return
        try:
            path = ScoreService().export_musicxml(ctx.midi, ctx.title, Path(" ".join(args)).expanduser())
        except Exception as exc:
            self.console.write(f"  ERROR: {exc}")
            return
        self.console.write(f"  {path}")

    def _cmd_roll(self, ctx: PlayerContext, args: list[str]) -> None:
        if not ctx.midi:
            self.console.write("  Esta canción aún no está transcrita: usa 'transcribe'.")
            return
        if not args:
            self.console.write("  Uso: roll <carpeta>")
            return
        try:
            from app.gui.qt_app import ensure_qt_app
            from app.gui.widgets.piano_roll import render_roll_image, save_roll_image
        except ImportError:
            self.console.write("  El piano roll necesita PySide6 (pip install PySide6).")
            return
        try:
            ensure_qt_app()
            analysis, notes, _ = ScoreService().analyze_song(ctx.midi)
            duration = max((n.end for ns in notes.values() for n in ns), default=0.0)
            image = render_roll_image(notes, analysis, duration)
            name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in ctx.title).strip() or "cancion"
            path = save_roll_image(image, Path(" ".join(args)).expanduser() / f"{name}_piano_roll.png")
        except Exception as exc:
            self.console.write(f"  ERROR: {exc}")
            return
        self.console.write(f"  {path}")

    def _cmd_midi(self, ctx: PlayerContext) -> None:
        if not ctx.midi:
            self.console.write("  Esta canción aún no está transcrita: usa 'transcribe'.")
            return
        for stem, path in ctx.midi.items():
            self.console.write(f"  {stem:<8} {ctx.counts.get(stem, 0):5d} notas  ->  {path}")

    def _cmd_export(self, ctx: PlayerContext, args: list[str]) -> None:
        if not ctx.midi:
            self.console.write("  No hay MIDI que exportar: usa 'transcribe' primero.")
            return
        if not args:
            self.console.write("  Uso: export <carpeta>")
            return
        try:
            exported = export_midi_files(ctx.title, ctx.midi, Path(" ".join(args)).expanduser())
        except (OSError, RuntimeError) as exc:         # carpeta no válida o sin permiso
            self.console.write(f"  ERROR: {exc}")
            return
        for path in exported:
            self.console.write(f"  {path}")

    def _cmd_transcribe(self, ctx: PlayerContext) -> None:
        if ctx.song_path is None:
            self.console.write("  La canción original ya no está: no se puede transcribir.")
            return
        try:
            item = self._pick_transcriber(allow_none=False, title="Transcripción a MIDI")
        except GoBack:
            self.console.write("  Cancelado.")
            return
        report = run_transcription(self.console, self.transcription, ctx.song_path,
                                   self.deps.get_transcriber(item.id), separator_key=ctx.separator_key)
        if report is not None:
            ctx.midi = {stem: r.midi_path for stem, r in report.stems.items()}
            ctx.counts = {stem: r.note_count for stem, r in report.stems.items()}


def run_interactive() -> int:
    console = Console()
    preload_transcriber(console)                  # ANTES de que exista Qt/audio (ver su docstring)
    return TerminalApp(console).run()
