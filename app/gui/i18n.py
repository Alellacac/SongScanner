from __future__ import annotations

# Idiomas de la interfaz.
#
#   * Los textos se escriben en ESPAÑOL (idioma fuente) en Designer y en el código:
#       - en una clase de Qt:          self.tr("Texto")
#       - fuera de una clase:          translate("Contexto", "Texto")   (de este módulo)
#       - en una lista/diccionario:    QT_TRANSLATE_NOOP("Contexto", "Texto") y traducir al mostrarlo
#     Con variables: self.tr("Procesando «{0}»").format(titulo)   ← nunca f-strings dentro de tr()
#   * scripts/translations.py update  → busca los textos y actualiza app/gui/translations/songscanner_XX.ts
#   * Se traducen con Qt Linguist (pyside6-linguist) y build_ui.py los compila (.qm) dentro de los recursos.
#   * El idioma elegido se guarda en el .env como SONGSCANNER_LANGUAGE y se cambia EN CALIENTE: al instalar el
#     traductor, Qt manda LanguageChange a todas las ventanas y cada página se retraduce (Retranslatable).
#
# Para añadir un idioma: añádelo a LANGUAGES y sigue la guía (Parte F).

import os
from typing import Optional

from PySide6.QtCore import QCoreApplication, QEvent, QLibraryInfo, QLocale, QT_TRANSLATE_NOOP, QTranslator

# código → nombre del idioma EN ESE IDIOMA (así cada uno reconoce el suyo). El primero es el idioma fuente.
LANGUAGES = {
    "es": "Español",
    "en": "English",
}
SOURCE_LANGUAGE = "es"
ENV_KEY = "SONGSCANNER_LANGUAGE"
QM_RESOURCE = ":/i18n/songscanner_{0}.qm"

_translators: list[QTranslator] = []
_current = SOURCE_LANGUAGE


def translate(context: str, text: str) -> str:
    """Traduce fuera de una clase de Qt. El contexto agrupa los textos en Qt Linguist.
    Llámala SIEMPRE así, con el nombre «translate» y dos textos literales: es lo que busca lupdate."""
    return QCoreApplication.translate(context, text)


def resolve(code: Optional[str]) -> str:
    """'' / auto → idioma del sistema si lo tenemos; un código desconocido → idioma fuente."""
    code = (code or "").strip().lower()
    if code in LANGUAGES:
        return code
    system = QLocale.system().name().split("_")[0].lower()
    return system if system in LANGUAGES else SOURCE_LANGUAGE


def configured() -> str:
    """Lo que dice el .env (puede estar vacío = automático)."""
    return os.getenv(ENV_KEY, "")


def current() -> str:
    return _current


def install(code: Optional[str] = None) -> str:
    """Carga los traductores del idioma (por defecto el del .env). Devuelve el código aplicado."""
    global _current
    app = QCoreApplication.instance()
    language = resolve(configured() if code is None else code)
    for old in _translators:
        app.removeTranslator(old)
    _translators.clear()
    # 1) Textos propios de Qt (botones Sí/No, Cancelar, diálogos de archivo…). Qt está escrito en inglés.
    if language != "en":
        qt = QTranslator(app)
        if qt.load(f"qtbase_{language}", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            _translators.append(qt)
    # 2) Textos de SongScanner (escritos en español: el idioma fuente no necesita traductor)
    if language != SOURCE_LANGUAGE:
        ours = QTranslator(app)
        if ours.load(QM_RESOURCE.format(language)):
            _translators.append(ours)
    for translator in _translators:
        app.installTranslator(translator)       # Qt manda LanguageChange a todas las ventanas
    QLocale.setDefault(QLocale(language))
    _current = language
    return language


def set_language(code: str, persist: bool = True) -> str:
    """Cambia el idioma en caliente y (por defecto) lo guarda en el .env."""
    language = install(code)
    if persist:
        from app.gui import env_editor
        env_editor.set_env_value(ENV_KEY, code)
    os.environ[ENV_KEY] = code
    return language


class Retranslatable:
    """
    Mezcla para páginas y widgets con un .ui: cuando cambia el idioma vuelve a poner los textos del .ui
    (retranslateUi) y llama a retranslate(), donde cada clase rehace los textos que pone ella por código.
    Uso:  class LibraryPage(Retranslatable, QWidget): ...   (Retranslatable SIEMPRE primero)
    """

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.LanguageChange and hasattr(self, "ui"):
            self.ui.retranslateUi(self)
            self.retranslate()
        super().changeEvent(event)

    def retranslate(self) -> None:
        """Sobrescríbelo para rehacer los textos dinámicos (los que no vienen del .ui)."""


# ------------------------------------------------------------------------------- nombres de los stems
# Los nombres vienen del backend (app/core/models/stems.py, en español) y no se tocan: aquí se listan
# para que lupdate los encuentre y se traducen al mostrarlos con stem_name() (translate con una variable: lupdate no la ve,
# por eso hace falta la lista).
_STEM_NAMES_FOR_LUPDATE = [
    QT_TRANSLATE_NOOP("Stems", "Acordeón"), QT_TRANSLATE_NOOP("Stems", "Armónica"),
    QT_TRANSLATE_NOOP("Stems", "Arpa"), QT_TRANSLATE_NOOP("Stems", "Bajo"), QT_TRANSLATE_NOOP("Stems", "Banjo"),
    QT_TRANSLATE_NOOP("Stems", "Batería"), QT_TRANSLATE_NOOP("Stems", "Bombo"), QT_TRANSLATE_NOOP("Stems", "Caja"),
    QT_TRANSLATE_NOOP("Stems", "Campanas"), QT_TRANSLATE_NOOP("Stems", "Carillón de viento"),
    QT_TRANSLATE_NOOP("Stems", "Clarinete"), QT_TRANSLATE_NOOP("Stems", "Clavicémbalo"),
    QT_TRANSLATE_NOOP("Stems", "Congas"), QT_TRANSLATE_NOOP("Stems", "Contrabajo"),
    QT_TRANSLATE_NOOP("Stems", "Coros"), QT_TRANSLATE_NOOP("Stems", "Cuerda frotada"),
    QT_TRANSLATE_NOOP("Stems", "Cuerdas"), QT_TRANSLATE_NOOP("Stems", "Dobro"), QT_TRANSLATE_NOOP("Stems", "Fagot"),
    QT_TRANSLATE_NOOP("Stems", "Flauta"), QT_TRANSLATE_NOOP("Stems", "Glockenspiel"),
    QT_TRANSLATE_NOOP("Stems", "Guitarra"), QT_TRANSLATE_NOOP("Stems", "Guitarra acústica"),
    QT_TRANSLATE_NOOP("Stems", "Guitarra eléctrica"), QT_TRANSLATE_NOOP("Stems", "Hi-hat"),
    QT_TRANSLATE_NOOP("Stems", "Madera"), QT_TRANSLATE_NOOP("Stems", "Mandolina"),
    QT_TRANSLATE_NOOP("Stems", "Marimba"), QT_TRANSLATE_NOOP("Stems", "Metales"),
    QT_TRANSLATE_NOOP("Stems", "Mezcla original"), QT_TRANSLATE_NOOP("Stems", "Oboe"),
    QT_TRANSLATE_NOOP("Stems", "Otros instrumentos"), QT_TRANSLATE_NOOP("Stems", "Pandereta"),
    QT_TRANSLATE_NOOP("Stems", "Percusión"), QT_TRANSLATE_NOOP("Stems", "Piano"),
    QT_TRANSLATE_NOOP("Stems", "Piano digital"), QT_TRANSLATE_NOOP("Stems", "Saxofón"),
    QT_TRANSLATE_NOOP("Stems", "Sintetizador"), QT_TRANSLATE_NOOP("Stems", "Sitar"),
    QT_TRANSLATE_NOOP("Stems", "Teclados"), QT_TRANSLATE_NOOP("Stems", "Timbales"),
    QT_TRANSLATE_NOOP("Stems", "Toms"), QT_TRANSLATE_NOOP("Stems", "Triángulo"),
    QT_TRANSLATE_NOOP("Stems", "Trombón"), QT_TRANSLATE_NOOP("Stems", "Trompa"),
    QT_TRANSLATE_NOOP("Stems", "Trompeta"), QT_TRANSLATE_NOOP("Stems", "Tuba"),
    QT_TRANSLATE_NOOP("Stems", "Ukelele"), QT_TRANSLATE_NOOP("Stems", "Viento"), QT_TRANSLATE_NOOP("Stems", "Viola"),
    QT_TRANSLATE_NOOP("Stems", "Violonchelo"), QT_TRANSLATE_NOOP("Stems", "Violín"),
    QT_TRANSLATE_NOOP("Stems", "Voz"), QT_TRANSLATE_NOOP("Stems", "Voz principal"),
    QT_TRANSLATE_NOOP("Stems", "Órgano"),
]


def stem_name(track_id: str, fallback: Optional[str] = None) -> str:
    from app.core.models.stems import STEM_NAMES, SYNTH_SUFFIX, base_stem, copy_number, is_synth_track
    if is_synth_track(track_id):
        return translate("Stems", "{0} (sintetizado)").format(stem_name(track_id[: -len(SYNTH_SUFFIX)]))
    if copy_number(track_id):                                  # «Duplicar pista»: «Bajo (2)»
        return f"{stem_name(base_stem(track_id), fallback)} ({copy_number(track_id)})"
    spanish = STEM_NAMES.get(track_id)
    return translate("Stems", spanish) if spanish else (fallback or track_id)
