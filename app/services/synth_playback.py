from __future__ import annotations

# Añade al AudioEngine las pistas sintetizadas (fase 9) junto a las originales, para poder compararlas
# (mute / solo). La sustitución automática de un stem por su versión sintetizada es la fase 10.

from pathlib import Path
from typing import Optional

from app.core.audio.audio_engine import AudioEngine
from app.core.audio.decoder import SAMPLE_RATE
from app.core.models.drums import is_drum_stem
from app.core.models.stems import stem_display_name, synth_track_id
from app.services.playback_loader import load_playback_audio
from app.services.synthesis_service import SynthesisReport


def add_synth_tracks(engine: AudioEngine, report: SynthesisReport, *, muted: bool = True) -> list[str]:
    # Devuelve los ids de pista añadidos. Si ya existía la versión sintetizada de un stem, se sustituye.
    # El audio se recorta a la duración de la sesión: la cola de la síntesis no debe alargar la canción.
    limit = int(engine.duration * SAMPLE_RATE) if engine.tracks else None
    added = []
    for stem, path in report.stems.items():
        track_id = synth_track_id(stem)
        data = load_playback_audio(path)
        if limit:
            data = data[:limit]
        if any(t.id == track_id for t in engine.tracks):
            engine.remove_track(track_id)
        engine.add_track(track_id, stem_display_name(track_id), data)
        if muted:
            engine.set_muted(track_id, True)
        added.append(track_id)
    return added


# ----------------------------------------------------------------------------------------------------
# Síntesis en vivo: sin archivos, el audio lo genera FluidSynth mientras suena y el instrumento se cambia al instante.

def build_live_synth_sources(midi: dict[str, Path], *, total_frames: Optional[int], soundfont=None,
                             programs: Optional[dict[str, int]] = None,
                             stems: Optional[list[str]] = None) -> list[tuple[str, int, object]]:
    """
    La parte PESADA de la síntesis en vivo (leer las notas y cargar el SoundFont, ~1 s por pista): no toca el motor
    de audio ni Qt, así que se puede ejecutar en un HILO sin interrumpir la música. Devuelve
    [(id de pista, programa, fuente)]; luego `attach_live_sources` las añade desde el hilo principal.
    """
    from app.core.synth.fluid import program_for
    from app.core.synth.live import LiveSynthSource
    from app.services.score_service import load_stem_notes
    from app.services.synthesis_service import SynthesisService

    wanted = [s for s in midi if stems is None or s in stems]
    loaded = {s: load_stem_notes(midi[s]) for s in wanted}
    loaded = {s: n for s, n in loaded.items() if n}
    if not loaded:
        raise ValueError("No hay notas que sintetizar: transcribe la canción primero.")
    sf2 = SynthesisService().resolve_soundfont(soundfont)
    built: list[tuple[str, int, object]] = []
    try:
        for stem, notes in loaded.items():
            program = program_for(stem, programs)
            built.append((synth_track_id(stem), program,
                          LiveSynthSource(notes, sf2, program, drums=is_drum_stem(stem), total_frames=total_frames)))
    except BaseException:
        for _t, _p, source in built:
            source.close()
        raise
    return built


def attach_live_sources(engine: AudioEngine, built: list[tuple[str, int, object]], *, muted: bool = True) -> dict[str, int]:
    # Rápido (solo registra las fuentes en el mezclador): se hace en el hilo principal.
    added: dict[str, int] = {}
    for track_id, program, source in built:
        if any(t.id == track_id for t in engine.tracks):
            engine.remove_track(track_id)                            # libera el sintetizador anterior
        engine.add_track(track_id, stem_display_name(track_id), source)
        if muted:
            engine.set_muted(track_id, True)
        added[track_id] = program
    return added


def live_total_frames(engine: AudioEngine) -> Optional[int]:
    return int(engine.duration * SAMPLE_RATE) if engine.tracks else None


def add_live_synth_tracks(engine: AudioEngine, midi: dict[str, Path], *, soundfont=None,
                          programs: Optional[dict[str, int]] = None, stems: Optional[list[str]] = None,
                          muted: bool = True) -> dict[str, int]:
    """
    Añade al motor una pista en vivo por cada stem con notas. Devuelve {id de pista: programa General MIDI}
    (en la batería, el número de KIT: 0 Standard, 24 Electronic, 32 Jazz...).
    Lanza SynthUnavailable si falta FluidSynth o el SoundFont (el mensaje explica cómo arreglarlo).
    Versión síncrona; la terminal usa build_live_synth_sources en un hilo y attach_live_sources en el principal.
    """
    built = build_live_synth_sources(midi, total_frames=live_total_frames(engine), soundfont=soundfont,
                                     programs=programs, stems=stems)
    return attach_live_sources(engine, built, muted=muted)


def live_source(engine: AudioEngine, track_id: str):
    for track in engine.tracks:
        if track.id == track_id and getattr(track.data, "is_live_source", False):
            return track.data
    return None


def set_live_program(engine: AudioEngine, track_id: str, program: int) -> bool:
    """Cambia el instrumento de una pista en vivo (suena en el siguiente bloque). False si no es una pista en vivo."""
    source = live_source(engine, track_id)
    if source is None:
        return False
    source.set_program(program)
    return True


def live_programs(engine: AudioEngine) -> dict[str, int]:
    return {t.id: t.data.program for t in engine.tracks if getattr(t.data, "is_live_source", False)}


def live_is_drums(engine: AudioEngine, track_id: str) -> bool:
    source = live_source(engine, track_id)
    return bool(source is not None and getattr(source, "drums", False))
