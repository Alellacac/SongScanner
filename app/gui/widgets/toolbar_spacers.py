from __future__ import annotations

# Huecos de verdad en las barras de herramientas (QToolBar), puestos desde Qt Designer.
#
# Un QToolBar no admite spacers en Designer (solo acciones y la rayita de separador). Convención:
#
#   actionSpacer, actionSpacer2, actionSpacer3…   → hueco que SE ESTIRA: lo que va detrás queda pegado
#                                                   a la derecha (como «Salir» abajo del menú lateral)
#   actionGap, actionGap2…                         → hueco FIJO de GAP_PX píxeles (separa sin línea)
#
# En Designer: Action Editor → New… → objectName «actionSpacer» (el texto da igual, p. ej. «⟷ espacio»)
# → arrástrala a la barra donde quieras el hueco. Puedes poner varias. Al arrancar, install_spacers()
# cambia cada una por un widget vacío que ocupa ese sitio.

from PySide6.QtWidgets import QSizePolicy, QToolBar, QWidget

SPACER_PREFIX = "actionSpacer"
GAP_PREFIX = "actionGap"
GAP_PX = 24


def install_spacers(root: QWidget) -> int:
    """Sustituye las acciones marcador de todas las barras de `root`. Devuelve cuántos huecos ha puesto."""
    count = 0
    for toolbar in root.findChildren(QToolBar):
        for action in list(toolbar.actions()):
            name = action.objectName()
            if not (name.startswith(SPACER_PREFIX) or name.startswith(GAP_PREFIX)):
                continue
            filler = QWidget(toolbar)
            filler.setObjectName(name.replace("action", "fill", 1))
            filler.setStyleSheet("background: transparent;")   # solo hueco: sin fondo propio
            if name.startswith(SPACER_PREFIX):
                filler.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            else:
                filler.setFixedWidth(GAP_PX)
            toolbar.insertWidget(action, filler)       # el hueco va justo donde estaba la acción…
            toolbar.removeAction(action)               # …y la acción marcador desaparece de la barra
            count += 1
    return count
