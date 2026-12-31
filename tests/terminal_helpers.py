"""Ayudas para probar la terminal: una consola guionizada y un 'mundo' de dependencias controlable."""
import io
import sys

from app.core.processors.separation.base import WeightsError
from app.terminal.catalog import CatalogItem
from app.terminal.console import Console
from app.terminal.installers import InstallPlan
from app.terminal.menu import Dependencies


class ScriptedConsole(Console):
    """Lee las líneas de una lista (como si las teclearas) y guarda todo lo que se imprime."""

    def __init__(self, lines):
        super().__init__(stdin=io.StringIO(""), stdout=io.StringIO())
        self._script = list(lines)

    def _read_line(self):
        if not self._script:
            return None                                   # fin de la entrada
        line = self._script.pop(0)
        self._stdout.write(f"{line}\n")                   # eco, para que el texto se lea como una sesión real
        return line

    @property
    def text(self) -> str:
        return self._stdout.getvalue()

    def count(self, fragment: str) -> int:
        return self.text.count(fragment)

    @property
    def unread(self) -> list:
        return self._script


class World:
    """Estado de instalación/descarga simulado, con registro de lo que el menú intentó hacer."""

    def __init__(self, tmp_path):
        self.ia_installed = False
        self.basic_installed = False
        self.models = {"scnet": True, "scnet_large": False, "modelo_c": False}
        self.installs, self.downloads = [], []
        self.install_ok = True
        self.can = (True, "")
        self.download_error = None
        self.weights_dir = tmp_path / "pesos"

    def separator_items(self):
        return [CatalogItem("scnet", "SCNet (IA)", self.ia_installed, "Separación por IA"),
                CatalogItem("demo", "Demo (reparto por frecuencias, NO es separación real)", True, "solo pruebas", True)]

    def model_items(self, separator_id, weights_dir=None):
        if separator_id != "scnet":
            return []
        return [CatalogItem(m, m, ok, f"descripción de {m}") for m, ok in self.models.items()]

    def transcriber_items(self):
        return [CatalogItem("basic_pitch", "Basic Pitch (IA)", self.basic_installed, "Transcripción polifónica"),
                CatalogItem("demo", "Demo (un solo tono a la vez, NO es Basic Pitch)", True, "solo pruebas", True)]

    def plan_for(self, component_id):
        return InstallPlan(f"plan {component_id}", ((sys.executable, "-m", "pip", "install", component_id),), "nota del plan")

    def can_install(self):
        return self.can

    def run_plan(self, plan, console):
        self.installs.append(plan.title)
        if self.install_ok:
            if "scnet" in plan.title:
                self.ia_installed = True
            if "basic_pitch" in plan.title:
                self.basic_installed = True
        return self.install_ok

    def download_model(self, separator_id, model, weights_dir, progress=None):
        if self.download_error:
            raise WeightsError(self.download_error)
        if progress:
            progress(0.5, "descargando")
            progress(1.0, "descargando")
        self.models[model] = True
        self.downloads.append((model, weights_dir))

    def deps(self, store, **overrides) -> Dependencies:
        values = dict(
            store=store, weights_dir=self.weights_dir,
            separator_items=self.separator_items, model_items=self.model_items,
            transcriber_items=self.transcriber_items, plan_for=self.plan_for, can_install=self.can_install,
            run_plan=self.run_plan, download_model=self.download_model)
        values.update(overrides)
        return Dependencies(**values)
