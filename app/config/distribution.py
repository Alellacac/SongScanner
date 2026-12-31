from __future__ import annotations

# QUÉ COMPONENTES INCLUYE ESTA VERSIÓN DE SONGSCANNER (y por qué).
#
# Cada componente declara su licencia. Lo que no se puede redistribuir (redistributable = False) funciona en tu copia,
# pero no entra en los ejecutables ni en el instalador. Los SEPARADORES no se escriben aquí: cada uno declara su
# licencia en su propia clase (code_license, weights_license, redistributable… en base.py) y registry.py los añade.
#
#   SONGSCANNER_DISTRIBUTION=full      (por defecto) todo lo que hay en esta copia
#   SONGSCANNER_DISTRIBUTION=release   solo lo que se puede redistribuir (lo que usan los ejecutables y el instalador)
#   SONGSCANNER_DISABLED=score,synth   además, apaga estos (separados por comas), en cualquier perfil
#   SONGSCANNER_ENABLED=score          y estos se vuelven a encender
#
# Un componente apagado DESAPARECE: no sale en ningún desplegable, menú ni ayuda de la terminal, no se ofrece
# instalarlo, y los botones que dependen de él (Partitura, Sintetizado) se ocultan. Si algo lo pidiera igualmente
# (p. ej. un ajuste viejo), el registro lo rechaza con un mensaje en vez de fallar.
# Para que además NO viaje dentro del ejecutable, songscanner.spec lee este mismo archivo (ver excluded_packages)
# y scripts/build.py --release construye con este perfil y comprueba que no se ha colado nada.
#
# Detalle de cada licencia, fuentes y cómo quitarlo a mano: THIRD_PARTY_LICENSES.md

import importlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

ENV_PROFILE, ENV_DISABLED, ENV_ENABLED = "SONGSCANNER_DISTRIBUTION", "SONGSCANNER_DISABLED", "SONGSCANNER_ENABLED"
FULL, RELEASE = "full", "release"

# Perfil «grabado» en el ejecutable: songscanner.spec escribe este archivo al compilar (build.py --release) y lo mete
# en el paquete junto a este módulo. Manda sobre el .env: lo que se quitó del ejecutable no se puede volver a encender
# (sus paquetes ya no están dentro). En desarrollo no existe y todo se decide con el .env.
BUILD_PROFILE_FILE = Path(__file__).with_name("build_profile.json")


@dataclass(frozen=True)
class Component:
    id: str
    name: str
    kind: str                      # separator / transcriber / feature
    code_license: str
    weights_license: str           # licencia del modelo / datos que usa (o «—»)
    redistributable: bool                 # ¿se puede redistribuir sin dudas?
    reason: str                    # por qué no (lo que ve el usuario si está apagado)
    packages: tuple[str, ...] = field(default_factory=tuple)   # paquetes de Python que se pueden excluir del ejecutable


COMPONENTS: dict[str, Component] = {c.id: c for c in (
    Component("basic_pitch", "Basic Pitch (Spotify)", "transcriber", "Apache-2.0", "Apache-2.0 (incluido)", True, ""),
    Component("drums_dsp", "Transcriptor de batería", "transcriber", "Propio", "—", True, ""),
    Component("score", "Partituras (music21 + dibujo propio)", "feature", "BSD-3-Clause (music21) + propio",
              "El corpus de music21 tiene obras con licencias no comerciales: se excluye del ejecutable", True,
              "La partitura no está incluida en esta versión.", ("music21",)),
    Component("synth", "Sintetizado (FluidSynth + SoundFont)", "feature", "LGPL-2.1 (FluidSynth), pyfluidsynth",
              "SoundFont: solo GeneralUser GS (licencia propia permisiva); NO TimGM6mb (GPL)", True,
              "La versión sintetizada no está incluida en esta versión.", ("fluidsynth",)),
    Component("museval", "museval (SDR de BSS Eval v4)", "feature", "MIT", "—", True,
              "museval no está incluido en esta versión.", ("museval", "musdb")),
)}


_separators_loaded = False


def register_separators(classes: Iterable) -> None:
    """registry.py añade aquí cada separador que encuentra, con la licencia que declara su clase."""
    global _separators_loaded
    _separators_loaded = True
    for cls in classes:
        COMPONENTS[cls.id] = Component(
            cls.id, cls.display_name, "separator", cls.code_license, cls.weights_license, cls.redistributable,
            cls.unavailable_reason, tuple(cls.packages))


def _ensure_separators() -> None:
    """Los separadores se conocen al importar registry.py: si nadie lo ha hecho aún, se hace ahora."""
    global _separators_loaded
    if not _separators_loaded:
        _separators_loaded = True
        importlib.import_module("app.core.processors.separation.registry")   # registra los separadores


def components() -> dict[str, Component]:
    """Todos los componentes (separadores incluidos)."""
    _ensure_separators()
    return COMPONENTS


def build_profile(path: Path = BUILD_PROFILE_FILE) -> dict:
    """{"profile": "release", "disabled": [...]} si el ejecutable se compiló con un perfil; {} si no."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def profile() -> str:
    baked = build_profile().get("profile")
    value = (baked or os.getenv(ENV_PROFILE, FULL)).strip().lower()
    return RELEASE if value == RELEASE else FULL


def _env_list(name: str) -> set[str]:
    return {part.strip().lower() for part in os.getenv(name, "").split(",") if part.strip()}


def disabled() -> set[str]:
    """Componentes apagados ahora mismo (según el perfil y las listas del .env)."""
    _ensure_separators()
    off = {cid for cid, c in COMPONENTS.items() if not c.redistributable} if profile() == RELEASE else set()
    off |= _env_list(ENV_DISABLED) & set(COMPONENTS)
    off -= _env_list(ENV_ENABLED)
    off |= set(build_profile().get("disabled", [])) & set(COMPONENTS)    # quitados del ejecutable: siempre apagados
    return off


def is_enabled(component_id: str) -> bool:
    return component_id not in disabled()


def includes(component_id: str) -> bool:
    """¿Está en esta copia y encendido? A diferencia de is_enabled, un separador cuyo archivo se ha borrado (o que
    no se reparte) da False: no se sabe ni que existió."""
    return component_id in components() and is_enabled(component_id)


def reason(component_id: str) -> str:
    component = components().get(component_id)
    if component is None:
        return ""
    return component.reason or f"{component.name} no está incluido en esta versión."


def build_profile_data() -> dict:
    """Lo que songscanner.spec graba en build_profile.json (perfil y componentes apagados al compilar)."""
    return {"profile": profile(), "disabled": sorted(disabled())}


def excluded_packages() -> list[str]:
    """Paquetes de Python que no hace falta meter en el ejecutable (los usa songscanner.spec)."""
    return sorted({p for cid in disabled() for p in COMPONENTS[cid].packages})
