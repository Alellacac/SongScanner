"""
SongScanner en la terminal.

    python -m app.cli                              # menú interactivo (procesar / cargar canciones)
    python -m app.cli cancion.mp3                  # reproduce el archivo
    python -m app.cli cancion.mp3 --separate       # separa y reproduce los stems
    python -m app.cli cancion.mp3 --transcribe     # separa, transcribe a MIDI y reproduce

En todos los modos: `quit` vuelve atrás (o sale) y `exit` sale del programa.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.config import about
from app.config.logging_setup import setup_logging
from app.core.processors.separation.registry import (available_separators, default_separator, options_for,
                                                     separator_classes)
from app.core.processors.transcription.registry import available_transcribers
from app.services.library_service import LibraryService
from app.terminal.console import Console, ExitApp
from app.terminal.jobs import run_separation, run_transcription
from app.terminal.menu import Dependencies, PlayerContext, TerminalApp, run_interactive


def _model_help() -> str:
    """«SCNet: scnet, scnet_large»: sale de lo que declara cada separador."""
    parts = [f"{cls.display_name.split(' (')[0]}: {', '.join(m.id for m in cls.models())}"
             for cls in separator_classes() if cls.models()]
    return " · ".join(parts)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="SongScanner - terminal. Sin argumentos abre el menú interactivo.")
    parser.add_argument(
        "files", nargs="*", type=Path,
        help="Archivos de audio. Cada uno se carga como una pista y todas suenan a la vez "
             "(con --separate o --transcribe, solo se usa el primero).")

    sep = parser.add_argument_group("separación de stems")
    sep.add_argument("--separate", action="store_true", help="separa la cancion en stems y los carga como pistas junto a la original")
    sep.add_argument("--separator", default=default_separator(), choices=[s["id"] for s in available_separators()],
                     help="algoritmo: " + ", ".join(s["id"] for s in available_separators()))
    sep.add_argument("--model", help="modelo, en los separadores que tienen varios (por defecto, el suyo). "
                                     + _model_help())
    sep.add_argument("--device", default="auto", help="auto, cpu o cuda")
    sep.add_argument("--weights-dir", type=Path, help="carpeta con los pesos de los modelos (modo sin conexión)")
    sep.add_argument("--instruments", help="en los separadores que dejan elegir pistas (como Mega 53): las que se "
                                           "quieren, separadas por comas. Ej.: --instruments vocals,bass,violin,flute")
    sep.add_argument("--force", action="store_true", help="vuelve a separar aunque ya haya resultados guardados")

    tra = parser.add_argument_group("transcripción a MIDI")
    tra.add_argument("--transcribe", action="store_true", help="transcribe a MIDI los stems con altura (implica --separate)")
    tra.add_argument("--transcriber", default="basic_pitch", choices=[t["id"] for t in available_transcribers()], help="algoritmo: basic_pitch (IA) o demo (un solo tono, solo para pruebas)")
    tra.add_argument("--onset-threshold", type=float, default=0.5, help="Basic Pitch: sensibilidad al inicio de nota (más alto = menos notas)")
    tra.add_argument("--frame-threshold", type=float, default=0.3, help="Basic Pitch: sensibilidad a la duración de nota (más alto = notas más cortas)")

    parser.add_argument("--verbose", action="store_true", help="muestra el registro detallado en la consola")
    parser.add_argument("--version", action="version",
                        version=f"{about.APP_NAME} {about.VERSION} · {about.COPYRIGHT} · {about.LICENSE_NAME} "
                                "(licencias de terceros: THIRD_PARTY_LICENSES.md)")
    return parser


def run_classic(args: argparse.Namespace) -> int:
    """Modo con argumentos: prepara lo pedido y abre el reproductor (`quit` sale)."""
    console = Console()
    deps = Dependencies()
    if args.weights_dir:
        deps.weights_dir = args.weights_dir
    app = TerminalApp(console, deps)
    wants_processing = args.separate or args.transcribe

    try:
        songs = LibraryService().import_songs(args.files[:1] if wants_processing else args.files)
    except (FileNotFoundError, ValueError) as exc:
        console.write(f"ERROR: {exc}")
        return 1

    try:
        title, ctx = songs[0].title, None
        if not wants_processing:
            sources = {str(i): song.path for i, song in enumerate(songs)}
        else:
            info = {s["id"]: s for s in available_separators()}[args.separator]
            if not info["available"]:
                console.write(f"ERROR: {info['name']} no está disponible.\n  {info['reason']}")
                return 1
            stems = [n.strip() for n in (args.instruments or "").split(",") if n.strip()] or None
            options = options_for(args.separator, args.model, stems, deps.weights_dir,
                                  device=args.device)
            separator = deps.get_separator(args.separator, **options)
            report = run_separation(console, app.separation, songs[0].path, separator, force=args.force)
            if report is None:
                return 1

            sources = {"mix": songs[0].path, **report.stems}
            ctx = PlayerContext(title, songs[0].path, report.song_id, report.separator_key)
            if args.transcribe:
                tinfo = {t["id"]: t for t in available_transcribers()}[args.transcriber]
                if not tinfo["available"]:
                    console.write(f"ERROR: {tinfo['name']} no está disponible.\n  {tinfo['reason']}")
                    return 1
                topts = {}
                if args.transcriber == "basic_pitch":
                    topts = dict(onset_threshold=args.onset_threshold, frame_threshold=args.frame_threshold)
                run_transcription(console, app.transcription, songs[0].path,
                                  deps.get_transcriber(args.transcriber, **topts),
                                  separator_key=report.separator_key, force=args.force)
            app._load_midi(ctx)

        app.play_sources(title, sources, ctx)
        return 0
    except ExitApp:
        return 0
    finally:
        app._shutdown()


def main() -> int:
    args = build_parser().parse_args()
    setup_logging(level="DEBUG" if args.verbose else None, console=args.verbose)
    if not args.files and not (args.separate or args.transcribe):
        return run_interactive()
    if not args.files:
        build_parser().error("--separate y --transcribe necesitan un archivo de audio")
    return run_classic(args)


if __name__ == "__main__":
    sys.exit(main())
