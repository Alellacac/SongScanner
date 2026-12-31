from __future__ import annotations

# Batería: convenciones comunes a la transcripción, la síntesis y la partitura.
#
# La batería no tiene "altura": en General MIDI cada NOTA es una PIEZA distinta (36 = bombo, 38 = caja, 42 = charles
# cerrado...) y va por el canal 10 (índice 9). SongScanner guarda las notas de batería como cualquier otra
# (NoteEvent), con el número de pieza en `pitch`, y el resto del programa solo necesita saber que el stem es de batería.

DRUM_STEMS = frozenset({"drums"})

KICK, SNARE, CLOSED_HAT, OPEN_HAT, CRASH = 36, 38, 42, 46, 49

# Piezas que sabe transcribir SongScanner (el resto del mapa GM se sintetiza bien si llega en un MIDI externo)
DRUM_PIECES: dict[int, str] = {
    KICK: "Bombo",
    SNARE: "Caja",
    CLOSED_HAT: "Charles cerrado",
    OPEN_HAT: "Charles abierto",
    CRASH: "Crash",
}

# Nombres de las demás piezas del mapa General MIDI (para etiquetar notas que no transcribimos nosotros)
GM_DRUM_NAMES: dict[int, str] = {
    35: "Bombo 2", 36: "Bombo", 37: "Rim", 38: "Caja", 39: "Palmas", 40: "Caja 2", 41: "Tom suelo grave",
    42: "Charles cerrado", 43: "Tom suelo", 44: "Charles pedal", 45: "Tom grave", 46: "Charles abierto",
    47: "Tom medio", 48: "Tom agudo", 49: "Crash", 50: "Tom muy agudo", 51: "Ride", 52: "China", 53: "Campana ride",
    54: "Pandereta", 55: "Splash", 56: "Cencerro", 57: "Crash 2", 59: "Ride 2",
}

# Kits de batería (bank 128) de los SoundFont tipo General MIDI: programa -> nombre
DRUM_KITS: dict[int, str] = {
    0: "Standard", 8: "Room", 16: "Power", 24: "Electronic", 25: "TR-808", 32: "Jazz", 40: "Brush", 48: "Orchestra",
}
DEFAULT_KIT = 0


def is_drum_stem(stem: str) -> bool:
    from app.core.models.stems import base_stem          # las copias ("drums~2") también son batería
    return stem in DRUM_STEMS or base_stem(stem) in DRUM_STEMS


def drum_name(pitch: int) -> str:
    return GM_DRUM_NAMES.get(int(pitch), f"Percusión {int(pitch)}")


def nearest_kit(program: int) -> int:
    # Un SoundFont puede no tener todos los kits: se usa el más cercano de los estándar.
    return min(DRUM_KITS, key=lambda k: (abs(k - int(program)), k))


def _norm(text: str) -> str:
    return text.strip().lower().replace("-", "").replace(" ", "")


def find_kits(text: str) -> list[int]:
    t = _norm(text)
    return [k for k, name in DRUM_KITS.items() if t in _norm(name)] if t else list(DRUM_KITS)


def resolve_kit(text: str) -> int:
    # «24», «electronic», «808»... -> programa del kit. ValueError si no existe o es ambiguo.
    t = text.strip()
    listing = ", ".join(f"{k} {v}" for k, v in DRUM_KITS.items())
    if t.isdigit() and int(t) in DRUM_KITS:
        return int(t)
    exact = [k for k, name in DRUM_KITS.items() if _norm(name) == _norm(t)]
    found = exact or find_kits(t)
    if len(found) == 1:
        return found[0]
    if not found:
        raise ValueError(f"No conozco el kit «{text}». Kits: {listing}")
    raise ValueError(f"«{text}» es ambiguo: " + ", ".join(f"{k} {DRUM_KITS[k]}" for k in found))
