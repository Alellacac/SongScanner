"""Comprueba con el checkpoint REAL de Mega 53 que la red carga con strict=True y produce audio finito.
Uso:  python scripts/verify_mega53.py [carpeta_con_el_ckpt]   (si falta, se descarga: 1,37 GB)"""
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.processors.separation import mega53_separator as m  # noqa: E402

folder = Path(sys.argv[1]) if len(sys.argv) > 1 else None
path = m.download_weights(folder)
net = m.build_network()
print(net.load_state_dict(torch.load(path, map_location="cpu", weights_only=True), strict=True))
net.eval()
x = torch.randn(1, 2, 44100 * 2) * 0.1
start = time.time()
out = net(x, [m.INSTRUMENTS.index("piano")])
print("salida", tuple(out.shape), "finita:", bool(torch.isfinite(out).all()), f"{time.time() - start:.1f} s")
