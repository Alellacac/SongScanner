from __future__ import annotations

# Fase 9: del MIDI transcrito a audio sintetizado (un WAV por stem), guardado junto al MIDI:
#     <carpeta de la transcripción>/synth/<soundfont>/<stem>-p<programa>.wav
# Si el SoundFont o el instrumento cambian, el nombre cambia y no se reutiliza audio viejo. Sin Qt.

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.core.audio.wav import write_wav
from app.core.models.drums import is_drum_stem
from app.core.synth.fluid import (
    FluidSynthesizer, SynthesisCancelled, SynthUnavailable, prevent_clipping, program_for,
)
from app.core.synth.soundfont import HOW_TO_GET, find_soundfont, soundfont_key, user_soundfont_dir
from app.services.score_service import load_stem_notes

log = logging.getLogger(__name__)


@dataclass
class SynthesisReport:
    soundfont: Path
    stems: dict[str, Path]                    # stem -> WAV sintetizado
    programs: dict[str, int]
    from_cache: bool
    elapsed_seconds: float
    gains: dict[str, float] = field(default_factory=dict)      # <1 si hubo que bajar el nivel para no recortar


class SynthesisService:
    def resolve_soundfont(self, explicit: Optional[str | Path] = None) -> Path:
        from app.config.settings import settings
        path = find_soundfont(explicit or settings.SOUNDFONT_PATH or None)
        if path is None:
            raise SynthUnavailable(HOW_TO_GET.format(where=user_soundfont_dir()))
        return path

    def output_dir(self, midi: dict[str, Path], soundfont: Path) -> Path:
        return next(iter(midi.values())).parent / "synth" / soundfont_key(soundfont)

    def synthesize_song(
            self,
            midi: dict[str, Path],
            *,
            soundfont: Optional[str | Path] = None,
            programs: Optional[dict[str, int]] = None,
            stems: Optional[list[str]] = None,
            progress=None,
            is_cancelled=None,
            force: bool = False,
    ) -> SynthesisReport:
        # Sintetiza los stems que tengan notas. `programs` cambia el instrumento General MIDI de un stem
        # ({"bass": 34}). Los que ya estén hechos con el mismo SoundFont e instrumento se reutilizan.
        if not midi:
            raise ValueError("No hay MIDI: transcribe la canción primero.")
        wanted = [s for s in midi if stems is None or s in stems]
        if not wanted:
            raise ValueError("Ninguno de los stems pedidos tiene MIDI.")
        loaded = {s: load_stem_notes(midi[s]) for s in wanted}
        wanted = [s for s in wanted if loaded[s]]                  # un stem sin notas no genera audio (sería silencio)
        if not wanted:
            raise ValueError("Los stems pedidos no tienen ninguna nota que sintetizar.")
        sf2 = self.resolve_soundfont(soundfont)
        out_dir = self.output_dir(midi, sf2)
        report_programs = {s: program_for(s, programs) for s in wanted}
        paths = {s: out_dir / f"{s}-p{report_programs[s]}.wav" for s in wanted}
        say = progress or (lambda fraction, message: None)
        started = time.monotonic()

        pending = [s for s in wanted if force or not paths[s].is_file()]
        if not pending:
            say(1.0, "Síntesis reutilizada")
            return SynthesisReport(sf2, paths, report_programs, True, time.monotonic() - started)

        gains: dict[str, float] = {}
        out_dir.mkdir(parents=True, exist_ok=True)
        say(0.0, "Cargando SoundFont")
        with FluidSynthesizer(sf2) as synth:
            for i, stem in enumerate(pending):
                if is_cancelled and is_cancelled():
                    raise SynthesisCancelled()
                notes = loaded[stem]
                base, span = i / len(pending), 1 / len(pending)
                say(base, f"Sintetizando {stem}")
                audio = synth.render(
                    notes, report_programs[stem], drums=is_drum_stem(stem),
                    progress=lambda f, b=base, s=span, st=stem: say(b + s * f, f"Sintetizando {st}"),
                    is_cancelled=is_cancelled)
                audio, gains[stem] = prevent_clipping(audio)
                temp = paths[stem].with_name(f".{paths[stem].name}.tmp")
                write_wav(temp, audio)
                temp.replace(paths[stem])                         # atómico: nunca queda un WAV a medias
        say(1.0, "Listo")
        return SynthesisReport(sf2, paths, report_programs, False, time.monotonic() - started, gains)


def parse_synth_args(args: list[str]) -> dict:
    # 'bass=34 vocals=52 sf mi.sf2 force' -> kwargs para synthesize_song
    out: dict = {}
    programs: dict[str, int] = {}
    i = 0
    while i < len(args):
        word = args[i]
        if word.lower() == "force":
            out["force"] = True
        elif word.lower() in ("sf", "soundfont") and i + 1 < len(args):
            out["soundfont"] = " ".join(args[i + 1:])
            break
        elif "=" in word:
            stem, _, value = word.partition("=")
            if not value.isdigit() or not 0 <= int(value) <= 127:
                raise ValueError(f"El instrumento de «{stem}» debe ser un número General MIDI de 0 a 127.")
            programs[stem.lower()] = int(value)
        else:
            raise ValueError(f"No entiendo {word!r}. Uso: synth [bass=34] [sf ruta.sf2] [force]")
        i += 1
    if programs:
        out["programs"] = programs
    return out
