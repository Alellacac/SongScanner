"""
Último paso de install.ps1 / install.sh. Se ejecuta con el Python ya instalado en la carpeta destino:

    python install_finish.py <carpeta SongScanner del instalador> <carpeta destino>

Hace lo mismo que la versión original (copia la aplicación, quita lo que SongScanner no usa con slim.py, recoge las
licencias con third_party.py, audita FFmpeg y crea el lanzador; si algo de licencias no cuadra, la instalación se da
por fallida), pero:

  * Lo que no depende entre sí corre EN PARALELO: copia de la aplicación (varios hilos), optimización de paquetes
    (slim) y auditoría de FFmpeg. Las licencias esperan a copia + slim, como antes.
  * Cada TICK segundos (10 por defecto) imprime el avance real: % global, qué tareas van, cuáles faltan y si el
    proceso está activo o parece parado. Los mensajes llevan el prefijo «[Paso final NN%]», que install.ps1 /
    install.sh leen para mover su porcentaje total.
  * Si una tarea falla, lo dice con el motivo y para el resto inmediatamente (código de salida 1).
"""
from __future__ import annotations

import inspect
import os
import re
import shutil
import sys
import sysconfig
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from importlib import metadata
from pathlib import Path

try:  # el instalador lee esta salida como UTF-8 (con -I no valen PYTHONIOENCODING ni PYTHONUTF8)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
except Exception:  # noqa: BLE001
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slim  # noqa: E402
import third_party  # noqa: E402

WINDOWS = sys.platform.startswith("win")
REQUIRED = ["app", "licenses", *third_party.NOTICE_FILES, ".env"]
KEEP = {".env"}                    # al actualizar se respetan los ajustes del usuario (y data/, que no viene)
FORBIDDEN = re.compile(r"^(tensorflow.*|tf-keras|keras|tensorboard.*|nvidia-.*)$")
TICK = 10.0                        # segundos entre informes de avance (máximo)
STALL_WARN = 60.0                  # segundos sin actividad medible antes de avisar
COPY_THREADS = 8

LOG_FILE: Path | None = None
_LOG_LOCK = threading.Lock()


class InstallError(Exception):
    """Fallo esperado de la instalación (se muestra el mensaje, sin traza)."""


# ---------------------------------------------------------------------------------------------------------
#  Registro
# ---------------------------------------------------------------------------------------------------------
def log(message: str, level: str = "INFO") -> None:
    pct = TRACKER.percent() if "TRACKER" in globals() else 0
    tag = {"WARN": "AVISO: ", "ERROR": "ERROR: "}.get(level, "")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _LOG_LOCK:
        print(f"[Paso final {pct:3d}%] {tag}{message}", flush=True)
        if LOG_FILE:
            try:
                with LOG_FILE.open("a", encoding="utf-8") as stream:
                    stream.write(f"[{stamp}] [{level}] {message}\n")
            except OSError:
                pass


def die(message: str | None = None) -> None:
    """Para todo ya: un hilo que falla no debe dejar que el resto siga minutos como si nada."""
    if message:
        log(message, "ERROR")
    log("Se cancela el resto de la preparación final. La instalación NO se ha completado.", "ERROR")
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    finally:
        os._exit(1)


# ---------------------------------------------------------------------------------------------------------
#  Medida de actividad del proceso (para distinguir «trabajando» de «parado»)
# ---------------------------------------------------------------------------------------------------------
def io_operations() -> int:
    try:
        if WINDOWS:
            import ctypes
            from ctypes import wintypes

            class IoCounters(ctypes.Structure):
                _fields_ = [(n, ctypes.c_ulonglong) for n in (
                    "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                    "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            kernel32.GetProcessIoCounters.argtypes = [wintypes.HANDLE, ctypes.POINTER(IoCounters)]
            counters = IoCounters()
            if kernel32.GetProcessIoCounters(kernel32.GetCurrentProcess(), ctypes.byref(counters)):
                return counters.ReadOperationCount + counters.WriteOperationCount + counters.OtherOperationCount
        else:
            total = 0
            with open("/proc/self/io", encoding="ascii") as stream:
                for line in stream:
                    key, _, value = line.partition(":")
                    if key in ("syscr", "syscw"):
                        total += int(value)
            return total
    except Exception:  # noqa: BLE001
        pass
    return 0


class Activity:
    def __init__(self) -> None:
        self.cpu = time.process_time()
        self.io = io_operations()
        self.time = time.monotonic()
        self.last_active = time.monotonic()

    def sample(self) -> tuple[str, float]:
        """Devuelve (texto, segundos desde la última actividad medible)."""
        cpu, io, now = time.process_time(), io_operations(), time.monotonic()
        d_cpu, d_io, dt = cpu - self.cpu, io - self.io, max(now - self.time, 0.001)
        if d_cpu > 0.05 or d_io > 0:
            self.last_active = now
        self.cpu, self.io, self.time = cpu, io, now
        return f"actividad: CPU +{d_cpu:.1f}s, E/S +{d_io} operaciones en {dt:.0f}s", now - self.last_active


# ---------------------------------------------------------------------------------------------------------
#  Seguimiento de tareas y avance
# ---------------------------------------------------------------------------------------------------------
class Task:
    def __init__(self, name: str, weight: int, total: int = 0) -> None:
        self.name, self.weight, self.total = name, weight, total
        self.done = 0
        self.state = "pendiente"          # pendiente | en curso | hecha | omitida
        self.started = 0.0
        self.finished = 0.0
        self.detail = ""                  # texto libre (lo que está haciendo ahora)
        self.fixed_fraction: float | None = None
        self.probe = None                 # callable() -> str, se llama en cada informe

    def fraction(self) -> float:
        if self.state in ("hecha", "omitida"):
            return 1.0
        if self.state == "en curso":
            if self.fixed_fraction is not None:
                return min(self.fixed_fraction, 0.99)
            if self.total > 0:
                return min(self.done / self.total, 0.99)
        return 0.0


class Tracker:
    def __init__(self) -> None:
        self.tasks: list[Task] = []
        self.lock = threading.Lock()

    def add(self, task: Task) -> Task:
        self.tasks.append(task)
        return task

    def percent(self) -> int:
        weight = sum(t.weight for t in self.tasks) or 1
        return int(sum(t.weight * t.fraction() for t in self.tasks) * 100 / weight)

    def report(self) -> None:
        pct = self.percent()
        now = time.monotonic()
        done = sum(1 for t in self.tasks if t.state in ("hecha", "omitida"))
        log(f"Avance: faltan {100 - pct}% | tareas terminadas {done}/{len(self.tasks)}")
        for task in self.tasks:
            if task.state != "en curso":
                continue
            extra = ""
            if task.probe:
                try:
                    extra = task.probe()
                except Exception:  # noqa: BLE001
                    extra = ""
            if task.total > 0 and task.fixed_fraction is None:
                extra = f"{task.done}/{task.total} ({100 * task.done // task.total}%) " + extra
            text = " ".join(part for part in (task.detail, extra) if part)
            log(f"   EN CURSO  {task.name}: {text.strip()} [{int(now - task.started)}s]")
        waiting = [t.name for t in self.tasks if t.state == "pendiente"]
        if waiting:
            log("   PENDIENTE " + ", ".join(waiting))


TRACKER = Tracker()
_STOP = threading.Event()


def reporter() -> None:
    activity = Activity()
    last_warn = 0.0
    while not _STOP.wait(TICK):
        TRACKER.report()
        text, idle = activity.sample()
        log(f"   {text}")
        if idle >= STALL_WARN and time.monotonic() - last_warn >= STALL_WARN:
            last_warn = time.monotonic()
            log(f"Sin actividad medible desde hace {idle:.0f}s. Puede estar esperando a un subproceso (p. ej. FFmpeg), "
                "al disco o al antivirus; el proceso sigue vivo y no se cancela.", "WARN")


def run_task(task: Task, function):
    """Ejecuta una tarea. Si falla, lo dice y para todo (no deja la instalación a medias en silencio)."""
    task.state, task.started = "en curso", time.monotonic()
    log(f"Inicio: {task.name}")
    try:
        result = function(task)
    except InstallError as error:
        die(f"{task.name}: {error}")
    except BaseException as error:  # noqa: BLE001
        log(traceback.format_exc().rstrip(), "ERROR")
        die(f"{task.name}: fallo inesperado ({type(error).__name__}: {error})")
    task.state, task.finished = "hecha", time.monotonic()
    log(f"Hecho: {task.name} en {int(task.finished - task.started)}s")
    return result


# ---------------------------------------------------------------------------------------------------------
#  Tareas
# ---------------------------------------------------------------------------------------------------------
def plan_copy(src: Path, dest: Path) -> tuple[list[tuple[Path, Path]], list[tuple[Path, Path]]]:
    """Lista de (origen, destino) de ficheros y carpetas a copiar; borra antes las carpetas de la versión anterior."""
    files: list[tuple[Path, Path]] = []
    folders: list[tuple[Path, Path]] = []
    for source in sorted(src.iterdir()):
        target = dest / source.name
        if source.name == "installer" or (source.name in KEEP and target.exists()):
            log(f"Se omite {source.name} (componente del instalador o configuración existente).")
            continue
        if target.is_dir():
            shutil.rmtree(target)                  # actualización: sin restos de la versión anterior
        if source.is_dir():
            for root, names, filenames in os.walk(source, followlinks=True):
                names[:] = [n for n in names if n != "__pycache__"]
                relative = Path(root).relative_to(source)
                folders.append((Path(root), target / relative))
                files.extend((Path(root) / f, target / relative / f) for f in filenames if f != "__pycache__")
        elif source.name != "__pycache__":
            files.append((source, target))
    return files, folders


def copy_app(src: Path, dest: Path, task: Task) -> None:
    files, folders = plan_copy(src, dest)
    for _, target in folders:
        target.mkdir(parents=True, exist_ok=True)
    task.total = len(files)
    task.detail = "ficheros copiados"
    lock = threading.Lock()

    def copy_one(pair: tuple[Path, Path]) -> None:
        shutil.copy2(*pair)
        with lock:
            task.done += 1

    with ThreadPoolExecutor(max_workers=COPY_THREADS) as pool:
        for future in [pool.submit(copy_one, pair) for pair in files]:
            future.result()                        # propaga el primer error
    for source, target in folders:                 # como copytree: conservar fechas y permisos de las carpetas
        try:
            shutil.copystat(source, target)
        except OSError:
            pass
    missing = [name for name in REQUIRED if not (dest / name).exists()]
    if missing:
        raise InstallError(f"faltan en el instalador: {', '.join(missing)}")
    (dest / "data").mkdir(exist_ok=True)


def _accepts_progress(function) -> bool:
    try:
        return "progress" in inspect.signature(function).parameters
    except (TypeError, ValueError):
        return False


def optimise(dest: Path, task: Task) -> None:
    """slim.slim y slim.slim_python, uno detrás de otro (el intérprete contiene site-packages: no pueden solaparse).
    Con el slim.py nuevo informa de lo que hace («buscar» y «borrar»); con el antiguo (sin `progress`) funciona igual,
    pero sin avance, y la búsqueda puede tardar minutos."""
    python = Path(sys.base_prefix).resolve()
    steps = ("paso 1/2: paquetes de Python (site-packages)", "paso 2/2: archivos prescindibles del intérprete")

    def reporter_for(index: int):
        def progress(phase: str, done: int, total: int, text: str) -> None:
            if phase == "buscar":                      # búsqueda: 0-30 % del paso
                inner = 0.30 * done / max(total, 1)
                label = f"buscando qué sobra ({done}/{total}: {text})"
                if done == total:
                    log(f"Optimización {steps[index].split(':')[0]}: {text}.")
            else:                                      # borrado: 30-100 % del paso, por elementos borrados
                inner = 0.30 + 0.70 * (done / total if total else 1.0)
                label = f"borrando {done}/{total} elementos ({text})"
                if done == 0 and total:
                    log(f"Optimización {steps[index].split(':')[0]}: se borran {total} elementos con varios hilos.")
            task.fixed_fraction = (index + inner) / 2
            task.detail = f"{steps[index]} - {label}"
        return progress

    task.detail = steps[0]
    task.fixed_fraction = 0.0
    if _accepts_progress(slim.slim):
        freed = slim.slim(Path(sysconfig.get_paths()["purelib"]), progress=reporter_for(0))
        task.detail, task.fixed_fraction = steps[1], 0.5
        freed += slim.slim_python(python, progress=reporter_for(1))
    else:
        log("slim.py es una versión antigua (sin informe de avance y con una búsqueda muy lenta). "
            "Sustituye scripts/slim.py por la nueva.", "WARN")
        freed = slim.slim(Path(sysconfig.get_paths()["purelib"]))
        task.detail, task.fixed_fraction = steps[1], 0.5
        freed += slim.slim_python(python)
    task.fixed_fraction = 1.0
    log(f"Quitado lo que SongScanner no usa: {freed / 2**20:.0f} MB")


def installed_packages(task: Task) -> list[str]:
    names: list[str] = []
    distributions = list(metadata.distributions())
    task.total = len(distributions) * 2             # la primera mitad: comprobar; la segunda: licencias
    task.detail = "comprobando paquetes instalados"
    for dist in distributions:
        raw_name = dist.metadata["Name"] or "paquete-desconocido"
        name = third_party.normalize(raw_name)
        if FORBIDDEN.match(name):
            raise InstallError(f"se ha instalado «{name}», que no se puede repartir. Revisa requirements.txt.")
        if name == "torch" and "+cu" in dist.version:
            raise InstallError(f"se ha instalado PyTorch con CUDA ({dist.version}); tiene que ser la versión CPU.")
        names.append(raw_name)
        task.done += 1
    log(f"{len(names)} paquetes de Python comprobados: ninguno prohibido.")
    return names


def collect_licenses(dest: Path, task: Task) -> None:
    target = dest / "licenses" / "python"
    shutil.rmtree(target, ignore_errors=True)
    names = installed_packages(task)

    def written() -> str:                           # medida real: lo que third_party ya ha dejado en disco
        try:
            count = sum(1 for _ in os.scandir(target))
        except OSError:
            count = 0
        task.done = max(task.done, len(names) + min(count, len(names)))
        return f"(aprox.: {count} entradas en licenses/python para {len(names)} paquetes)"

    task.detail = "recogiendo la licencia de cada paquete"
    task.probe = written
    entries = third_party.collect_python_licenses(names, target, licenses_dir=dest / "licenses")
    task.probe = None
    task.done = task.total - 1
    missing = [e.name for e in entries if "⚠" in e.note]
    if missing:
        raise InstallError("paquetes sin archivo de licencia (añádelos a FALLBACK en scripts/third_party.py): "
                           + ", ".join(missing))
    if third_party.copy_python_license(target, licenses_dir=dest / "licenses") is None:
        raise InstallError("no se encuentra la licencia del intérprete de Python.")
    log(f"Licencias de {len(entries)} paquetes de Python en licenses/python/")


def check_ffmpeg(dest: Path, task: Task) -> None:
    folder = dest / "vendor" / "ffmpeg"
    if not (folder / ("ffmpeg.exe" if WINDOWS else "ffmpeg")).is_file():
        raise InstallError("no se ha descargado FFmpeg.")
    task.detail = "auditando licencia y componentes (ejecuta ffmpeg; puede tardar si el antivirus lo analiza)"
    problems = third_party.audit_ffmpeg(folder)
    if problems:
        raise InstallError("; ".join(problems))
    (folder / "SOURCE.txt").write_text(
        f"FFmpeg {third_party.ffmpeg_version(folder)} - compilación LGPL de BtbN (https://github.com/BtbN/FFmpeg-Builds).\n"
        "Licencia: GNU Lesser General Public License v2.1 o posterior (LICENSE.txt).\n"
        "Código fuente: https://ffmpeg.org/download.html\n", encoding="utf-8")


def write_launcher(dest: Path, task: Task) -> None:
    if WINDOWS:
        (dest / "SongScanner.bat").write_text(
            '@echo off\r\ncd /d "%~dp0"\r\nstart "" "python\\pythonw.exe" -m app\r\n', encoding="ascii")
    else:
        launcher = dest / "SongScanner.sh"
        launcher.write_text('#!/bin/sh\ncd "$(dirname "$0")" && exec python/bin/python3 -m app "$@"\n')
        launcher.chmod(0o755)
    (dest / ".songscanner-installed").write_text(   # permite desinstalar desde Opciones (app/core/uninstall.py)
        "Instalado con install.ps1 / install.sh. Para desinstalar: Opciones → Componentes, o borra esta carpeta.\n",
        encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------
def main() -> None:
    global LOG_FILE
    if len(sys.argv) != 3:
        raise SystemExit("Uso: install_finish.py <origen SongScanner> <destino>")
    src, dest = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    LOG_FILE = dest / "logs" / "install_finish.log"
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    log(f"Preparación final. Origen: {src} | Destino: {dest}")

    python = Path(sys.base_prefix).resolve()
    do_slim = python.is_relative_to(dest)             # nunca el Python del sistema: solo el de la carpeta instalada
    t_copy = TRACKER.add(Task("copia de la aplicación", 10))
    t_slim = TRACKER.add(Task("optimización de paquetes", 40))
    t_ffmpeg = TRACKER.add(Task("auditoría de FFmpeg", 15))
    t_lic = TRACKER.add(Task("licencias de los paquetes", 30))
    t_end = TRACKER.add(Task("lanzador y marca de instalación", 5))
    if not do_slim:
        log("Se omite la optimización: el intérprete no está dentro de la carpeta destino.", "WARN")
        t_slim.state = "omitida"

    threading.Thread(target=reporter, name="avance", daemon=True).start()
    log("Se lanzan en paralelo: copia de la aplicación, optimización de paquetes y auditoría de FFmpeg. "
        f"Se informa del avance cada {TICK:.0f}s como máximo.")
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="tarea") as pool:
        f_copy = pool.submit(run_task, t_copy, lambda t: copy_app(src, dest, t))
        f_slim = pool.submit(run_task, t_slim, lambda t: optimise(dest, t)) if do_slim else None
        f_ffmpeg = pool.submit(run_task, t_ffmpeg, lambda t: check_ffmpeg(dest, t))
        f_copy.result()                                # las licencias necesitan licenses/ copiado y slim terminado
        if f_slim:
            f_slim.result()
        run_task(t_lic, lambda t: collect_licenses(dest, t))
        f_ffmpeg.result()
    run_task(t_end, lambda t: write_launcher(dest, t))
    TRACKER.report()
    log("Preparación final completada correctamente.")
    _STOP.set()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001
        log(traceback.format_exc().rstrip(), "ERROR")
        die(f"error inesperado: {type(exc).__name__}: {exc}")
