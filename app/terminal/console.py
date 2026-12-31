from __future__ import annotations

import queue
import signal
import sys
import shutil
import threading
import time
import traceback
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Optional, Sequence


class ExitApp(Exception):
    """El usuario escribió `exit` (o se cerró la entrada): salir del programa desde donde esté."""


class GoBack(Exception):
    """El usuario escribió `quit`: volver al menú anterior (en el menú principal, salir)."""


class JobStuck(Exception):
    """Se pidió cancelar un trabajo en segundo plano y no respondió: se abandona (el hilo queda aparte)."""


def _clock(seconds: float) -> str:
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"


@dataclass(frozen=True)
class Option:
    label: str
    value: Any
    note: str = ""



def fit_progress_message(message: str, room: int) -> str:
    """Recorta `message` a `room` caracteres conservando el final « · mm:ss» (el reloj) y poniendo «…» donde se corta."""
    if len(message) <= room:
        return message
    head, sep, clock = message.rpartition(" · ")
    tail = f"{sep}{clock}" if sep and len(clock) <= 8 else ""
    text = head if tail else message
    keep = max(1, room - len(tail) - 1)
    return f"{text[:keep]}…{tail}"[:room]


class Console:
    """
    Entrada/salida de la terminal con las reglas de navegación de SongScanner, válidas en CUALQUIER
    pregunta:

        quit   ->  GoBack: vuelve al menú anterior (en la raíz, sale)
        exit   ->  ExitApp: sale del programa desde donde estés

    Un único hilo lee la entrada estándar durante toda la vida del programa; mientras se espera una línea
    se llama a `pump()` (p. ej. `QCoreApplication.processEvents`), de modo que el AUDIO SIGUE SONANDO
    aunque el programa esté esperando que escribas.
    """

    def __init__(self, stdin=None, stdout=None, pump: Optional[Callable[[], None]] = None) -> None:
        self._stdin = stdin if stdin is not None else sys.stdin
        self._stdout = stdout if stdout is not None else sys.stdout
        self.pump = pump
        self._lines: "queue.Queue[Optional[str]]" = queue.Queue()
        self._reader: Optional[threading.Thread] = None

    # ---------------------------------------------------------------- salida

    def write(self, text: str = "", end: str = "\n") -> None:
        self._stdout.write(f"{text}{end}")
        self._stdout.flush()

    def progress(self, fraction: Optional[float], message: str) -> None:
        """Barra de progreso en la misma línea. `fraction=None`: no se sabe cuánto falta (muestra un indicador)."""
        width, room = self._progress_layout()
        message = fit_progress_message(message, room)
        if fraction is None:
            spin = "|/-\\"[int(time.monotonic() * 4) % 4]
            self._stdout.write(f"\r  [{spin:^{width}}] {'':>6}  {message:<{room}}")
        else:
            fraction = max(0.0, min(1.0, fraction))
            filled = int(width * fraction)
            self._stdout.write(f"\r  [{'#' * filled}{'-' * (width - filled)}] {fraction * 100:5.1f}%  {message:<{room}}")
        self._stdout.flush()

    @staticmethod
    def _progress_layout() -> tuple[int, int]:
        """(ancho de la barra, espacio para el texto) según el ancho de la terminal: la línea nunca debe pasar de una fila,
        o el retorno de carro (\\r) deja de poder reescribirla. Con terminales estrechas la barra se acorta."""
        columns = shutil.get_terminal_size((100, 24)).columns
        width = 30 if columns >= 100 else 16
        fixed = 3 + width + 2 + 6 + 2                       # «  [» + barra + «] » + «100.0%» + dos espacios
        return width, max(20, columns - fixed - 1)

    def progress_done(self) -> None:
        self._stdout.write("\n")
        self._stdout.flush()

    # --------------------------------------------------------------- entrada

    def _start_reader(self) -> None:
        if self._reader is not None:
            return

        def read() -> None:
            try:
                for line in self._stdin:
                    self._lines.put(line.rstrip("\r\n"))
            finally:
                self._lines.put(None)                      # fin de la entrada

        self._reader = threading.Thread(target=read, daemon=True)
        self._reader.start()

    def _read_line(self) -> Optional[str]:
        """Espera una línea sin bloquear el bucle de eventos. None = fin de la entrada."""
        self._start_reader()
        timeout = 0.005 if self.pump else 0.05
        while True:
            try:
                return self._lines.get(timeout=timeout)
            except queue.Empty:
                if self.pump:
                    self.pump()

    def ask(self, prompt: str) -> str:
        """Lee una línea. `quit` -> GoBack, `exit` (o Ctrl+C / fin de entrada) -> ExitApp."""
        self.write(prompt, end="")
        try:
            line = self._read_line()
        except KeyboardInterrupt:
            self.write()
            raise ExitApp() from None
        if line is None:
            self.write()
            raise ExitApp()
        text = line.strip()
        word = text.lower()
        if word == "exit":
            raise ExitApp()
        if word == "quit":
            raise GoBack()
        return text

    def confirm(self, question: str, default: bool = False) -> bool:
        hint = "[S/n]" if default else "[s/N]"
        while True:
            answer = self.ask(f"{question} {hint}: ").lower()
            if not answer:
                return default
            if answer in ("s", "si", "sí", "y", "yes"):
                return True
            if answer in ("n", "no"):
                return False
            self.write("  Responde 's' o 'n'.")

    def choose(self, title: str, options: Sequence[Option], *, footer: str = "") -> Any:
        return self.choose_groups(title, [("", options)], footer=footer)

    def choose_groups(
            self, title: str, groups: Sequence[tuple[str, Sequence[Option]]], *, footer: str = "",
    ) -> Any:
        """Lista numerada (con la numeración continua entre grupos) y devuelve el `value` elegido."""
        flat: list[Option] = []
        self.write()
        self.write(f"=== {title} ===")
        for heading, options in groups:
            if not options:
                continue
            if heading:
                self.write(f" {heading}")
            for option in options:
                flat.append(option)
                note = f"  — {option.note}" if option.note else ""
                self.write(f"   {len(flat)}) {option.label}{note}")
        if footer:
            self.write(f" {footer}")

        while True:
            answer = self.ask("> ")
            if answer.isdigit() and 1 <= int(answer) <= len(flat):
                return flat[int(answer) - 1].value
            self.write(f"  Elige un número entre 1 y {len(flat)}.")

    # ------------------------------------------------------- trabajos largos

    @staticmethod
    def _where(thread: threading.Thread) -> str:
        """En qué línea de código está AHORA el hilo de trabajo (para saber por qué parece colgado)."""
        frame = sys._current_frames().get(thread.ident)
        if frame is None:
            return "desconocido"
        importing = None
        walker = frame
        while walker is not None and importing is None:      # el módulo que se está importando ahora mismo
            if walker.f_code.co_name in ("_find_and_load", "_find_and_load_unlocked", "_load_unlocked"):
                importing = walker.f_locals.get("name")
            walker = walker.f_back
        entries = traceback.extract_stack(frame)[-2:]
        prefix = f"importando «{importing}» · " if importing else ""
        return prefix + " <- ".join(f"{'/'.join(e.filename.replace(chr(92), '/').split('/')[-2:])}:{e.lineno} {e.name}"
                           for e in reversed(entries))

    def run_background(
            self,
            work: Callable[[Callable[[Optional[float], str], None], Callable[[], bool], Callable[[str], None]], Any],
            *,
            cancel: Optional[threading.Event] = None,
            stall_after: float = 20.0,
            stall_every: float = 10.0,
            cancel_grace: float = 8.0,
            tick: float = 0.05,
    ) -> Any:
        """
        Ejecuta `work(progress, is_cancelled, line)` en un HILO y mantiene vivo el programa mientras tanto:

        - Sigue llamando a `pump()` (el bucle de eventos de Qt): LA MÚSICA NO SE PARA durante una carga,
          una separación o una instalación (antes, esas tareas bloqueaban el hilo principal).
        - Dibuja la barra con el TIEMPO TRANSCURRIDO, aunque el trabajo no informe de avances.
        - Si no hay avances en `stall_after` s, lo dice y muestra en qué línea de código está trabajando.
        - `work` informa con progress(fracción|None, texto) y line(texto) (esta imprime una línea sin romper la barra).
        - Devuelve el resultado de `work` o relanza su excepción. Si se cancela (`cancel`) y no responde en
          `cancel_grace` s, lanza JobStuck.
        """
        state = {"fraction": 0.0, "message": "", "changed": time.monotonic()}
        lines: "queue.Queue[str]" = queue.Queue()
        box: dict = {}

        def progress(fraction: Optional[float], message: str) -> None:
            state.update(fraction=fraction, message=message, changed=time.monotonic())

        def is_cancelled() -> bool:
            return cancel is not None and cancel.is_set()

        def target() -> None:
            try:
                box["result"] = work(progress, is_cancelled, lines.put)
            except BaseException as exc:                      # se relanza en el hilo principal
                box["error"] = exc

        thread = threading.Thread(target=target, name="trabajo", daemon=True)
        started = time.monotonic()
        thread.start()
        drawn, last_draw, last_stall, cancelled_at = False, 0.0, started, None

        def draw(now: float) -> None:
            nonlocal drawn, last_draw
            self.progress(state["fraction"], f"{state['message']} · {_clock(now - started)}")
            drawn, last_draw = True, now

        def flush_lines() -> None:
            nonlocal drawn
            while True:
                try:
                    text = lines.get_nowait()
                except queue.Empty:
                    return
                if drawn:
                    self.progress_done()
                    drawn = False
                self.write(text)

        while thread.is_alive():
            thread.join(tick)
            if self.pump:
                self.pump()
            now = time.monotonic()
            flush_lines()
            if now - last_draw >= 0.2:
                draw(now)
            idle = now - state["changed"]
            if idle >= stall_after and now - last_stall >= stall_every:
                last_stall = now
                if drawn:
                    self.progress_done()
                    drawn = False
                self.write(f"  … sin avances desde hace {_clock(idle)} (total {_clock(now - started)}). "
                           f"Sigue trabajando en: {self._where(thread)}")
            if is_cancelled():
                cancelled_at = cancelled_at or now
                if now - cancelled_at > cancel_grace and thread.is_alive():
                    if drawn:
                        self.progress_done()
                    raise JobStuck("el trabajo no responde a la cancelación y se abandona")

        flush_lines()
        draw(time.monotonic())
        if "error" in box:
            raise box["error"]
        return box.get("result")

    @contextmanager
    def cancellable(self) -> Iterator[threading.Event]:
        """Durante un trabajo largo, Ctrl+C lo CANCELA (activa el evento) en vez de cerrar el programa."""
        event = threading.Event()
        try:
            previous = signal.signal(signal.SIGINT, lambda *_: event.set())
        except ValueError:                                  # no estamos en el hilo principal
            previous = None
        try:
            yield event
        finally:
            if previous is not None:
                signal.signal(signal.SIGINT, previous)
