"""
Separadores Spleeter (Deezer) de 4 stems (voz, batería, bajo, resto) y 5 stems (añade piano).
Un único fichero para los dos modelos (comparten todo salvo la lista de instrumentos y el archivo de pesos).

CÓMO FUNCIONA SIN TENSORFLOW
  Los pesos oficiales son checkpoints de TensorFlow. Para no obligar a instalar TensorFlow (cientos de MB y
  choques con NumPy), este fichero trae un lector mínimo del formato de checkpoint (SSTable + protobuf) y
  reimplementa en PyTorch la U-Net, la STFT y las máscaras. Se comprobó contra el grafo original de
  TensorFlow (scripts/verify_spleeter.py); la comprobación numérica está descrita allí.

LICENCIAS (resumen; detalle en THIRD_PARTY_LICENSES.md)
  - La arquitectura reimplementa la de deezer/spleeter: Copyright (c) 2019-present, Deezer SA. — MIT
    (aviso en NOTICE y licenses/MIT-Deezer-Spleeter.txt).
  - Pesos: MIT. Lo dicen los propios autores en el artículo de JOSS (2020): «Spleeter source code and pre-trained
    models are available on github and distributed under a MIT license». No van dentro del ejecutable: se
    descargan de la release oficial v1.4.0 de github.com/deezer/spleeter al primer uso.

LIMITACIONES CONOCIDAS (del modelo, no de esta implementación)
  - Corta por encima de ~11 kHz (solo estima los 1024 primeros bins de 2049).
  - Calidad inferior a SCNet/BS-RoFormer; el piano de 5 stems es débil.
"""
from __future__ import annotations

import gc
import importlib.util
import logging
import os
import shutil
import struct
import sys
import tarfile
import urllib.request
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from app.config.settings import settings
from app.core.processors.separation.base import (
    CancelCheck,
    ProgressCallback,
    SeparationCancelled,
    Separator,
    SeparatorUnavailable,
)

log = logging.getLogger(__name__)

RELEASE_URL = "https://github.com/deezer/spleeter/releases/download/v1.4.0/"
SAMPLE_RATE = 44100
FRAME = 4096              # ventana de la STFT
HOP = 1024
BINS = 1024               # bins que ve la red (hasta ~11 kHz)
BLOCK = 512               # fotogramas por bloque de la red (≈ 11,9 s)
EPSILON = 1e-10
FILES = ("model.index", "model.data-00000-of-00001")


def _open_url(url: str):
    # Con tiempo límite: sin él, una conexión colgada bloquearía la separación para siempre.
    return urllib.request.urlopen(url, timeout=60)


def default_weights_dir() -> Path:
    return settings.MODELS_DIR / "spleeter"


# ------------------------------------------------------------------ lector de checkpoints de TensorFlow

def _varint(buf: bytes, i: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        byte = buf[i]
        i += 1
        result |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80:
            return result, i


def _block_entries(block: bytes) -> list[tuple[bytes, bytes]]:
    count = struct.unpack("<I", block[-4:])[0]
    end = len(block) - 4 - 4 * count
    i, key, entries = 0, b"", []
    while i < end:
        shared, i = _varint(block, i)
        extra, i = _varint(block, i)
        length, i = _varint(block, i)
        key = key[:shared] + block[i:i + extra]
        i += extra
        entries.append((key, block[i:i + length]))
        i += length
    return entries


def _read_block(data: bytes, offset: int, size: int) -> bytes:
    if data[offset + size] != 0:
        raise ValueError("bloque comprimido: formato de checkpoint no soportado")
    return data[offset:offset + size]


def _fields(buf: bytes) -> dict[int, list]:
    i, fields = 0, {}
    while i < len(buf):
        tag, i = _varint(buf, i)
        number, wire = tag >> 3, tag & 7
        if wire == 0:
            value, i = _varint(buf, i)
        elif wire == 2:
            length, i = _varint(buf, i)
            value, i = buf[i:i + length], i + length
        elif wire == 5:
            value, i = buf[i:i + 4], i + 4
        elif wire == 1:
            value, i = buf[i:i + 8], i + 8
        else:
            raise ValueError(f"tipo de campo protobuf no soportado: {wire}")
        fields.setdefault(number, []).append(value)
    return fields


def read_tf_checkpoint(folder: Path) -> dict[str, np.ndarray]:
    """Lee los tensores float32 de un checkpoint TF2 (model.index + model.data-00000-of-00001)."""
    index = (Path(folder) / FILES[0]).read_bytes()
    data = (Path(folder) / FILES[1]).read_bytes()
    footer = index[-48:]
    _, pos = _varint(footer, 0)
    _, pos = _varint(footer, pos)                                  # metaíndice (no hace falta)
    offset, pos = _varint(footer, pos)
    size, pos = _varint(footer, pos)                               # bloque de índice
    tensors: dict[str, np.ndarray] = {}
    for _, handle in _block_entries(_read_block(index, offset, size)):
        block_offset, j = _varint(handle, 0)
        block_size, j = _varint(handle, j)
        for key, value in _block_entries(_read_block(index, block_offset, block_size)):
            if not key:
                continue                                           # cabecera del paquete
            entry = _fields(value)
            if entry.get(1, [0])[0] != 1:                          # solo float32 (se salta global_step)
                continue
            shape = [_fields(d).get(1, [0])[0] for d in _fields(entry[2][0]).get(2, [])] if 2 in entry else []
            start, length = entry.get(4, [0])[0], entry.get(5, [0])[0]
            tensors[key.decode()] = np.frombuffer(data[start:start + length], dtype="<f4").reshape(shape)
    return tensors


# --------------------------------------------------------------------------------------- red (torch)

def build_unet():
    """U-Net de un instrumento (idéntica a la de Spleeter; inferencia: BatchNorm con estadísticas fijas)."""
    import torch
    from torch import nn
    import torch.nn.functional as F

    enc_channels = (2, 16, 32, 64, 128, 256, 512)
    dec_channels = (256, 128, 64, 32, 16, 1)

    class UNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.enc = nn.ModuleList(
                [nn.Conv2d(enc_channels[i], enc_channels[i + 1], 5, stride=2) for i in range(6)])
            self.enc_bn = nn.ModuleList([nn.BatchNorm2d(c, eps=1e-3) for c in enc_channels[1:]])
            ups, in_ch = [], 512
            for i, out_ch in enumerate(dec_channels):
                ups.append(nn.ConvTranspose2d(in_ch, out_ch, 5, stride=2))
                in_ch = out_ch * 2 if i < 5 else out_ch
            self.dec = nn.ModuleList(ups)
            self.dec_bn = nn.ModuleList([nn.BatchNorm2d(c, eps=1e-3) for c in dec_channels])
            self.out = nn.Conv2d(1, 2, 4, dilation=2)

        @staticmethod
        def _same_down(conv, x):
            # TensorFlow 'SAME' con stride 2 y núcleo 5 sobre tamaño par: 1 antes y 2 después.
            return conv(F.pad(x, (1, 2, 1, 2)))

        @staticmethod
        def _same_up(conv, x):
            # Transpuesta con 'SAME': el resultado completo mide 2n+3 y TF se queda con [1 : 1+2n].
            y = conv(x)
            h, w = x.shape[-2] * 2, x.shape[-1] * 2
            return y[..., 1:1 + h, 1:1 + w]

        @torch.no_grad()
        def forward(self, x):                                      # x: (b, 2, T, F) magnitud -> logits
            skips, h = [], x
            for i, (conv, bn) in enumerate(zip(self.enc, self.enc_bn)):
                c = self._same_down(conv, h)
                skips.append(c)
                if i < 5:
                    h = F.elu(bn(c))
            up = c                                                  # Spleeter alimenta el decodificador con conv6 "crudo"
            for i in range(6):
                up = self.dec_bn[i](F.elu(self._same_up(self.dec[i], up)))
                if i < 5:
                    up = torch.cat([skips[4 - i], up], dim=1)       # dropout solo en entrenamiento
            return self.out(F.pad(up, (3, 3, 3, 3)))                 # logits de la máscara (b, 2, T, F)

    return UNet()


def unet_state_from_tf(tensors: dict[str, np.ndarray], instrument: int) -> dict:
    """Pasa las variables de TF del instrumento `instrument` a un state_dict de PyTorch."""
    import torch

    def conv(name):          # TF (alto, ancho, entrada, salida) -> PyTorch (salida, entrada, alto, ancho)
        return torch.from_numpy(np.ascontiguousarray(tensors[f"{name}/kernel"].transpose(3, 2, 0, 1)))

    def bias(name):
        return torch.from_numpy(tensors[f"{name}/bias"].copy())

    def bn(prefix, name):
        return {
            f"{prefix}.weight": torch.from_numpy(tensors[f"{name}/gamma"].copy()),
            f"{prefix}.bias": torch.from_numpy(tensors[f"{name}/beta"].copy()),
            f"{prefix}.running_mean": torch.from_numpy(tensors[f"{name}/moving_mean"].copy()),
            f"{prefix}.running_var": torch.from_numpy(tensors[f"{name}/moving_variance"].copy()),
        }

    def suffix(base, n):
        return base if n == 0 else f"{base}_{n}"

    state = {}
    for i in range(6):
        name = suffix("conv2d", instrument * 7 + i)
        state[f"enc.{i}.weight"], state[f"enc.{i}.bias"] = conv(name), bias(name)
        state.update(bn(f"enc_bn.{i}", suffix("batch_normalization", instrument * 12 + i)))
        name = suffix("conv2d_transpose", instrument * 6 + i)
        state[f"dec.{i}.weight"], state[f"dec.{i}.bias"] = conv(name), bias(name)       # (alto, ancho, salida, entrada)
        state.update(bn(f"dec_bn.{i}", suffix("batch_normalization", instrument * 12 + 6 + i)))
    name = suffix("conv2d", instrument * 7 + 6)
    state["out.weight"], state["out.bias"] = conv(name), bias(name)
    return state


class _SpleeterBase(Separator):
    instruments: tuple[str, ...] = ()
    softmax = False                    # True: máscaras con softmax entre instrumentos (modelo de 5 stems)
    package = ""                       # nombre del .tar.gz de la release
    tar_bytes = 0                      # tamaño esperado del .tar.gz (comprobación de descarga completa)

    code_license = "MIT"
    weights_license = ("MIT: «source code and pre-trained models … distributed under a MIT license» (artículo JOSS "
                       "de los autores, 2020). Se descargan de los releases oficiales de deezer/spleeter.")
    uses_torch = True
    has_weights = True

    @classmethod
    def weights_downloaded(cls, model: Optional[str] = None, folder: Optional[Path] = None) -> bool:
        return cls(weights_dir=folder).weights_ready()

    @classmethod
    def weights_size(cls, model: Optional[str] = None, online: bool = False) -> int:
        return cls.tar_bytes

    @classmethod
    def fetch_weights(cls, model: Optional[str] = None, progress: Optional[ProgressCallback] = None,
                      folder: Optional[Path] = None) -> None:
        cls(weights_dir=folder).download_weights(progress)

    @classmethod
    def delete_weights(cls, model: Optional[str] = None) -> None:
        shutil.rmtree(default_weights_dir() / cls.package, ignore_errors=True)

    def __init__(self, device: str = "auto", weights_dir: Optional[Path] = None,
                 threads: Optional[int] = None) -> None:
        self._device_choice = device
        self._weights_dir = Path(weights_dir) if weights_dir else default_weights_dir() / self.package
        self._threads = threads
        self._nets: Optional[list] = None
        self._device_used: Optional[str] = None

    @property
    def stems(self) -> tuple[str, ...]:
        return self.instruments

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        if importlib.util.find_spec("torch") is None:
            return False, "Falta instalar: torch (ver requirements-fases-futuras.txt; en Linux, PyTorch solo CPU)."
        return True, ""

    # ----------------------------------------------------------------- pesos

    def weights_ready(self) -> bool:
        return all((self._weights_dir / name).is_file() for name in FILES)

    def weights_status(self) -> str:
        return "local" if self.weights_ready() else "remote"

    def download_weights(self, progress: Optional[ProgressCallback] = None,
                         opener: Callable = _open_url) -> Path:
        """Descarga el .tar.gz oficial (a un .part), extrae solo model.index y model.data-* y lo borra."""
        if self.weights_ready():
            return self._weights_dir
        self._weights_dir.mkdir(parents=True, exist_ok=True)
        archive = self._weights_dir / (self.package + ".tar.gz.part")
        try:
            with opener(RELEASE_URL + self.package + ".tar.gz") as response, open(archive, "wb") as out:
                total = int(response.headers.get("Content-Length") or self.tar_bytes or 1)
                done = 0
                while True:
                    block = response.read(1 << 20)
                    if not block:
                        break
                    out.write(block)
                    done += len(block)
                    if progress:
                        progress(min(1.0, done / total), f"Descargando {done // 10**6}/{total // 10**6} MB")
            with tarfile.open(archive, "r:gz") as tar:
                for member in tar.getmembers():
                    base = Path(member.name).name
                    if base in FILES and member.isfile():       # solo estos dos; nunca rutas del archivo
                        data = tar.extractfile(member).read()
                        tmp = self._weights_dir / (base + ".part")
                        tmp.write_bytes(data)
                        os.replace(tmp, self._weights_dir / base)
            if not self.weights_ready():
                raise SeparatorUnavailable("El archivo descargado no contiene los pesos esperados.")
        except Exception as exc:
            for base in FILES:                          # sin pesos a medias (p. ej. model.index sin model.data)
                (self._weights_dir / base).unlink(missing_ok=True)
                (self._weights_dir / (base + ".part")).unlink(missing_ok=True)
            if isinstance(exc, SeparatorUnavailable):
                raise
            raise SeparatorUnavailable(f"No se pudo descargar el modelo: {exc}") from exc
        finally:
            archive.unlink(missing_ok=True)
        return self._weights_dir

    # ----------------------------------------------------------------- carga

    def describe(self) -> dict:
        info = {"separator": self.id, "package": self.package, "device": self._device_used or self._device_choice,
                "weights": self.weights_status()}
        torch = sys.modules.get("torch")
        if torch is not None:
            info["torch_version"] = torch.__version__
        return info

    def _ensure_model(self, progress: Optional[ProgressCallback] = None) -> None:
        if self._nets is not None:
            return
        ok, reason = self.availability()
        if not ok:
            raise SeparatorUnavailable(reason)
        try:
            import torch
        except Exception as exc:
            raise SeparatorUnavailable(f"PyTorch está instalado pero no se puede cargar: {exc}") from exc
        if not self.weights_ready():
            self.download_weights(progress)
        if self._threads:
            torch.set_num_threads(self._threads)
        device = self._device_choice
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        try:
            tensors = read_tf_checkpoint(self._weights_dir)
            nets = []
            for index in range(len(self.instruments)):
                net = build_unet()
                net.load_state_dict(unet_state_from_tf(tensors, index), strict=True)
                nets.append(net.eval().to(device))
        except Exception as exc:
            raise SeparatorUnavailable(f"Los pesos de {self._weights_dir} no se pudieron cargar: {exc}") from exc
        del tensors
        self._nets, self._device_used = nets, device
        gc.collect()

    def prepare(self, progress: Optional[ProgressCallback] = None) -> None:
        self._ensure_model(progress)

    def unload(self) -> None:
        if self._nets is None:
            return
        self._nets = None
        gc.collect()
        torch = sys.modules.get("torch")
        if torch is not None and torch.cuda.is_available():
            torch.cuda.empty_cache()

    # ------------------------------------------------------------- separación

    def separate(self, audio: np.ndarray, sample_rate: int, progress: Optional[ProgressCallback] = None,
                 is_cancelled: Optional[CancelCheck] = None) -> dict[str, np.ndarray]:
        audio = np.asarray(audio, dtype=np.float32)
        if audio.ndim != 2 or audio.shape[1] != 2 or len(audio) == 0:
            raise ValueError(f"Se esperaba audio (frames, 2) no vacío, llegó {audio.shape}")
        if sample_rate != SAMPLE_RATE:
            raise ValueError(f"El modelo trabaja a {SAMPLE_RATE} Hz y el audio está a {sample_rate} Hz.")
        if progress:
            progress(0.0, "Cargando modelo")
        if is_cancelled and is_cancelled():
            raise SeparationCancelled()
        self._ensure_model(progress)
        import torch
        import torch.nn.functional as F

        n = len(audio)
        n_inst = len(self.instruments)
        frames = -(-n // HOP)                                              # tf.signal.stft(pad_end=True)
        padded = F.pad(torch.from_numpy(np.ascontiguousarray(audio.T)), (0, (frames - 1) * HOP + FRAME - n))
        window = torch.hann_window(FRAME)                                  # periódica, como TensorFlow
        spec = torch.stft(padded, n_fft=FRAME, hop_length=HOP, win_length=FRAME, window=window,
                          center=False, return_complex=True)               # (2, 2049, frames)
        synth = window / 1.5                                               # 4 solapes de Hann² suman 1,5
        total = (frames - 1) * HOP + FRAME
        waves = torch.zeros(n_inst, 2, total)
        blocks = -(-frames // BLOCK)

        for b in range(blocks):
            start = b * BLOCK
            piece = spec[:, :, start:start + BLOCK]
            real = piece.shape[-1]
            if real < BLOCK:
                piece = F.pad(piece, (0, BLOCK - real))
            magnitude = piece.abs()[:, :BINS, :].permute(0, 2, 1).unsqueeze(0).to(self._device_used)   # (1,2,T,F)

            outputs = []
            for i, net in enumerate(self._nets):
                if is_cancelled and is_cancelled():
                    raise SeparationCancelled()
                outputs.append(net(magnitude).cpu())                       # logits
                if progress:
                    progress(0.02 + 0.96 * (b * n_inst + i + 1) / (blocks * n_inst), "Separando")
            logits = torch.stack([o[0] for o in outputs])                  # (n, 2, T, F)
            # 4 stems: máscara sigmoide por instrumento. 5 stems: softmax entre instrumentos.
            soft = torch.softmax(logits, dim=0) if self.softmax else torch.sigmoid(logits)
            squares = (soft * magnitude[0].cpu()) ** 2                     # (n, 2, T, F)
            denominator = squares.sum(0) + EPSILON
            for i in range(n_inst):
                mask = ((squares[i] + EPSILON / n_inst) / denominator).permute(0, 2, 1)       # (2, F, T)
                mask = F.pad(mask, (0, 0, 0, spec.shape[1] - BINS))        # máscara extendida con ceros
                frames_t = torch.fft.irfft(piece * mask, n=FRAME, dim=1)[:, :, :real] * synth[None, :, None]
                folded = F.fold(frames_t, output_size=(1, (real - 1) * HOP + FRAME),
                                kernel_size=(1, FRAME), stride=(1, HOP))[:, 0, 0, :]
                waves[i, :, start * HOP:start * HOP + folded.shape[-1]] += folded

        result = {name: np.ascontiguousarray(waves[i, :, :n].numpy().T, dtype=np.float32)
                  for i, name in enumerate(self.instruments)}
        if progress:
            progress(1.0, "Listo")
        return result


class Spleeter4StemsSeparator(_SpleeterBase):
    id = "spleeter4"
    display_name = "Spleeter 4 stems"
    description = ("Voz, batería, bajo y resto. Ligero y rápido en CPU, pero de calidad inferior a SCNet y "
                   "limitado a ~11 kHz. Pesos oficiales de Deezer (licencia de los pesos sin confirmar).")
    cold_start_hint = "descarga ~146 MB la primera vez; en CPU tarda del orden de la duración de la canción."
    instruments = ("vocals", "drums", "bass", "other")
    package = "4stems"
    tar_bytes = 146_308_147
    order = 40


class Spleeter5StemsSeparator(_SpleeterBase):
    id = "spleeter5"
    display_name = "Spleeter 5 stems (con piano)"
    description = ("Voz, batería, bajo, piano y resto. El piano es la parte más débil del modelo. "
                   "Pesos oficiales de Deezer (licencia de los pesos sin confirmar).")
    cold_start_hint = "descarga ~180 MB la primera vez; en CPU tarda del orden de la duración de la canción."
    instruments = ("vocals", "piano", "drums", "bass", "other")
    softmax = True
    package = "5stems"
    tar_bytes = 182_803_368
    order = 50
    weights_license = "MIT (mismo artículo JOSS). Se descargan de los releases oficiales de deezer/spleeter."
