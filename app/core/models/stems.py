from __future__ import annotations

STEM_NAMES = {
    "mix": "Mezcla original",
    "drums": "Batería",
    "bass": "Bajo",
    "other": "Otros instrumentos",
    "vocals": "Voz",
    "guitar": "Guitarra",
    "piano": "Piano",
    # Cabezas extra de MVSep Mega 53 (cuando se piden en el separador)
    "accordion": "Acordeón", "acoustic-guitar": "Guitarra acústica", "back-vocal": "Coros", "banjo": "Banjo",
    "bassoon": "Fagot", "bells": "Campanas", "bowed_strings": "Cuerda frotada", "brass": "Metales",
    "cello": "Violonchelo", "clarinet": "Clarinete", "congas": "Congas", "digital-piano": "Piano digital",
    "dobro": "Dobro", "double-bass": "Contrabajo", "electric-guitar": "Guitarra eléctrica", "flute": "Flauta",
    "french-horn": "Trompa", "glockenspiel": "Glockenspiel", "harmonica": "Armónica", "harp": "Arpa",
    "harpsichord": "Clavicémbalo", "hh": "Hi-hat", "keys": "Teclados", "kick": "Bombo", "lead-vocal": "Voz principal",
    "mandolin": "Mandolina", "marimba": "Marimba", "oboe": "Oboe", "organ": "Órgano", "percussion": "Percusión",
    "saxophone": "Saxofón", "sitar": "Sitar", "snare": "Caja", "strings": "Cuerdas", "synth": "Sintetizador",
    "tambourine": "Pandereta", "timpani": "Timbales", "toms": "Toms", "triangle": "Triángulo", "trombone": "Trombón",
    "trumpet": "Trompeta", "tuba": "Tuba", "ukulele": "Ukelele", "viola": "Viola", "violin": "Violín",
    "vocal": "Voz", "wind": "Viento", "wind-chimes": "Carillón de viento", "woodwind": "Madera",
}


# Las pistas sintetizadas (fase 9) llevan el id del stem + este sufijo: "bass" -> "bass_synth"
SYNTH_SUFFIX = "_synth"


def synth_track_id(stem: str) -> str:
    return stem + SYNTH_SUFFIX


def is_synth_track(track_id: str) -> bool:
    return track_id.endswith(SYNTH_SUFFIX)


# Copias de una pista en el reproductor («Duplicar pista»): mismo audio, otro id -> "bass~2", "bass~3"…
# No se guardan en disco: sirven para escuchar el mismo stem con otro instrumento sintetizado.
COPY_SEPARATOR = "~"


def copy_track_id(stem: str, number: int) -> str:
    return f"{base_stem(stem)}{COPY_SEPARATOR}{number}"


def base_stem(track_id: str) -> str:
    """El stem original de una pista: "bass~2" -> "bass", "bass~2_synth" -> "bass" (sin sufijo de síntesis)."""
    if is_synth_track(track_id):
        track_id = track_id[: -len(SYNTH_SUFFIX)]
    return track_id.split(COPY_SEPARATOR, 1)[0]


def copy_number(track_id: str) -> int:
    """0 si no es una copia; 2, 3… si lo es."""
    if is_synth_track(track_id):
        track_id = track_id[: -len(SYNTH_SUFFIX)]
    if COPY_SEPARATOR not in track_id:
        return 0
    try:
        return int(track_id.split(COPY_SEPARATOR, 1)[1])
    except ValueError:
        return 0


def stem_display_name(track_id: str, fallback: str | None = None) -> str:
    if is_synth_track(track_id):
        base = track_id[: -len(SYNTH_SUFFIX)]
        return f"{stem_display_name(base)} (sintetizado)"
    number = copy_number(track_id)
    if number:
        base = base_stem(track_id)
        return f"{STEM_NAMES.get(base, base)} ({number})"
    return STEM_NAMES.get(track_id, fallback or track_id)
