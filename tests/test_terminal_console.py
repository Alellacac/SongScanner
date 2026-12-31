import io
import os
import signal
import sys
import threading
import time

import pytest

from app.terminal.console import Console, ExitApp, GoBack, Option
from terminal_helpers import ScriptedConsole


def test_quit_goes_back_and_exit_leaves_from_any_prompt():
    for word in ("quit", "QUIT", "  Quit  "):
        with pytest.raises(GoBack):
            ScriptedConsole([word]).ask("> ")
    for word in ("exit", "EXIT", " exit "):
        with pytest.raises(ExitApp):
            ScriptedConsole([word]).ask("> ")
    assert ScriptedConsole(["hola mundo "]).ask("> ") == "hola mundo"            # el resto pasa tal cual (sin espacios)


def test_end_of_input_leaves_the_program():
    with pytest.raises(ExitApp):
        ScriptedConsole([]).ask("> ")


def test_quit_and_exit_also_work_inside_choose_and_confirm():
    with pytest.raises(GoBack):
        ScriptedConsole(["quit"]).choose("T", [Option("a", 1)])
    with pytest.raises(ExitApp):
        ScriptedConsole(["exit"]).confirm("¿?")


def test_choose_numbers_are_continuous_across_groups_and_retries_on_bad_input():
    console = ScriptedConsole(["0", "x", "5", "3"])
    value = console.choose_groups("Título", [
        ("Instalados:", [Option("uno", "A", "nota A"), Option("dos", "B")]),
        ("Sin instalar:", [Option("tres", "C", "nota C")]),
    ], footer="pie")
    assert value == "C"
    text = console.text
    assert "=== Título ===" in text and "Instalados:" in text and "Sin instalar:" in text and "pie" in text
    assert "1) uno  — nota A" in text and "2) dos" in text and "3) tres  — nota C" in text
    assert text.count("Elige un número entre 1 y 3") == 3


def test_choose_skips_empty_groups():
    console = ScriptedConsole(["1"])
    assert console.choose_groups("T", [("Vacío:", []), ("Hay:", [Option("x", 7)])]) == 7
    assert "Vacío:" not in console.text


def test_confirm_defaults_and_retries():
    assert ScriptedConsole(["s"]).confirm("¿?") is True
    assert ScriptedConsole(["SÍ"]).confirm("¿?") is True
    assert ScriptedConsole(["no"]).confirm("¿?") is False
    assert ScriptedConsole([""]).confirm("¿?") is False
    assert ScriptedConsole([""]).confirm("¿?", default=True) is True
    console = ScriptedConsole(["quizás", "s"])
    assert console.confirm("¿?") is True and "Responde 's' o 'n'" in console.text


def test_progress_bar_is_clamped():
    out = io.StringIO()
    console = Console(stdin=io.StringIO(""), stdout=out)
    console.progress(-1, "a"); console.progress(2, "b"); console.progress(0.5, "mitad")
    text = out.getvalue()
    assert "[" + "-" * 30 + "]   0.0%" in text and "[" + "#" * 30 + "]" in text and "#" * 15 + "-" * 15 in text


@pytest.mark.skipif(sys.platform.startswith("win"), reason="envía SIGINT al propio proceso")
def test_ctrl_c_during_a_job_cancels_it_and_restores_the_handler():
    console = ScriptedConsole([])
    before = signal.getsignal(signal.SIGINT)
    with console.cancellable() as cancelled:
        assert not cancelled.is_set()
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(0.05)
        assert cancelled.is_set()
    assert signal.getsignal(signal.SIGINT) is before


def test_waiting_for_input_keeps_pumping_events():
    """El audio sigue sonando mientras esperas: `pump` se llama continuamente hasta que llega la línea."""
    read_end, write_end = os.pipe()
    stdin = os.fdopen(read_end, "r")
    pumped = []
    console = Console(stdin=stdin, stdout=io.StringIO(), pump=lambda: pumped.append(1))

    def type_later():
        time.sleep(0.2)
        os.write(write_end, b"hola\n")

    threading.Thread(target=type_later).start()
    assert console.ask("> ") == "hola"
    assert len(pumped) > 10                                                      # se bombeó mientras esperaba
    os.close(write_end)
    with pytest.raises(ExitApp):                                                 # al cerrarse la tubería: fin de entrada
        console.ask("> ")


# ============================================================ trabajos en segundo plano

import threading as _threading
import time as _time

from app.terminal.console import JobStuck
from terminal_helpers import ScriptedConsole as _Console


def test_run_background_returns_the_result_and_keeps_the_event_loop_alive():
    console = _Console([])
    pumps = []
    console.pump = lambda: pumps.append(1)

    def work(progress, is_cancelled, line):
        progress(0.5, "mitad")
        line("una línea informativa")
        _time.sleep(0.4)
        progress(1.0, "listo")
        return 42

    assert console.run_background(work) == 42
    assert len(pumps) >= 3                                   # el bucle de eventos (y el audio) siguió funcionando
    assert "una línea informativa" in console.text
    assert "100.0%" in console.text and "00:00" in console.text    # barra con tiempo transcurrido


def test_run_background_reraises_the_workers_exception_with_its_type():
    console = _Console([])

    def work(progress, is_cancelled, line):
        raise ValueError("fallo del trabajo")

    with pytest.raises(ValueError, match="fallo del trabajo"):
        console.run_background(work)


def test_a_silent_job_says_it_is_stalled_and_where_it_is_working():
    console = _Console([])

    def slow_function_name_for_test():
        _time.sleep(0.8)

    console.run_background(lambda p, c, l: slow_function_name_for_test(), stall_after=0.2, stall_every=0.2)
    assert "sin avances" in console.text
    assert "slow_function_name_for_test" in console.text         # dice en qué función está


def test_indeterminate_progress_has_no_percentage():
    console = _Console([])
    console.progress(None, "Collecting torch")
    assert "Collecting torch" in console.text and "%" not in console.text


def test_a_job_that_ignores_cancellation_is_abandoned():
    console = _Console([])
    cancel, release = _threading.Event(), _threading.Event()
    cancel.set()

    def stubborn(progress, is_cancelled, line):
        release.wait(5)

    try:
        with pytest.raises(JobStuck):
            console.run_background(stubborn, cancel=cancel, cancel_grace=0.2)
    finally:
        release.set()


def test_a_cooperative_job_stops_when_cancelled():
    console = _Console([])
    cancel = _threading.Event()

    def cooperative(progress, is_cancelled, line):
        while not is_cancelled():
            _time.sleep(0.01)
        return "cancelado"

    _threading.Timer(0.2, cancel.set).start()
    assert console.run_background(cooperative, cancel=cancel) == "cancelado"


def test_progress_line_keeps_the_clock_and_never_overflows(monkeypatch):
    import io
    import shutil
    from app.terminal.console import Console, fit_progress_message
    long = "A (scnet-scnet_large) sobre la mezcla: Separando la canción con muchos pasos · 01:23"
    cut = fit_progress_message(long, 40)
    assert len(cut) == 40 and cut.endswith(" · 01:23") and "…" in cut
    assert fit_progress_message("corto · 00:01", 40) == "corto · 00:01"
    for columns in (60, 80, 120):
        monkeypatch.setattr(shutil, "get_terminal_size", lambda fallback=None, c=columns: shutil.os.terminal_size((c, 24)))
        out = io.StringIO()
        Console(stdin=io.StringIO(""), stdout=out).progress(0.5, long)
        line = out.getvalue().lstrip("\r")
        assert len(line.rstrip()) < columns and "01:23" in line


def test_player_mute_and_solo_accept_lists_and_ranges():
    from app.terminal.player import TerminalPlayer

    class Track:
        def __init__(self, i): self.id, self.muted, self.solo = str(i), False, False

    class Signal:
        def connect(self, *_): pass
        def disconnect(self, *_): pass

    class Engine:
        error = finished = Signal()
        tracks = [Track(i) for i in range(13)]
        def set_muted(self, track_id, value): self.tracks[int(track_id)].muted = value
        def set_solo(self, track_id, value): self.tracks[int(track_id)].solo = value

    lines = []
    console = type("C", (), {"write": lambda self, text: lines.append(text)})()
    player = TerminalPlayer(Engine(), console)
    player.handle("mute 7 - 12")
    assert [t.id for t in Engine.tracks if t.muted] == ["7", "8", "9", "10", "11", "12"]
    player.handle("mute 8-9")                                   # el estado de la primera decide: se desmutean las dos
    assert [t.id for t in Engine.tracks if t.muted] == ["7", "10", "11", "12"]
    player.handle("solo 1,3,5-6")
    assert [t.id for t in Engine.tracks if t.solo] == ["1", "3", "5", "6"]
    player.handle("mute 99")
    assert "fuera de rango" in lines[-1]
    player.handle("mute 7 -")
    assert "rango mal escrito" in lines[-1]
