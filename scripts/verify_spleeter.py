"""
Comprueba nuestra implementación de Spleeter contra el grafo ORIGINAL de TensorFlow (model.meta).
Necesita TensorFlow (solo para esta verificación; la aplicación NO lo usa):
    pip install tensorflow-cpu
    python scripts/verify_spleeter.py 4stems|5stems  CARPETA
CARPETA = el .tar.gz oficial DESCOMPRIMIDO ENTERO (hace falta model.meta, que la aplicación no guarda).
Resultado esperado: error relativo ~1e-5 en todos los stems (así se verificó el 4/11/2026).
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
import numpy as np  # noqa: E402
import tensorflow.compat.v1 as tf  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.processors.separation.spleeter_separator import (  # noqa: E402
    Spleeter4StemsSeparator, Spleeter5StemsSeparator)

package = sys.argv[1] if len(sys.argv) > 1 else "4stems"
cls = {"4stems": Spleeter4StemsSeparator, "5stems": Spleeter5StemsSeparator}[package]
if len(sys.argv) < 3:
    sys.exit(__doc__)
sep = cls(device="cpu", weights_dir=Path(sys.argv[2]))

rng = np.random.default_rng(0)
n = 44100 * 14
t = np.arange(n) / 44100
env = 0.5 + 0.5 * np.sin(2 * np.pi * 2 * t)
wav = np.stack([0.25 * np.sin(2 * np.pi * 220 * t) + 0.15 * np.sin(2 * np.pi * 1760 * t) * env + 0.05 * rng.standard_normal(n) * env,
                0.25 * np.sin(2 * np.pi * 220 * t) + 0.15 * np.sin(2 * np.pi * 1320 * t) * env + 0.05 * rng.standard_normal(n) * env],
               1).astype(np.float32)

tf.disable_eager_execution()
graph = tf.Graph()
with graph.as_default():
    saver = tf.train.import_meta_graph(str(sep._weights_dir / "model.meta"))
    # La salida de cada stem es el StridedSlice de nivel superior con forma (None, 2), en orden de instrumento.
    outs = [o.outputs[0] for o in graph.get_operations()
            if o.type == "StridedSlice" and o.name.count("/") == 0 and o.outputs[0].shape.rank == 2
            and o.outputs[0].shape.as_list() == [None, 2]]
    with tf.Session(graph=graph) as session:
        saver.restore(session, str(sep._weights_dir / "model"))
        reference = session.run(outs, {"waveform:0": wav})

ours = sep.separate(wav, 44100)
for name, ref in zip(sep.stems, reference):
    err = float(np.abs(ours[name] - ref).max())
    print(f"{name:8s} máx|ref|={np.abs(ref).max():.4f}  error máx={err:.2e}  relativo={err / (np.abs(ref).max() + 1e-12):.1e}")
