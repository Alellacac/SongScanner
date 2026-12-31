from __future__ import annotations

# Los 128 instrumentos del estándar General MIDI (programa 0-127), para elegir instrumento por número o por nombre.

GM_NAMES: tuple[str, ...] = (
    "Acoustic Grand Piano", "Bright Acoustic Piano", "Electric Grand Piano", "Honky-tonk Piano", "Electric Piano 1",
    "Electric Piano 2", "Harpsichord", "Clavinet", "Celesta", "Glockenspiel", "Music Box", "Vibraphone", "Marimba",
    "Xylophone", "Tubular Bells", "Dulcimer", "Drawbar Organ", "Percussive Organ", "Rock Organ", "Church Organ",
    "Reed Organ", "Accordion", "Harmonica", "Tango Accordion", "Acoustic Guitar (nylon)", "Acoustic Guitar (steel)",
    "Electric Guitar (jazz)", "Electric Guitar (clean)", "Electric Guitar (muted)", "Overdriven Guitar",
    "Distortion Guitar", "Guitar Harmonics", "Acoustic Bass", "Electric Bass (finger)", "Electric Bass (pick)",
    "Fretless Bass", "Slap Bass 1", "Slap Bass 2", "Synth Bass 1", "Synth Bass 2", "Violin", "Viola", "Cello",
    "Contrabass", "Tremolo Strings", "Pizzicato Strings", "Orchestral Harp", "Timpani", "String Ensemble 1",
    "String Ensemble 2", "Synth Strings 1", "Synth Strings 2", "Choir Aahs", "Voice Oohs", "Synth Voice",
    "Orchestra Hit", "Trumpet", "Trombone", "Tuba", "Muted Trumpet", "French Horn", "Brass Section", "Synth Brass 1",
    "Synth Brass 2", "Soprano Sax", "Alto Sax", "Tenor Sax", "Baritone Sax", "Oboe", "English Horn", "Bassoon",
    "Clarinet", "Piccolo", "Flute", "Recorder", "Pan Flute", "Blown Bottle", "Shakuhachi", "Whistle", "Ocarina",
    "Lead 1 (square)", "Lead 2 (sawtooth)", "Lead 3 (calliope)", "Lead 4 (chiff)", "Lead 5 (charang)",
    "Lead 6 (voice)", "Lead 7 (fifths)", "Lead 8 (bass + lead)", "Pad 1 (new age)", "Pad 2 (warm)",
    "Pad 3 (polysynth)", "Pad 4 (choir)", "Pad 5 (bowed)", "Pad 6 (metallic)", "Pad 7 (halo)", "Pad 8 (sweep)",
    "FX 1 (rain)", "FX 2 (soundtrack)", "FX 3 (crystal)", "FX 4 (atmosphere)", "FX 5 (brightness)", "FX 6 (goblins)",
    "FX 7 (echoes)", "FX 8 (sci-fi)", "Sitar", "Banjo", "Shamisen", "Koto", "Kalimba", "Bagpipe", "Fiddle", "Shanai",
    "Tinkle Bell", "Agogo", "Steel Drums", "Woodblock", "Taiko Drum", "Melodic Tom", "Synth Drum", "Reverse Cymbal",
    "Guitar Fret Noise", "Breath Noise", "Seashore", "Bird Tweet", "Telephone Ring", "Helicopter", "Applause",
    "Gunshot",
)
assert len(GM_NAMES) == 128


def program_name(program: int) -> str:
    return GM_NAMES[int(program) & 0x7F]


def find_programs(text: str) -> list[int]:
    """Programas que encajan con `text`: un número 0-127 o parte del nombre en inglés (sin distinguir mayúsculas)."""
    text = text.strip().lower()
    if not text:
        return []
    if text.isdigit():
        number = int(text)
        return [number] if 0 <= number <= 127 else []
    return [i for i, name in enumerate(GM_NAMES) if text in name.lower()]


def resolve_program(text: str) -> int:
    """Un único programa a partir de número o nombre. ValueError si no existe o es ambiguo (el mensaje lista las opciones)."""
    matches = find_programs(text)
    if not matches:
        raise ValueError(f"No hay ningún instrumento «{text}». Usa un número 0-127 o parte del nombre (ej. violin, flute, 'electric bass').")
    exact = [i for i in matches if GM_NAMES[i].lower() == text.strip().lower()]
    if exact:
        return exact[0]
    if len(matches) > 1:
        options = ", ".join(f"{i} {GM_NAMES[i]}" for i in matches[:8])
        raise ValueError(f"«{text}» encaja con varios: {options}{'…' if len(matches) > 8 else ''}. Sé más concreto o usa el número.")
    return matches[0]
