from __future__ import annotations

import importlib
import importlib.util
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, Optional

from app.config.runtime import is_frozen
from app.terminal.console import Console, JobStuck


@dataclass(frozen=True)
class InstallPlan:
    """Qué se ejecutará para instalar un componente (se muestra al usuario antes de hacerlo)."""

    title: str
    commands: tuple[tuple[str, ...], ...]
    note: str = ""


def can_install() -> tuple[bool, str]:
    if is_frozen():
        return False, "Esta versión empaquetada no puede instalar paquetes (instálalos en el entorno de desarrollo)."
    if importlib.util.find_spec("pip") is None:
        return False, "pip no está disponible en este entorno de Python."
    return True, ""


def torch_command(platform: Optional[str] = None, python: Optional[str] = None) -> tuple[str, ...]:
    """
    pip install de PyTorch. En Linux SOLO CPU: la versión por defecto de PyPI arrastra varios GB de librerías CUDA
    de NVIDIA (licencia propietaria, ver Licencias.md). En Windows y macOS la rueda por defecto ya es solo CPU.
    """
    platform = platform or sys.platform
    command = [python or sys.executable, "-m", "pip", "install", "torch"]
    if platform.startswith("linux"):
        command += ["--index-url", "https://download.pytorch.org/whl/cpu"]
    return tuple(command)


def separator_plan(separator_cls, platform: Optional[str] = None, python: Optional[str] = None,
                   torch_installed: Optional[bool] = None) -> Optional[InstallPlan]:
    """Lo que hay que instalar para un separador, según lo que declara su clase (uses_torch, requirements).
    None si no necesita nada que se pueda instalar con pip."""
    if torch_installed is None:
        torch_installed = importlib.util.find_spec("torch") is not None
    commands = []
    if separator_cls.uses_torch and (not torch_installed or separator_cls.requirements):
        commands.append(torch_command(platform, python))
    if separator_cls.requirements:
        commands.append((python or sys.executable, "-m", "pip", "install", *separator_cls.requirements))
    if not commands:
        return None
    what = " + ".join(["PyTorch"] * bool(separator_cls.uses_torch) + list(separator_cls.requirements))
    return InstallPlan(f"{separator_cls.display_name} ({what})", tuple(commands),
                       "Es una descarga grande y puede tardar varios minutos.")


def basic_pitch_plan(python: Optional[str] = None) -> InstallPlan:
    """
    Basic Pitch SIN TensorFlow: usa el modelo ONNX que viene dentro del paquete (por eso `--no-deps` y
    `onnxruntime`). `setuptools<81` porque resampy (que Basic Pitch fija) importa pkg_resources.
    """
    py = python or sys.executable
    dependencies = ["numpy==1.26.4", "onnxruntime", "librosa", "mir_eval", "pretty_midi", "resampy<0.4.3",
                    "scikit-learn", "scipy", "setuptools<81", "soundfile", "typing-extensions"]
    return InstallPlan(
        "Basic Pitch (con onnxruntime, sin TensorFlow)",
        ((py, "-m", "pip", "install", *dependencies),
         (py, "-m", "pip", "install", "--no-deps", "basic-pitch==0.4.0")),
        "Descarga varias librerías científicas (librosa, scipy, scikit-learn...).",
    )


def pyfluidsynth_plan(python: Optional[str] = None) -> InstallPlan:
    py = python or sys.executable
    return InstallPlan("pyfluidsynth (enlace de Python a FluidSynth)",
                       ((py, "-m", "pip", "install", "pyfluidsynth==1.4.0"),),
                       "Solo es el enlace de Python; la librería nativa FluidSynth se descarga aparte.")


def museval_plan(python: Optional[str] = None) -> InstallPlan:
    py = python or sys.executable
    return InstallPlan("museval (SDR de BSS Eval v4, el de los artículos)",
                       ((py, "-m", "pip", "install", "museval==0.4.1"),),
                       "Licencia MIT. Descarga también musdb, pandas y simplejson (unos 40 MB).")


PLAN_FACTORIES: dict[str, Callable[[], InstallPlan]] = {
    "museval": museval_plan,
    "pyfluidsynth": pyfluidsynth_plan,
    "basic_pitch": basic_pitch_plan,
}


def plan_for(component_id: str) -> Optional[InstallPlan]:
    from app.config import distribution
    component = {"pyfluidsynth": "synth"}.get(component_id, component_id)
    if component in distribution.components() and not distribution.is_enabled(component):
        return None                                      # no incluido en esta versión: nunca se ofrece instalarlo
    factory = PLAN_FACTORIES.get(component_id)
    if factory:
        return factory()
    from app.core.processors.separation.registry import separator_class
    cls = separator_class(component_id)                  # los separadores dicen ellos mismos qué necesitan
    return separator_plan(cls) if cls else None


_KEY_LINES = re.compile(r"^(Collecting|Downloading|Installing collected|Successfully|ERROR|WARNING:|Looking in|Building|Preparing)")


def default_runner(command: tuple[str, ...], console: Console) -> int:
    """
    Ejecuta un comando (pip) en segundo plano: se ve el tiempo transcurrido y la última línea de pip,
    la música sigue sonando y Ctrl+C lo cancela. pip imprime muchísimo: solo se muestran las líneas clave.
    """
    def work(progress, is_cancelled, line) -> int:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   encoding="utf-8", errors="replace")
        try:
            for text in process.stdout:
                text = text.rstrip()
                if is_cancelled():
                    process.terminate()
                    break
                if text:
                    progress(None, text[:34])
                if _KEY_LINES.match(text):
                    line("    " + text[:110])
        finally:
            process.stdout.close()
        return process.wait()

    with console.cancellable() as cancelled:
        try:
            code = console.run_background(work, cancel=cancelled, stall_after=60.0)
        except JobStuck:
            code = -1
        console.progress_done()
        if cancelled.is_set():
            console.write("  Instalación cancelada.")
            return -1
        return code


def run_plan(
        plan: InstallPlan,
        console: Console,
        runner: Callable[[tuple[str, ...], Console], int] = default_runner,
) -> bool:
    """Ejecuta los comandos en orden y para al primer fallo. True si todo terminó bien."""
    for number, command in enumerate(plan.commands, start=1):
        console.write(f"  [{number}/{len(plan.commands)}] {' '.join(command)}")
        try:
            code = runner(command, console)
        except OSError as exc:
            console.write(f"  ERROR: no se pudo ejecutar el comando: {exc}")
            return False
        if code != 0:
            console.write(f"  ERROR: el comando terminó con código {code}.")
            return False
    importlib.invalidate_caches()                      # para que este mismo proceso vea lo recién instalado
    return True
