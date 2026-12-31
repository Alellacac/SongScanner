from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Optional

from app.core.models.drums import is_drum_stem
from app.core.processors.separation.base import SeparationCancelled, Separator, SeparatorUnavailable
from app.core.processors.transcription.base import Transcriber, TranscriberUnavailable, TranscriptionCancelled
from app.core.synth.fluid import SynthesisCancelled, SynthUnavailable
from app.services.score_service import ScoreService
from app.services.separation_service import SeparationReport, SeparationService
from app.services.synthesis_service import SynthesisReport, SynthesisService
from app.services.transcription_service import TranscriptionReport, TranscriptionService
from app.terminal.console import Console, JobStuck

_RECOVERABLE = (SeparatorUnavailable, TranscriberUnavailable, SynthUnavailable, FileNotFoundError, RuntimeError, ValueError, OSError)


def preload_transcriber(console: Console, transcriber_id: str = "basic_pitch", *, get=None, available=None) -> bool:
    """
    Carga Basic Pitch (librerías y modelo) UNA vez al arrancar, antes de que exista Qt o el audio.

    Por qué: en Windows, cargar las DLL nativas de scipy/onnxruntime desde un hilo mientras Qt y el motor de
    audio ya están en marcha se quedaba colgado para siempre (síntoma: «Cargando modelo» sin avanzar, parado en
    `importando «scipy.linalg._fblas»`), mientras que en un proceso limpio tarda segundos. Cargándolo aquí, con
    solo la consola, la transcripción posterior ya lo encuentra en memoria. Desactivable con SONGSCANNER_PRELOAD=0.
    Devuelve True si quedó cargado.
    """
    if os.getenv("SONGSCANNER_PRELOAD", "1").strip() == "0":
        return False
    if get is None or available is None:
        from app.core.processors.transcription.registry import available_transcribers, get_transcriber
        get, available = get_transcriber, available_transcribers
    if not any(item["id"] == transcriber_id and item["available"] for item in available()):
        return False                                         # no instalado: no hay nada que preparar

    console.write("Preparando Basic Pitch (una vez por sesión; así la transcripción no te hace esperar después)...")
    with console.cancellable() as cancelled:
        try:
            console.run_background(
                lambda progress, is_cancelled, line: (progress(None, "Cargando librerías y modelo"),
                                                       get(transcriber_id).prepare()),
                cancel=cancelled, stall_after=15.0)
        except JobStuck:
            console.progress_done()
            console.write("  No respondió: se continúa sin precargar (la transcripción lo intentará al usarla).")
            return False
        except _RECOVERABLE as exc:
            console.progress_done()
            console.write(f"  Aviso: no se pudo preparar Basic Pitch ({exc}). Se reintentará al transcribir.")
            return False
    console.progress_done()
    return True


def fmt_time(seconds: float) -> str:
    return f"{int(seconds // 60):02d}:{seconds % 60:05.2f}"


def run_separation(
        console: Console, service: SeparationService, path: Path, separator: Separator, *, force: bool = False,
) -> Optional[SeparationReport]:
    """Separa con barra de progreso. Ctrl+C cancela ESTE trabajo (no cierra el programa). None si no terminó."""
    console.write(f"\nSeparando '{path.name}' con {separator.display_name}...   (Ctrl+C cancela)")
    with console.cancellable() as cancelled:
        if separator.cold_start_hint:
            console.write(f"  Nota: {separator.cold_start_hint}")
        try:
            report = console.run_background(
                lambda progress, is_cancelled, line: service.separate_song(
                    path, separator, progress=progress, is_cancelled=is_cancelled, force=force),
                cancel=cancelled)
        except JobStuck as exc:
            console.progress_done()
            console.write(f"  {exc}. Cierra y vuelve a abrir el programa si sigue ocupado.")
            return None
        except SeparationCancelled:
            console.progress_done()
            console.write("  Separación cancelada.")
            return None
        except _RECOVERABLE as exc:
            console.progress_done()
            console.write(f"  ERROR: {exc}")
            return None

    console.progress_done()
    if separator.is_placeholder:
        console.write("  AVISO: el separador 'demo' NO separa instrumentos de verdad; es solo para pruebas.")
    if report.from_cache:
        console.write("  Ya estaba separada con estos ajustes: se reutilizan los resultados (hay que usar otro modelo o borrar para repetir).")
    else:
        memory = f"{report.peak_memory_mb:.0f} MB" if report.peak_memory_mb else "n/d"
        console.write(f"  Audio {fmt_time(report.audio_seconds)} · separación {report.elapsed_seconds:.1f} s "
                      f"(carga del modelo {report.info.get('load_seconds', 0):.1f} s) · RTF {report.realtime_factor:.2f} "
                      f"· memoria pico {memory}")
    gain = report.info.get("clip_gain")
    if gain:
        console.write(f"  AVISO: los stems llegaban a {report.info.get('stem_peak')} (>1.0); se han bajado {-20 * math.log10(gain):.1f} dB "
                      f"para que no suenen recortados. Por eso pueden sonar algo más bajos que la original.")
    console.write(f"  {len(report.stems)} pistas: {', '.join(report.stems)}")
    console.write(f"  Guardadas en: {next(iter(report.stems.values())).parent}")
    return report


def run_transcription(
        console: Console, service: TranscriptionService, path: Path, transcriber: Transcriber,
        *, separator_key: Optional[str] = None, force: bool = False,
) -> Optional[TranscriptionReport]:
    console.write(f"\nTranscribiendo '{path.name}' con {transcriber.display_name}...   (Ctrl+C cancela)")
    with console.cancellable() as cancelled:
        if transcriber.cold_start_hint:
            console.write(f"  Nota: {transcriber.cold_start_hint}")
        try:
            report = console.run_background(
                lambda progress, is_cancelled, line: service.transcribe_song(
                    path, transcriber, separator_key=separator_key,
                    progress=progress, is_cancelled=is_cancelled, force=force),
                cancel=cancelled)
        except JobStuck as exc:
            console.progress_done()
            console.write(f"  {exc}. Cierra y vuelve a abrir el programa si sigue ocupado.")
            return None
        except TranscriptionCancelled:
            console.progress_done()
            console.write("  Transcripción cancelada.")
            return None
        except _RECOVERABLE as exc:
            console.progress_done()
            console.write(f"  ERROR: {exc}")
            return None

    console.progress_done()
    if transcriber.is_placeholder:
        console.write("  AVISO: el transcriptor 'demo' solo detecta un tono a la vez; es solo para pruebas.")
    if report.from_cache:
        console.write("  Ya estaba transcrita con estos ajustes: se reutilizan las notas.")
    else:
        console.write(f"  {report.total_notes} notas · transcripción {report.elapsed_seconds:.1f} s "
                      f"(carga del modelo {report.info.get('load_seconds', 0):.1f} s) · RTF {report.realtime_factor:.3f}")
    for stem, result in report.stems.items():
        unit = "golpes" if is_drum_stem(stem) else "notas"
        console.write(f"    {stem:<8} {result.note_count:5d} {unit:<6} ->  {result.midi_path}")
    for stem, reason in report.skipped.items():
        console.write(f"    {stem:<8} (omitida) {reason}")
    write_analysis_images(console, {stem: r.midi_path for stem, r in report.stems.items()}, path.stem)
    return report


def write_analysis_images(console: Console, midi: dict, title: str) -> None:
    """Analiza la canción y deja los JPG (piano rolls y partituras) junto a analysis.json. Un fallo solo se avisa."""
    if not midi:
        return
    service = ScoreService()
    try:
        console.write("  Analizando tempo, compás y tonalidad, y dibujando piano rolls y partituras...")
        analysis, _notes, _cached = service.analyze_song(midi, images=True, title=title)
    except Exception as exc:
        console.write(f"  (No se pudo analizar la canción: {exc})")
        return
    folder = service.analysis_path(midi).parent
    jpgs = sorted(folder.glob("*.jpg"))
    if jpgs:
        console.write(f"  {len(jpgs)} imágenes en {folder}")
    else:
        console.write("  (Sin imágenes: hace falta PySide6 y que no haya fallado el dibujo; mira el registro.)")


def run_synthesis(console: Console, service: SynthesisService, midi: dict, **kwargs) -> Optional[SynthesisReport]:
    # Sintetiza el MIDI con FluidSynth en segundo plano (la música sigue sonando). None si falla o se cancela.
    console.write("\nSintetizando el MIDI con FluidSynth...   (Ctrl+C cancela)")
    with console.cancellable() as cancelled:
        try:
            report = console.run_background(
                lambda progress, is_cancelled, line: service.synthesize_song(
                    midi, progress=progress, is_cancelled=is_cancelled, **kwargs),
                cancel=cancelled)
        except JobStuck as exc:
            console.progress_done()
            console.write(f"  {exc}.")
            return None
        except SynthesisCancelled:
            console.progress_done()
            console.write("  Síntesis cancelada.")
            return None
        except _RECOVERABLE as exc:
            console.progress_done()
            console.write(f"  ERROR: {exc}")
            return None
    console.progress_done()
    console.write("  Ya estaba sintetizada: se reutiliza el audio." if report.from_cache
                  else f"  Sintetizado en {report.elapsed_seconds:.1f} s con {report.soundfont.name}")
    return report
