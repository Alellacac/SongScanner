"""
Separador "MVSep Mega 53" (BS-RoFormer de 53 stems) agrupado en 6 stems: voz, batería, bajo, guitarra,
piano y resto. Un único fichero: contiene la red (solo inferencia, solo depende de torch) y el separador.

LICENCIAS (resumen; detalle en THIRD_PARTY_LICENSES.md)
  - Arquitectura BS-RoFormer: adaptada de Music-Source-Separation-Training (Copyright (c) 2024 Roman Solovyev
    (ZFTurbo), MIT) y de lucidrains/BS-RoFormer (Copyright (c) 2023 Phil Wang, MIT). Aquí no se importa ninguno
    de los dos paquetes. Avisos en NOTICE y licenses/MIT-ZFTurbo.txt, licenses/MIT-lucidrains-BS-RoFormer.txt.
  - Pesos: ZFTurbo declaró en su issue #245 que este modelo (y solo este) es MIT. Matiz que él mismo
    reconoce: los datos de entrenamiento no son todos de licencia abierta ("uso comercial bajo tu riesgo").

HONESTIDAD SOBRE LO NO VERIFICADO
  - Qué stems de los 53 corresponden a cada uno de los 6 grupos (ver GROUPS) se ha decidido por el NOMBRE
    de la instrumentación del fichero de configuración; no se ha medido la calidad contra un ground truth.
  - La velocidad en CPU es lenta (la red tiene ~340 M de parámetros): pensado para GPU de >= 8-16 GB.
"""
from __future__ import annotations

import gc
import hashlib
import importlib.util
import logging
import os
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Iterable, Optional

import numpy as np

from app.config.settings import settings
from app.core.processors.separation.base import (
    remove_weight_files,
    CancelCheck,
    ProgressCallback,
    SeparationCancelled,
    Separator,
    SeparatorUnavailable,
)

log = logging.getLogger(__name__)

RELEASE_URL = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.21/"
CKPT_NAME = "mvsep_mega_model_bs_roformer_53_stems_v1.ckpt"
CKPT_BYTES = 1_368_919_887

SAMPLE_RATE = 44100
CHUNK_SIZE = 441000                       # 10 s, el valor con el que se entrenó

# Los 53 instrumentos, en el orden de las cabezas de máscara (training.instruments del config).
INSTRUMENTS: tuple[str, ...] = (
    "accordion", "acoustic-guitar", "back-vocal", "banjo", "bass", "bassoon", "bells", "bowed_strings", "brass",
    "cello", "clarinet", "congas", "digital-piano", "dobro", "double-bass", "drums", "electric-guitar", "flute",
    "french-horn", "glockenspiel", "guitar", "harmonica", "harp", "harpsichord", "hh", "keys", "kick", "lead-vocal",
    "mandolin", "marimba", "oboe", "organ", "percussion", "piano", "saxophone", "sitar", "snare", "strings",
    "synth", "tambourine", "timpani", "toms", "triangle", "trombone", "trumpet", "tuba", "ukulele", "viola",
    "violin", "vocal", "wind", "wind-chimes", "woodwind",
)

# Stems de SongScanner -> cabezas del modelo que se suman. "other" = mezcla - suma de todo lo demás.
GROUPS: dict[str, tuple[str, ...]] = {
    "vocals": ("vocal",),
    "drums": ("drums",),
    "bass": ("bass",),
    "guitar": ("guitar",),
    "piano": ("piano",),
}

DEFAULT_SELECTION: tuple[str, ...] = tuple(GROUPS)                 # lo que se saca por defecto (además de "other")
_GROUP_OF_HEAD = {head: group for group, heads in GROUPS.items() for head in heads}


def available_instruments() -> list[str]:
    """
    Nombres que se pueden pedir: primero los 5 grupos de SongScanner y después el resto de cabezas del modelo
    (las que ya están dentro de un grupo, como "vocal" o "drums", se piden por el nombre del grupo).
    """
    return [*GROUPS, *(name for name in INSTRUMENTS if name not in _GROUP_OF_HEAD)]


def resolve_selection(names: Optional[Iterable[str]] = None) -> dict[str, tuple[str, ...]]:
    """
    Instrumentos pedidos -> {stem: cabezas del modelo que se suman}. Sin nombres: los 5 por defecto.
    "other" no se pide: siempre se entrega (mezcla menos todo lo demás). Acepta los nombres de los grupos
    ("vocals") y de las cabezas ("vocal" = "vocals"). Lanza ValueError con los nombres válidos si algo no existe.
    """
    if names is None:
        return dict(GROUPS)
    result: dict[str, tuple[str, ...]] = {}
    unknown = []
    for raw in names:
        name = str(raw).strip().lower()
        if not name or name == "other":
            continue
        name = _GROUP_OF_HEAD.get(name, name)
        if name in GROUPS:
            result[name] = GROUPS[name]
        elif name in INSTRUMENTS:
            result[name] = (name,)
        else:
            unknown.append(str(raw))
    if unknown:
        raise ValueError(f"Instrumento(s) desconocido(s): {', '.join(unknown)}. Disponibles: {', '.join(available_instruments())}")
    if not result:
        raise ValueError("Hay que pedir al menos un instrumento.")
    return result


def selection_token(groups: dict[str, tuple[str, ...]]) -> str:
    """Trocito estable para el nombre de carpeta de resultados: vacío con la selección por defecto."""
    if tuple(sorted(groups)) == tuple(sorted(DEFAULT_SELECTION)):
        return ""
    return "-i" + hashlib.sha1(",".join(sorted(groups)).encode()).hexdigest()[:6]


# Hiperparámetros del config de la release (fijos para este checkpoint).
MODEL_PARAMS = dict(
    dim=256, depth=12, stereo=True, num_stems=53, time_depth=1, freq_depth=1, dim_head=64, heads=8,
    freqs_per_bands=(2,) * 24 + (4,) * 12 + (12,) * 8 + (24,) * 8 + (48,) * 8 + (128, 129),
    n_fft=2048, hop=512, win=2048, mlp_expansion_factor=2, mask_depth=2,
)


def default_weights_dir() -> Path:
    return settings.MODELS_DIR / "mega53"


def weights_path(weights_dir: Optional[Path] = None) -> Path:
    return Path(weights_dir or default_weights_dir()) / CKPT_NAME


def weights_ready(weights_dir: Optional[Path] = None) -> bool:
    path = weights_path(weights_dir)
    return path.is_file() and path.stat().st_size == CKPT_BYTES


def _open_url(url: str):
    # Con tiempo límite: sin él, una conexión que se queda colgada bloquearía la separación para siempre.
    return urllib.request.urlopen(url, timeout=60)


def download_weights(weights_dir: Optional[Path] = None, progress: Optional[ProgressCallback] = None,
                     opener: Callable = _open_url) -> Path:
    """Descarga el checkpoint (1,37 GB) a un .part y lo renombra solo si el tamaño es el esperado."""
    target = weights_path(weights_dir)
    if weights_ready(weights_dir):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    try:
        with opener(RELEASE_URL + CKPT_NAME) as response, open(part, "wb") as out:
            total = int(response.headers.get("Content-Length") or CKPT_BYTES)
            done = 0
            while True:
                block = response.read(1 << 20)
                if not block:
                    break
                out.write(block)
                done += len(block)
                if progress:
                    progress(min(1.0, done / total), f"Descargando {done // 10**6}/{total // 10**6} MB")
        if part.stat().st_size != CKPT_BYTES:
            raise SeparatorUnavailable(
                f"La descarga está incompleta ({part.stat().st_size} de {CKPT_BYTES} bytes). Reinténtalo.")
        os.replace(part, target)
    except SeparatorUnavailable:
        part.unlink(missing_ok=True)
        raise
    except Exception as exc:
        part.unlink(missing_ok=True)
        raise SeparatorUnavailable(f"No se pudo descargar el modelo: {exc}") from exc
    return target


# --------------------------------------------------------------------------------------- red (torch)

def build_network(params: Optional[dict] = None):
    """
    Construye BS-RoFormer (inferencia). Los nombres de submódulos coinciden con los del checkpoint
    (layers.N.{0,1}.layers.0.{0,1}..., band_split.to_features, mask_estimators.N.to_freqs...).
    torch se importa aquí dentro: sin torch el resto de la aplicación funciona igual.
    """
    import torch
    from torch import nn
    import torch.nn.functional as F

    p = dict(MODEL_PARAMS)
    p.update(params or {})

    class RMSNorm(nn.Module):
        def __init__(self, dim):
            super().__init__()
            self.scale = dim ** 0.5
            self.gamma = nn.Parameter(torch.ones(dim))

        def forward(self, x):
            return F.normalize(x, dim=-1) * self.scale * self.gamma

    class Rotary(nn.Module):
        """Posición rotatoria (RoPE) intercalada, igual que rotary-embedding-torch con dim = dim_head."""

        def __init__(self, dim):
            super().__init__()
            freqs = 1.0 / (10000 ** (torch.arange(0, dim, 2)[: dim // 2].float() / dim))
            self.register_buffer("freqs", freqs)

        def forward(self, t):                                    # t: (b, h, n, d)
            n = t.shape[-2]
            angles = torch.arange(n, device=t.device, dtype=self.freqs.dtype)[:, None] * self.freqs[None, :]
            angles = angles.repeat_interleave(2, dim=-1)         # (n, d)
            x = t.reshape(*t.shape[:-1], -1, 2)
            rotated = torch.stack((-x[..., 1], x[..., 0]), dim=-1).reshape(t.shape)
            return t * angles.cos() + rotated * angles.sin()

    class Attention(nn.Module):
        def __init__(self, dim, heads, dim_head):
            super().__init__()
            self.heads = heads
            inner = heads * dim_head
            self.rotary_embed = Rotary(dim_head)
            self.norm = RMSNorm(dim)
            self.to_qkv = nn.Linear(dim, inner * 3, bias=False)
            self.to_gates = nn.Linear(dim, heads)
            self.to_out = nn.Sequential(nn.Linear(inner, dim, bias=False), nn.Dropout(0.0))

        def forward(self, x):
            x = self.norm(x)
            b, n, _ = x.shape
            q, k, v = self.to_qkv(x).reshape(b, n, 3, self.heads, -1).permute(2, 0, 3, 1, 4)
            q, k = self.rotary_embed(q), self.rotary_embed(k)
            out = F.scaled_dot_product_attention(q, k, v)
            gates = self.to_gates(x).permute(0, 2, 1).unsqueeze(-1).sigmoid()      # (b, h, n, 1)
            out = (out * gates).permute(0, 2, 1, 3).reshape(b, n, -1)
            return self.to_out(out)

    class FeedForward(nn.Module):
        def __init__(self, dim, mult=4):
            super().__init__()
            inner = int(dim * mult)
            self.net = nn.Sequential(RMSNorm(dim), nn.Linear(dim, inner), nn.GELU(), nn.Dropout(0.0),
                                     nn.Linear(inner, dim), nn.Dropout(0.0))

        def forward(self, x):
            return self.net(x)

    class Transformer(nn.Module):
        def __init__(self, dim, depth, heads, dim_head):
            super().__init__()
            self.layers = nn.ModuleList(
                [nn.ModuleList([Attention(dim, heads, dim_head), FeedForward(dim)]) for _ in range(depth)])

        def forward(self, x):
            for attn, ff in self.layers:
                x = attn(x) + x
                x = ff(x) + x
            return x

    class BandSplit(nn.Module):
        def __init__(self, dim, dim_inputs):
            super().__init__()
            self.dim_inputs = dim_inputs
            self.to_features = nn.ModuleList(
                [nn.Sequential(RMSNorm(d), nn.Linear(d, dim)) for d in dim_inputs])

        def forward(self, x):
            parts = x.split(self.dim_inputs, dim=-1)
            return torch.stack([f(s) for s, f in zip(parts, self.to_features)], dim=-2)

    def mlp(dim_in, dim_out, dim_hidden, depth):
        dims = (dim_in, *((dim_hidden,) * (depth - 1)), dim_out)
        layers = []
        for i, (a, b) in enumerate(zip(dims[:-1], dims[1:])):
            layers.append(nn.Linear(a, b))
            if i < len(dims) - 2:
                layers.append(nn.Tanh())
        return nn.Sequential(*layers)

    class MaskEstimator(nn.Module):
        def __init__(self, dim, dim_inputs, depth, expansion):
            super().__init__()
            hidden = dim * expansion
            self.to_freqs = nn.ModuleList(
                [nn.Sequential(mlp(dim, d * 2, hidden, depth), nn.GLU(dim=-1)) for d in dim_inputs])

        def forward(self, x):
            return torch.cat([f(band) for band, f in zip(x.unbind(dim=-2), self.to_freqs)], dim=-1)

    class BSRoformer(nn.Module):
        def __init__(self):
            super().__init__()
            dim = p["dim"]
            self.channels = 2 if p["stereo"] else 1
            self.n_fft, self.hop, self.win = p["n_fft"], p["hop"], p["win"]
            assert sum(p["freqs_per_bands"]) == self.n_fft // 2 + 1
            self.layers = nn.ModuleList([
                nn.ModuleList([Transformer(dim, p["time_depth"], p["heads"], p["dim_head"]),
                               Transformer(dim, p["freq_depth"], p["heads"], p["dim_head"])])
                for _ in range(p["depth"])])
            self.final_norm = RMSNorm(dim)
            dims = tuple(2 * f * self.channels for f in p["freqs_per_bands"])
            self.band_split = BandSplit(dim, dims)
            self.mask_estimators = nn.ModuleList(
                [MaskEstimator(dim, dims, p["mask_depth"], p["mlp_expansion_factor"]) for _ in range(p["num_stems"])])

        @torch.no_grad()
        def forward(self, audio, stem_ids=None):
            """audio (b, canales, t) -> (b, len(stem_ids), canales, t). Solo calcula las cabezas pedidas."""
            b, ch, length = audio.shape
            window = torch.hann_window(self.win, device=audio.device)
            spec = torch.stft(audio.reshape(b * ch, length), n_fft=self.n_fft, hop_length=self.hop,
                              win_length=self.win, window=window, return_complex=True)
            spec = torch.view_as_real(spec)                                        # (b*ch, f, T, 2)
            _, f, frames, _ = spec.shape
            spec = spec.reshape(b, ch, f, frames, 2).permute(0, 2, 1, 3, 4).reshape(b, f * ch, frames, 2)

            x = spec.permute(0, 2, 1, 3).reshape(b, frames, -1)                    # (b, T, (f s c))
            x = self.band_split(x)                                                 # (b, T, bands, dim)

            for time_t, freq_t in self.layers:
                bands, dim = x.shape[2], x.shape[3]
                x = x.permute(0, 2, 1, 3).reshape(b * bands, frames, dim)          # atención en el tiempo
                x = time_t(x)
                x = x.reshape(b, bands, frames, dim).permute(0, 2, 1, 3).reshape(b * frames, bands, dim)
                x = freq_t(x)                                                      # atención en frecuencia
                x = x.reshape(b, frames, bands, dim)
            x = self.final_norm(x)

            ids = list(range(len(self.mask_estimators))) if stem_ids is None else list(stem_ids)
            masks = torch.stack([self.mask_estimators[i](x) for i in ids], dim=1)  # (b, n, T, f*s*2)
            n = len(ids)
            masks = masks.reshape(b, n, frames, f * ch, 2).permute(0, 1, 3, 2, 4).contiguous()
            masks = torch.view_as_complex(masks)                                   # (b, n, f*s, T)
            spec = torch.view_as_complex(spec.contiguous()).unsqueeze(1) * masks   # (b, n, f*s, T)

            spec = spec.reshape(b, n, f, ch, frames).permute(0, 1, 3, 2, 4).reshape(b * n * ch, f, frames)
            spec[:, 0] = 0.0                                                       # quita la continua (DC)
            out = torch.istft(spec, n_fft=self.n_fft, hop_length=self.hop, win_length=self.win,
                              window=window, length=length)
            return out.reshape(b, n, ch, length)

    return BSRoformer()


def _chunk_window(size: int, fade: int):
    """Ventana con rampas lineales de `fade` muestras en los bordes (mezcla suave entre trozos)."""
    import torch
    window = torch.ones(size)
    ramp = torch.linspace(0.0, 1.0, fade + 2)[1:-1]
    window[:fade] = ramp
    window[-fade:] = ramp.flip(0)
    return window


class Mega53Separator(Separator):
    id = "mega53"
    display_name = "MVSep Mega 53 (BS-RoFormer)"
    description = ("Red de 53 instrumentos agrupada en voz, batería, bajo, guitarra, piano y resto. "
                   "Pesos MIT (declaración del autor). Descarga de 1,37 GB; pensada para GPU.")
    cold_start_hint = ("cargar 1,37 GB de pesos y separar en CPU es muy lento (varias veces la duración de la "
                       "canción); con GPU de 8-16 GB es razonable. Se muestra el tiempo transcurrido.")
    order = 30

    code_license = "MIT (ZFTurbo, lucidrains)"
    weights_license = "MIT según su autor (issue #245); datos de entrenamiento no todos abiertos"
    uses_torch = True
    has_weights = True
    default_stems = DEFAULT_SELECTION

    @classmethod
    def selectable_stems(cls) -> tuple[str, ...]:
        return tuple(available_instruments())

    @classmethod
    def weights_downloaded(cls, model: Optional[str] = None, folder: Optional[Path] = None) -> bool:
        return weights_ready(folder)

    @classmethod
    def weights_size(cls, model: Optional[str] = None, online: bool = False) -> int:
        return CKPT_BYTES

    @classmethod
    def fetch_weights(cls, model: Optional[str] = None, progress: Optional[ProgressCallback] = None,
                      folder: Optional[Path] = None) -> None:
        download_weights(weights_dir=folder, progress=progress)

    @classmethod
    def delete_weights(cls, model: Optional[str] = None) -> None:
        remove_weight_files(weights_path())

    def __init__(self, device: str = "auto", overlap: int = 2, weights_dir: Optional[Path] = None,
                 threads: Optional[int] = None, chunk_size: int = CHUNK_SIZE,
                 instruments: Optional[Iterable[str]] = None) -> None:
        self._device_choice = device
        self._overlap = max(1, int(overlap))
        self._weights_dir = Path(weights_dir) if weights_dir else default_weights_dir()
        self._threads = threads
        self._chunk = int(chunk_size)
        self._model = None
        self._device_used: Optional[str] = None
        self._groups = resolve_selection(instruments)             # menos cabezas pedidas = menos cálculo
        self._ids = [INSTRUMENTS.index(name) for names in self._groups.values() for name in names]

    @property
    def stems(self) -> tuple[str, ...]:
        return (*self._groups.keys(), "other")

    def with_instruments(self, instruments: Iterable[str]) -> "Mega53Separator":
        """El mismo modelo y ajustes, pero pidiendo solo `instruments` (devuelve la instancia compartida del registro)."""
        from app.core.processors.separation.registry import get_separator
        return get_separator("mega53", device=self._device_choice, overlap=self._overlap, weights_dir=self._weights_dir,
                             threads=self._threads, chunk_size=self._chunk, instruments=list(instruments))

    with_stems = with_instruments                      # nombre del contrato (base.py)

    @classmethod
    def availability(cls) -> tuple[bool, str]:
        if importlib.util.find_spec("torch") is None:
            return False, "Falta instalar: torch (ver requirements-fases-futuras.txt; en Linux, PyTorch solo CPU)."
        return True, ""

    def weights_status(self) -> str:
        return "local" if weights_ready(self._weights_dir) else "remote"

    def describe(self) -> dict:
        # "model" forma parte del nombre de carpeta de los resultados (separator_key): solo letras, cifras y guiones.
        # No se usa la clave "overlap": separator_key la interpreta como fracción y aquí es un número de trozos.
        model = "v1" if self._overlap == 2 and self._chunk == CHUNK_SIZE else f"v1-ov{self._overlap}-c{self._chunk}"
        model += selection_token(self._groups)
        info = {"separator": self.id, "model": model, "instruments": list(self._groups), "checkpoint": CKPT_NAME,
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

        if not weights_ready(self._weights_dir):
            download_weights(self._weights_dir, progress)

        if self._threads:
            torch.set_num_threads(self._threads)
        device = self._device_choice
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"

        model = build_network()
        try:
            state = torch.load(weights_path(self._weights_dir), map_location="cpu", weights_only=True)
            state = state.get("state_dict", state)
            model.load_state_dict(state, strict=True)
        except Exception as exc:
            raise SeparatorUnavailable(f"Los pesos de {self._weights_dir} no se pudieron cargar: {exc}") from exc
        del state
        self._model = model.eval().to(device)
        self._device_used = device
        gc.collect()
        log.info("Mega53: modelo cargado en %s", device)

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

        n = len(audio)
        mix = torch.from_numpy(np.ascontiguousarray(audio.T))                       # (2, n)
        chunk = min(self._chunk, n)
        step = max(1, self._chunk // self._overlap)
        starts = list(range(0, max(1, n - chunk) + 1, step))
        if starts[-1] + chunk < n:
            starts.append(n - chunk)                                                # último trozo pegado al final
        fade = max(1, min(chunk // 2, self._chunk // 4))
        window = _chunk_window(chunk, fade)
        n_out = len(self._ids)
        acc = torch.zeros(n_out, 2, n)
        weight = torch.zeros(n)

        for i, start in enumerate(starts):
            if is_cancelled and is_cancelled():
                raise SeparationCancelled()
            piece = mix[:, start:start + chunk].unsqueeze(0).to(self._device_used)
            with torch.no_grad():
                out = self._model(piece, self._ids)[0].cpu()                        # (n_out, 2, chunk)
            first, last = start == 0, start + chunk >= n
            w = window.clone()
            if first:
                w[:fade] = 1.0                                                      # sin trozo anterior: sin rampa
            if last:
                w[-fade:] = 1.0
            acc[:, :, start:start + chunk] += out * w
            weight[start:start + chunk] += w
            if progress:
                progress(0.02 + 0.98 * (i + 1) / len(starts), "Separando")

        acc /= weight.clamp_min(1e-8)
        result: dict[str, np.ndarray] = {}
        cursor = 0
        for name, parts in self._groups.items():
            stem = acc[cursor:cursor + len(parts)].sum(dim=0)
            cursor += len(parts)
            result[name] = np.ascontiguousarray(stem.numpy().T, dtype=np.float32)
        result["other"] = np.ascontiguousarray(audio - sum(result.values()), dtype=np.float32)
        if progress:
            progress(1.0, "Listo")
        return result
