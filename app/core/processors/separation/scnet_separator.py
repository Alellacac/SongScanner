"""
Separador SCNet (Sparse Compression Network, Tong et al., ICASSP 2024): voz, batería, bajo y otros.
Dos modelos: «scnet» (normal, 42 MB) y «scnet_large» (large, 169 MB). Un único fichero: contiene la
red (solo inferencia, solo depende de torch) y el separador.

LICENCIAS (resumen; detalle en THIRD_PARTY_LICENSES.md)
  - Arquitectura: adaptada de starrytong/SCNet (Copyright (c) 2024 starrytong, MIT) en la versión de
    Music-Source-Separation-Training (Copyright (c) 2024 Roman Solovyev (ZFTurbo), MIT). No se importa ninguno
    de los dos paquetes. Avisos en NOTICE y licenses/MIT-SCNet-starrytong.txt, licenses/MIT-ZFTurbo.txt.
  - Pesos: MIT. El autor lo confirmó en https://github.com/starrytong/SCNet/issues/35 («the released SCNet and
    SCNet-large pretrained weights are distributed under the MIT License … You are welcome to redistribute the
    original checkpoints … with appropriate attribution»). Se descargan de las releases de ZFTurbo en GitHub, que
    redistribuye esos mismos checkpoints (v.1.0.6 y v1.0.9). Matiz: se entrenaron con MUSDB18-HQ, un dataset de
    uso educativo/no comercial; si eso afecta a los pesos no está resuelto.

COMPATIBILIDAD
  - Solo PyTorch (torch.stft/istft, LSTM, convoluciones): funciona con el torch CPU que ya usan Mega 53 y Spleeter.
    Los checkpoints son state_dict puros: se cargan con torch.load(weights_only=True).
  - Inferencia como en Music-Source-Separation-Training: trozos de 11 s (485 100 muestras a 44,1 kHz), 4 solapes,
    mezcla normalizada (media/desviación) antes de la red.
"""
from __future__ import annotations

import gc
import hashlib
import importlib.util
import logging
import math
import os
import sys
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from app.config.settings import settings
from app.core.processors.separation.base import (
    remove_weight_files,
    CancelCheck,
    ModelInfo,
    ProgressCallback,
    SeparationCancelled,
    Separator,
    SeparatorUnavailable,
)

log = logging.getLogger(__name__)

SAMPLE_RATE = 44100
CHUNK_SIZE = 485100                      # 11 s, el chunk_size de los configs
NUM_OVERLAP = 4
SOURCES = ("drums", "bass", "other", "vocals")          # orden de salida de la red (config: model.sources)


@dataclass(frozen=True)
class Variant:
    id: str
    label: str
    url: str
    size: int
    sha256: str
    params: dict = field(default_factory=dict)


RELEASES = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/"
VARIANTS: dict[str, Variant] = {
    "scnet": Variant(
        "scnet", "SCNet", RELEASES + "v.1.0.6/scnet_checkpoint_musdb18.ckpt", 42_434_986,
        "1bc0d1abb20bfdf966dcd07637bafd03e4bc13653d09ef18bc9b3e342eafe2aa",
        dict(dims=(4, 32, 64, 128), band_SR=(0.175, 0.392, 0.433))),
    "scnet_large": Variant(
        "scnet_large", "SCNet-large", RELEASES + "v1.0.9/SCNet-large_starrytong_fixed.ckpt", 168_852_258,
        "65900dfa07d6b6e5d784c0f143920200a4bd281d6e78a806c549d0b912d5885e",
        dict(dims=(4, 64, 128, 256), band_SR=(0.225, 0.372, 0.403))),
}
DEFAULT_VARIANT = "scnet"

# Resto de hiperparámetros, iguales en los dos configs (config_musdb18_scnet*.yaml)
COMMON_PARAMS = dict(
    sources=SOURCES, audio_channels=2, nfft=4096, hop_size=1024, win_size=4096, normalized=True,
    band_stride=(1, 4, 16), band_kernel=(3, 4, 16), conv_depths=(3, 2, 1), compress=4, conv_kernel=3,
    num_dplayer=6, expand=1,
)


def variant(model: Optional[str]) -> Variant:
    try:
        return VARIANTS[model or DEFAULT_VARIANT]
    except KeyError:
        raise ValueError(f"Modelo SCNet desconocido '{model}'. Disponibles: {', '.join(VARIANTS)}") from None


def default_weights_dir() -> Path:
    return settings.MODELS_DIR / "scnet"


def weights_path(model: Optional[str] = None, weights_dir: Optional[Path] = None) -> Path:
    v = variant(model)
    return Path(weights_dir or default_weights_dir()) / Path(v.url).name


def weights_ready(model: Optional[str] = None, weights_dir: Optional[Path] = None) -> bool:
    path = weights_path(model, weights_dir)
    return path.is_file() and path.stat().st_size == variant(model).size


def _open_url(url: str):
    return urllib.request.urlopen(url, timeout=60)


def download_weights(model: Optional[str] = None, weights_dir: Optional[Path] = None,
                     progress: Optional[ProgressCallback] = None, opener: Callable = _open_url) -> Path:
    """Descarga el checkpoint a un .part; lo da por bueno solo si tamaño y SHA-256 coinciden."""
    v = variant(model)
    target = weights_path(model, weights_dir)
    if weights_ready(model, weights_dir):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    digest = hashlib.sha256()
    try:
        with opener(v.url) as response, open(part, "wb") as out:
            total = int(response.headers.get("Content-Length") or v.size)
            done = 0
            while True:
                block = response.read(1 << 20)
                if not block:
                    break
                out.write(block)
                digest.update(block)
                done += len(block)
                if progress:
                    progress(min(1.0, done / total), f"Descargando {done // 10**6}/{total // 10**6} MB")
        if part.stat().st_size != v.size or digest.hexdigest() != v.sha256:
            raise SeparatorUnavailable("La descarga del modelo SCNet está incompleta o dañada. Reinténtalo.")
        os.replace(part, target)
    except SeparatorUnavailable:
        part.unlink(missing_ok=True)
        raise
    except Exception as exc:
        part.unlink(missing_ok=True)
        raise SeparatorUnavailable(f"No se pudo descargar el modelo SCNet: {exc}") from exc
    return target


# --------------------------------------------------------------------------------------- red (torch)

def build_network(model: Optional[str] = None):
    """SCNet para inferencia. Los nombres de los submódulos coinciden con los del checkpoint
    (encoder.N.SDlayer.convs..., decoder.N.{0,1}..., separation_net.dp_modules...)."""
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    p = dict(COMMON_PARAMS)
    p.update(variant(model).params)

    class Swish(nn.Module):
        def forward(self, x):
            return x * x.sigmoid()

    class ConvolutionModule(nn.Module):
        def __init__(self, channels, depth=2, compress=4, kernel=3):
            super().__init__()
            hidden = int(channels / compress)
            self.layers = nn.ModuleList()
            for _ in range(abs(depth)):
                self.layers.append(nn.Sequential(
                    nn.GroupNorm(1, channels),
                    nn.Conv1d(channels, hidden * 2, kernel, padding=kernel // 2),
                    nn.GLU(1),
                    nn.Conv1d(hidden, hidden, kernel, padding=kernel // 2, groups=hidden),
                    nn.GroupNorm(1, hidden),
                    Swish(),
                    nn.Conv1d(hidden, channels, 1),
                ))

        def forward(self, x):
            for layer in self.layers:
                x = x + layer(x)
            return x

    class FusionLayer(nn.Module):
        def __init__(self, channels, kernel_size=3, stride=1, padding=1):
            super().__init__()
            self.conv = nn.Conv2d(channels * 2, channels * 2, kernel_size, stride=stride, padding=padding)

        def forward(self, x, skip=None):
            if skip is not None:
                x = x + skip
            x = x.repeat(1, 2, 1, 1)
            return F.glu(self.conv(x), dim=1)

    class SDlayer(nn.Module):
        def __init__(self, channels_in, channels_out, bands):
            super().__init__()
            self.convs = nn.ModuleList()
            self.strides, self.kernels = [], []
            for config in bands.values():
                self.convs.append(nn.Conv2d(channels_in, channels_out, (config["kernel"], 1), (config["stride"], 1),
                                            (0, 0)))
                self.strides.append(config["stride"])
                self.kernels.append(config["kernel"])
            self.SR_low, self.SR_mid = bands["low"]["SR"], bands["mid"]["SR"]

        def forward(self, x):
            fr = x.shape[2]
            low = math.ceil(fr * self.SR_low)
            mid = math.ceil(fr * (self.SR_low + self.SR_mid))
            outputs, lengths = [], []
            for conv, stride, kernel, (start, end) in zip(self.convs, self.strides, self.kernels,
                                                          ((0, low), (low, mid), (mid, fr))):
                band = x[:, :, start:end, :]
                lengths.append(end - start)
                total = kernel - stride if stride == 1 else (stride - band.shape[2] % stride) % stride
                band = F.pad(band, (0, 0, total // 2, total - total // 2))
                outputs.append(conv(band))
            return outputs, lengths

    class SUlayer(nn.Module):
        def __init__(self, channels_in, channels_out, bands):
            super().__init__()
            self.convtrs = nn.ModuleList([
                nn.ConvTranspose2d(channels_in, channels_out, [c["kernel"], 1], [c["stride"], 1])
                for c in bands.values()])

        def forward(self, x, lengths, origin_lengths):
            splits = ((0, lengths[0]), (lengths[0], lengths[0] + lengths[1]), (lengths[0] + lengths[1], None))
            outputs = []
            for idx, (convtr, (start, end)) in enumerate(zip(self.convtrs, splits)):
                out = convtr(x[:, :, start:end, :])
                dist = abs(origin_lengths[idx] - out.shape[2]) // 2
                outputs.append(out[:, :, dist:dist + origin_lengths[idx], :])
            return torch.cat(outputs, dim=2)

    class SDblock(nn.Module):
        def __init__(self, channels_in, channels_out, bands, conv_config, depths, kernel_size=3):
            super().__init__()
            self.SDlayer = SDlayer(channels_in, channels_out, bands)
            self.conv_modules = nn.ModuleList([ConvolutionModule(channels_out, d, **conv_config) for d in depths])
            self.globalconv = nn.Conv2d(channels_out, channels_out, kernel_size, 1, (kernel_size - 1) // 2)

        def forward(self, x):
            bands, original_lengths = self.SDlayer(x)
            bands = [
                F.gelu(conv(b.permute(0, 2, 1, 3).reshape(-1, b.shape[1], b.shape[3]))
                       .view(b.shape[0], b.shape[2], b.shape[1], b.shape[3]).permute(0, 2, 1, 3))
                for conv, b in zip(self.conv_modules, bands)]
            lengths = [b.size(-2) for b in bands]
            full = torch.cat(bands, dim=2)
            return self.globalconv(full), full, lengths, original_lengths

    class FeatureConversion(nn.Module):
        def __init__(self, channels, inverse):
            super().__init__()
            self.inverse, self.channels = inverse, channels

        def forward(self, x):
            x = x.float()
            if self.inverse:
                x = torch.complex(x[:, :self.channels // 2], x[:, self.channels // 2:])
                return torch.fft.irfft(x, dim=3, norm="ortho")
            x = torch.fft.rfft(x, dim=3, norm="ortho")
            return torch.cat([x.real, x.imag], dim=1)

    class DualPathRNN(nn.Module):
        def __init__(self, d_model, expand):
            super().__init__()
            hidden = d_model * expand
            self.lstm_layers = nn.ModuleList(
                [nn.LSTM(d_model, hidden, num_layers=1, bidirectional=True, batch_first=True) for _ in range(2)])
            self.linear_layers = nn.ModuleList([nn.Linear(hidden * 2, d_model) for _ in range(2)])
            self.norm_layers = nn.ModuleList([nn.GroupNorm(1, d_model) for _ in range(2)])

        def forward(self, x):
            b, c, f, t = x.shape
            res = x                                                      # camino en frecuencia
            x = self.norm_layers[0](x).transpose(1, 3).contiguous().view(b * t, f, c)
            x = self.linear_layers[0](self.lstm_layers[0](x)[0])
            x = x.view(b, t, f, c).transpose(1, 3) + res
            res = x                                                      # camino en el tiempo
            x = self.norm_layers[1](x).transpose(1, 2).contiguous().view(b * f, c, t).transpose(1, 2)
            x = self.linear_layers[1](self.lstm_layers[1](x)[0])
            return x.transpose(1, 2).contiguous().view(b, f, c, t).transpose(1, 2) + res

    class SeparationNet(nn.Module):
        def __init__(self, channels, expand=1, num_layers=6):
            super().__init__()
            self.num_layers = num_layers
            self.dp_modules = nn.ModuleList(
                [DualPathRNN(channels * (2 if i % 2 == 1 else 1), expand) for i in range(num_layers)])
            self.feature_conversion = nn.ModuleList(
                [FeatureConversion(channels * 2, inverse=i % 2 == 1) for i in range(num_layers)])

        def forward(self, x):
            for i in range(self.num_layers):
                x = self.feature_conversion[i](self.dp_modules[i](x))
            return x

    class SCNet(nn.Module):
        def __init__(self):
            super().__init__()
            dims = list(p["dims"])
            self.sources, self.audio_channels, self.dims = list(p["sources"]), p["audio_channels"], dims
            keys = ("low", "mid", "high")
            bands = {k: {"SR": p["band_SR"][i], "stride": p["band_stride"][i], "kernel": p["band_kernel"][i]}
                     for i, k in enumerate(keys)}
            self.hop_length = p["hop_size"]
            conv_config = {"compress": p["compress"], "kernel": p["conv_kernel"]}
            self.stft_config = {"n_fft": p["nfft"], "hop_length": p["hop_size"], "win_length": p["win_size"],
                                "center": True, "normalized": p["normalized"]}
            self.encoder, self.decoder = nn.ModuleList(), nn.ModuleList()
            for i in range(len(dims) - 1):
                self.encoder.append(SDblock(dims[i], dims[i + 1], bands, conv_config, p["conv_depths"]))
                self.decoder.insert(0, nn.Sequential(
                    FusionLayer(dims[i + 1]),
                    SUlayer(dims[i + 1], dims[i] if i != 0 else dims[i] * len(self.sources), bands)))
            self.separation_net = SeparationNet(dims[-1], p["expand"], p["num_dplayer"])

        @torch.no_grad()
        def forward(self, x):                                           # x: (b, canales, t)
            b = x.shape[0]
            padding = self.hop_length - x.shape[-1] % self.hop_length
            if (x.shape[-1] + padding) // self.hop_length % 2 == 0:
                padding += self.hop_length                              # nº de tramas impar → rfft en la red
            x = F.pad(x, (0, padding))
            length = x.shape[-1]
            # Sin ventana explícita (rectangular), igual que el original: los pesos se entrenaron así.
            window = torch.ones(self.stft_config["win_length"], device=x.device)
            spec = torch.stft(x.reshape(-1, length), **self.stft_config, window=window, return_complex=True)
            spec = torch.view_as_real(spec)
            spec = spec.permute(0, 3, 1, 2).reshape(spec.shape[0] // self.audio_channels,
                                                   spec.shape[3] * self.audio_channels, spec.shape[1], spec.shape[2])
            _, _, fr, t = spec.shape
            skips, lens, origs = deque(), deque(), deque()
            y = spec
            for layer in self.encoder:
                y, skip, lengths, original = layer(y)
                skips.append(skip)
                lens.append(lengths)
                origs.append(original)
            y = self.separation_net(y)
            for fusion, su in self.decoder:
                y = su(fusion(y, skips.pop()), lens.pop(), origs.pop())
            y = y.view(b, self.dims[0], -1, fr, t).reshape(-1, 2, fr, t).permute(0, 2, 3, 1)
            y = torch.istft(torch.view_as_complex(y.contiguous()), **self.stft_config, window=window)
            y = y.reshape(b, len(self.sources), self.audio_channels, -1)
            return y[:, :, :, :-padding]

    return SCNet()


def _chunk_window(size: int, fade: int):
    import torch
    window = torch.ones(size)
    if fade > 0:
        ramp = torch.linspace(0.0, 1.0, fade + 2)[1:-1]
        window[:fade] = ramp
        window[-fade:] = ramp.flip(0)
    return window


class SCNetSeparator(Separator):
    id = "scnet"
    display_name = "SCNet"
    description = ("Red compacta (ICASSP 2024) que separa voz, batería, bajo y otros. Normal (42 MB) o large "
                   "(169 MB, algo mejor y más lenta). Pesos MIT (confirmado por su autor).")
    cold_start_hint = "la primera vez descarga el modelo; en CPU tarda más o menos lo que dura la canción."
    stems = tuple(SOURCES)
    order = 20

    code_license = "MIT (starrytong, ZFTurbo)"
    weights_license = ("MIT: su autor lo confirmó (starrytong/SCNet#35) y permite redistribuirlos con atribución; "
                       "entrenados con MUSDB18-HQ (dataset de uso educativo)")
    uses_torch = True
    has_weights = True
    default_model = DEFAULT_VARIANT

    @classmethod
    def models(cls) -> tuple[ModelInfo, ...]:
        details = {"scnet": "Normal: 4 stems (voz, batería, bajo, otros), 42 MB. Rápido.",
                   "scnet_large": "Large: 4 stems, 169 MB. Algo mejor y unas 4 veces más lento."}
        return tuple(ModelInfo(v.id, v.label, details.get(v.id, "")) for v in VARIANTS.values())

    @classmethod
    def weights_downloaded(cls, model: Optional[str] = None, folder: Optional[Path] = None) -> bool:
        return weights_ready(model, folder)

    @classmethod
    def weights_size(cls, model: Optional[str] = None, online: bool = False) -> int:
        return variant(model).size

    @classmethod
    def fetch_weights(cls, model: Optional[str] = None, progress: Optional[ProgressCallback] = None,
                      folder: Optional[Path] = None) -> None:
        download_weights(model, weights_dir=folder, progress=progress)

    @classmethod
    def delete_weights(cls, model: Optional[str] = None) -> None:
        remove_weight_files(weights_path(model))

    def __init__(self, model: str = DEFAULT_VARIANT, device: str = "auto", weights_dir: Optional[Path] = None,
                 threads: Optional[int] = None, overlap: int = NUM_OVERLAP, chunk_size: int = CHUNK_SIZE) -> None:
        self._variant = variant(model)
        self._device_choice = device
        self._weights_dir = Path(weights_dir) if weights_dir else default_weights_dir()
        self._threads = threads
        self._overlap = max(1, int(overlap))
        self._chunk = int(chunk_size)
        self._model = None
        self._device_used: Optional[str] = None

    @property
    def model(self) -> str:
        return self._variant.id

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        if importlib.util.find_spec("torch") is None:
            return False, "Falta instalar: torch (PyTorch solo CPU)."
        return True, ""

    @property
    def tar_bytes(self) -> int:                         # tamaño de la descarga (lo enseña la interfaz)
        return self._variant.size

    def weights_status(self) -> str:
        return "local" if weights_ready(self._variant.id, self._weights_dir) else "remote"

    def describe(self) -> dict:
        # "model" va en el nombre de carpeta de los resultados (solo letras, cifras y guiones)
        model = self._variant.id.replace("_", "-")
        if self._overlap != NUM_OVERLAP or self._chunk != CHUNK_SIZE:
            model += f"-ov{self._overlap}-c{self._chunk}"
        info = {"separator": self.id, "model": model, "checkpoint": Path(self._variant.url).name,
                "device": self._device_used or self._device_choice, "chunk_overlap": self._overlap,
                "chunk_size": self._chunk, "weights": self.weights_status()}
        torch = sys.modules.get("torch")
        if torch is not None:
            info["torch_version"] = torch.__version__
        return info

    # ------------------------------------------------------------------ carga

    def _ensure_model(self, progress: Optional[ProgressCallback] = None) -> None:
        if self._model is not None:
            return
        ok, reason = self.availability()
        if not ok:
            raise SeparatorUnavailable(reason)
        try:
            import torch
        except Exception as exc:
            raise SeparatorUnavailable(f"PyTorch está instalado pero no se puede cargar: {exc}") from exc
        if not weights_ready(self._variant.id, self._weights_dir):
            download_weights(self._variant.id, self._weights_dir, progress)
        if self._threads:
            torch.set_num_threads(self._threads)
        device = self._device_choice
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        model = build_network(self._variant.id)
        path = weights_path(self._variant.id, self._weights_dir)
        try:
            state = torch.load(path, map_location="cpu", weights_only=True)
            state = state.get("state_dict", state.get("state", state)) if isinstance(state, dict) else state
            model.load_state_dict(state, strict=True)
        except Exception as exc:
            raise SeparatorUnavailable(f"Los pesos de {path} no se pudieron cargar: {exc}") from exc
        del state
        self._model = model.eval().to(device)
        self._device_used = device
        gc.collect()
        log.info("SCNet (%s): modelo cargado en %s", self._variant.id, device)

    def prepare(self, progress: Optional[ProgressCallback] = None) -> None:
        self._ensure_model(progress)

    def unload(self) -> None:
        if self._model is None:
            return
        self._model = None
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

        mix = torch.from_numpy(np.ascontiguousarray(audio.T))                      # (2, n)
        mono = mix.mean(0)                                                        # normalize: true en el config
        mean, std = float(mono.mean()), float(mono.std()) or 1.0
        mix = (mix - mean) / std

        n = mix.shape[1]
        chunk = min(self._chunk, n)
        step = max(1, self._chunk // self._overlap)
        starts = list(range(0, max(1, n - chunk) + 1, step))
        if starts[-1] + chunk < n:
            starts.append(n - chunk)
        fade = max(1, min(chunk // 2, self._chunk // 10))
        window = _chunk_window(chunk, fade)
        acc = torch.zeros(len(SOURCES), 2, n)
        weight = torch.zeros(n)
        for i, start in enumerate(starts):
            if is_cancelled and is_cancelled():
                raise SeparationCancelled()
            piece = mix[:, start:start + chunk]
            if piece.shape[1] < chunk:                                            # canción más corta que un trozo
                piece = torch.nn.functional.pad(piece, (0, chunk - piece.shape[1]))
            with torch.no_grad():
                out = self._model(piece.unsqueeze(0).to(self._device_used))[0].cpu()   # (4, 2, chunk)
            w = window.clone()
            if start == 0:
                w[:fade] = 1.0
            if start + chunk >= n:
                w[-fade:] = 1.0
            span = min(chunk, n - start)
            acc[:, :, start:start + span] += out[:, :, :span] * w[:span]
            weight[start:start + span] += w[:span]
            if progress:
                progress(0.02 + 0.98 * (i + 1) / len(starts), "Separando")
        # deshacer la normalización; la continua (media) se reparte para que la suma de las pistas sea la mezcla
        acc = acc / weight.clamp_min(1e-8) * std + mean / len(SOURCES)
        result = {name: np.ascontiguousarray(acc[k].numpy().T, dtype=np.float32) for k, name in enumerate(SOURCES)}
        if progress:
            progress(1.0, "Listo")
        return result
