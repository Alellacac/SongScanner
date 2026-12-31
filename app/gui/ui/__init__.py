# Paquete de las pantallas GENERADAS (ui_*.py) y de los recursos compilados (resources_rc.py).
#
# Red de seguridad: si un ui_*.py se genera sin --from-imports (pyside6-uic a mano, una conversión
# automática del IDE…), sale con «import resources_rc» en vez de «from . import resources_rc», y Python no
# lo encontraría. Al importar este paquete se registra también con ese nombre, así que funcionan las dos
# formas. Aun así, genera siempre con:  python scripts/build_ui.py
import sys

try:
    from . import resources_rc as _resources_rc
except ImportError:          # todavía no se ha ejecutado build_ui.py
    _resources_rc = None
else:
    sys.modules.setdefault("resources_rc", _resources_rc)
