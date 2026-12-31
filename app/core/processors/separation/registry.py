from __future__ import annotations

# QUÉ SEPARADORES HAY. No hay que tocar este archivo para añadir uno: se buscan solos.
#
#   * cada «<nombre>_separator.py» de esta carpeta y de data/plugins/separators/ (esta segunda no se borra al
#     actualizar SongScanner, para los separadores de cada usuario)
#   * dentro, cada clase que herede de Separator (base.py), tenga `id` y no sea abstracta
#
# Si un archivo no carga (le falta una librería, tiene un error…), se avisa en el registro y se sigue sin él: un
# separador roto no impide abrir la aplicación. Si se borra el archivo de uno, desaparece de todas partes.

import importlib
import importlib.util
import inspect
import logging
import pkgutil
import sys
import threading
from pathlib import Path
from types import ModuleType
from typing import Optional, Sequence

from app.config import distribution
from app.core.processors.separation.base import Separator, SeparatorUnavailable

log = logging.getLogger(__name__)

PACKAGE = __name__.rsplit(".", 1)[0]                      # app.core.processors.separation
PLUGIN_SUFFIX = "_separator"


def plugins_dir() -> Path:
    from app.config.settings import settings
    return Path(settings.DATA_DIR) / "plugins" / "separators"


def _classes_in(module: ModuleType) -> list[type[Separator]]:
    return [obj for obj in vars(module).values()
            if isinstance(obj, type) and issubclass(obj, Separator) and obj.__module__ == module.__name__
            and not inspect.isabstract(obj) and vars(obj).get("registrable", True) and getattr(obj, "id", "")]


def _load_plugin(path: Path) -> ModuleType:
    name = f"songscanner_plugins.{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def discover() -> dict[str, type[Separator]]:
    """Busca los separadores (los de la aplicación y los de data/plugins/separators/) y los ordena."""
    found: dict[str, type[Separator]] = {}
    package = importlib.import_module(PACKAGE)
    modules = [(info.name, lambda n=info.name: importlib.import_module(f"{PACKAGE}.{n}"))
               for info in pkgutil.iter_modules(package.__path__) if info.name.endswith(PLUGIN_SUFFIX)]
    folder = plugins_dir()
    if folder.is_dir():
        modules += [(path.name, lambda p=path: _load_plugin(p)) for path in sorted(folder.glob(f"*{PLUGIN_SUFFIX}.py"))]
    for name, load in modules:
        try:
            module = load()
        except Exception:                                      # no tumba la aplicación: se sigue sin él
            log.exception("No se ha podido cargar el separador %s", name)
            continue
        for cls in _classes_in(module):
            if cls.id in found:
                log.warning("Separador «%s» repetido (%s): se usa el primero", cls.id, name)
                continue
            found[cls.id] = cls
    return dict(sorted(found.items(), key=lambda item: (item[1].order, item[1].display_name)))


_REGISTRY: dict[str, type[Separator]] = discover()
distribution.register_separators(_REGISTRY.values())       # su licencia decide si entra en la versión que se reparte


def separator_class(separator_id: Optional[str]) -> Optional[type[Separator]]:
    """La clase de un separador, o None si no existe en esta copia (p. ej. se ha borrado su archivo)."""
    return _REGISTRY.get(separator_id or "")


def separator_classes() -> list[type[Separator]]:
    """Los separadores incluidos en esta versión, en orden."""
    return [cls for sid, cls in _REGISTRY.items() if distribution.is_enabled(sid)]


def default_separator() -> str:
    """El separador por defecto de esta versión: el primero de los incluidos (el de menor `order`)."""
    return next((cls.id for cls in separator_classes()), "demo")


def available_separators() -> list[dict]:
    """Lista para mostrar en la GUI: id, nombre, si se puede usar y por qué no."""
    result = []
    for cls in separator_classes():                       # lo no incluido ni se nombra
        ok, reason = cls.availability()
        result.append({
            "id": cls.id,
            "name": cls.display_name,
            "description": cls.description,
            "available": ok,
            "reason": reason,
            "placeholder": cls.is_placeholder,
        })
    return result


def create_separator(separator_id: str, **options) -> Separator:
    if separator_id in _REGISTRY and not distribution.is_enabled(separator_id):
        raise SeparatorUnavailable(distribution.reason(separator_id))
    try:
        cls = _REGISTRY[separator_id]
    except KeyError:
        raise ValueError(
            f"Separador desconocido '{separator_id}'. Disponibles: {', '.join(_REGISTRY)}"
        ) from None
    return cls(**options)


def options_for(separator_id: str, model: Optional[str] = None, stems: Optional[Sequence[str]] = None,
                folder: Optional[Path] = None, **extra) -> dict:
    """Opciones del constructor según lo elegido (modelo, pistas). {} si el separador no existe.
    `extra` (device… de la terminal) solo se pasa si el constructor de ese separador lo acepta."""
    cls = separator_class(separator_id)
    if cls is None:
        return {}
    options = cls.options(model=model, stems=stems, folder=folder)
    accepted = inspect.signature(cls.__init__).parameters
    options.update({k: v for k, v in extra.items() if k in accepted and k not in options})
    return options


def make_separator(separator_id: str, model: Optional[str] = None, stems: Optional[Sequence[str]] = None,
                   folder: Optional[Path] = None) -> Separator:
    """El separador elegido en la interfaz (o la terminal), reutilizando la instancia si ya existía."""
    return get_separator(separator_id, **options_for(separator_id, model, stems, folder))


# Un separador por configuración, reutilizado entre canciones: así el modelo (que tarda en cargar y
# ocupa memoria) no se vuelve a crear cada vez que se separa una canción nueva.
_INSTANCES: dict[tuple, Separator] = {}
_LOCK = threading.Lock()


def get_separator(separator_id: str, **options) -> Separator:
    # Como create_separator, pero devuelve la MISMA instancia para las mismas opciones.
    key = (separator_id, tuple(sorted((k, str(v)) for k, v in options.items())))
    with _LOCK:
        instance = _INSTANCES.get(key)
        if instance is None:
            instance = create_separator(separator_id, **options)
            _INSTANCES[key] = instance
    return instance


def release_separators() -> None:
    # Libera todos los modelos cargados (al cerrar la aplicación o al necesitar memoria).
    with _LOCK:
        instances = list(_INSTANCES.values())
        _INSTANCES.clear()
    for instance in instances:
        instance.unload()
