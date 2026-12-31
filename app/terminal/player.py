from __future__ import annotations

import math
from typing import Callable, Optional

from app.core.audio.audio_engine import AudioEngine
from app.terminal.console import Console
from app.terminal.jobs import fmt_time

HELP = """
Comandos del reproductor:
  play / pause / stop        control de reproducción (p = alterna play/pause)
  seek <seg>                 salta a un segundo concreto
  vol <pista> <0-100>        volumen de una pista
  mute <pistas>              activa/desactiva mute: «mute 3», «mute 1 3 5», «mute 7-12» o «mute 7 - 12»
  solo <pistas>              activa/desactiva solo (admite lo mismo)
  master <0-100>             volumen general
  status                     estado y pistas
  level                      pico de la mezcla desde la última vez (¿se recorta?)
{extras}  help                       esta ayuda
  quit                       volver al menú anterior        exit   salir del programa
(<pista> = número de la lista; <pistas> = varios números o un rango)
"""


class TerminalPlayer:
    """
    Interpreta los comandos del reproductor. NO lee la entrada ni sabe nada de `quit`/`exit`:
    de eso se encarga la Console. `extras` permite añadir comandos (midi, transcribe, export...).
    """

    def __init__(self, engine: AudioEngine, console: Console,
                 extras: Optional[dict[str, tuple[str, Callable[[list[str]], None]]]] = None) -> None:
        self.engine = engine
        self.console = console
        self.extras = extras or {}
        self._on_error = lambda message: console.write(f"ERROR: {message}")
        self._on_finished = lambda: console.write("\n(fin de la canción)")
        engine.error.connect(self._on_error)
        engine.finished.connect(self._on_finished)

    def close(self) -> None:
        """Desconecta las señales (el motor se reutiliza entre canciones: si no, los avisos saldrían repetidos)."""
        for signal, slot in ((self.engine.error, self._on_error), (self.engine.finished, self._on_finished)):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    def _track(self, token: str):
        tracks = self.engine.tracks
        index = int(token)
        if not 0 <= index < len(tracks):
            raise ValueError(f"Pista fuera de rango (0-{len(tracks) - 1})")
        return tracks[index]

    def _tracks(self, args: list[str]) -> list:
        # «3», «1 3 5», «7-12», «7 - 12», «1,3,5-6» -> pistas, sin repetir y en orden
        text = " ".join(args).replace(",", " ")
        text = " ".join(text.replace("-", " - ").split())
        tokens, numbers, i = text.split(), [], 0
        if not tokens:
            raise IndexError("falta el número de pista")
        while i < len(tokens):
            if tokens[i] == "-":
                raise ValueError("rango mal escrito (ejemplo: 7-12)")
            start = int(tokens[i])
            if i + 2 < len(tokens) + 0 and i + 1 < len(tokens) and tokens[i + 1] == "-":
                if i + 2 >= len(tokens):
                    raise ValueError("rango mal escrito (ejemplo: 7-12)")
                end = int(tokens[i + 2])
                if end < start:
                    start, end = end, start
                numbers.extend(range(start, end + 1))
                i += 3
            else:
                numbers.append(start)
                i += 1
        seen, result = set(), []
        for n in numbers:
            if n not in seen:
                seen.add(n)
                result.append(self._track(str(n)))
        return result

    def print_status(self) -> None:
        w = self.console.write
        w(f"[{self.engine.state.value}] {fmt_time(self.engine.position)} / {fmt_time(self.engine.duration)}")
        for i, t in enumerate(self.engine.tracks):
            flags = ("M" if t.muted else "-") + ("S" if t.solo else "-")
            w(f"  [{i}] {t.name:<25} vol={t.volume * 100:3.0f}%  {flags}")

    def print_level(self) -> None:
        """Nivel de lo que ha sonado desde la última vez: sirve para saber si la mezcla se pasa de 0 dBFS."""
        stats = self.engine.take_level_stats()
        if stats["seconds"] <= 0:
            self.console.write("  Aún no ha sonado nada desde la última medición.")
            return
        peak = stats["peak"]
        db = 20 * math.log10(peak) if peak > 0 else float("-inf")
        self.console.write(f"  Últimos {stats['seconds']:.1f} s: pico {peak:.2f} ({db:+.1f} dBFS), "
                           f"{stats['clipped_percent']:.2f}% de frames recortados.")
        if peak > 1.0:
            self.console.write("  La suma de pistas SE PASA de 0 dBFS y se recorta (distorsión). Baja 'master' o el volumen "
                               "de alguna pista; si suena la original junto a los stems, silencia una con 'mute'.")

    def help_text(self) -> str:
        extras = "".join(f"  {name:<26} {description}\n" for name, (description, _fn) in self.extras.items())
        return HELP.format(extras=extras)

    def handle(self, line: str) -> None:
        parts = line.split()
        if not parts:
            return
        command, args = parts[0].lower(), parts[1:]
        try:
            if command == "play":
                self.engine.play()
            elif command == "pause":
                self.engine.pause()
            elif command == "p":
                self.engine.toggle()
            elif command == "stop":
                self.engine.stop()
            elif command == "seek":
                self.engine.seek(float(args[0]))
            elif command == "vol":
                self.engine.set_volume(self._track(args[0]).id, float(args[1]) / 100)
            elif command == "mute":
                tracks = self._tracks(args)
                new = not tracks[0].muted                       # todas las pistas pasan al estado opuesto de la primera
                for track in tracks:
                    self.engine.set_muted(track.id, new)
            elif command == "solo":
                tracks = self._tracks(args)
                new = not tracks[0].solo
                for track in tracks:
                    self.engine.set_solo(track.id, new)
            elif command == "master":
                self.engine.set_master_volume(float(args[0]) / 100)
            elif command == "status":
                self.print_status()
            elif command == "level":
                self.print_level()
            elif command == "help":
                self.console.write(self.help_text())
            elif command in self.extras:
                self.extras[command][1](args)
            else:
                self.console.write("Comando desconocido. Escribe 'help'.")
        except (IndexError, ValueError) as exc:
            self.console.write(f"Uso incorrecto: {exc}")
