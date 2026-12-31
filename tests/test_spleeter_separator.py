"""Spleeter: lector de checkpoints TF, U-Net, STFT y máscaras. Pesos aleatorios diminutos: se prueba el
código, no la calidad. La equivalencia con TensorFlow se comprueba con scripts/verify_spleeter.py."""
import struct

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from app.core.processors.separation import spleeter_separator as sp
from app.core.processors.separation.base import SeparationCancelled, SeparatorUnavailable
from app.core.processors.separation.registry import available_separators

SR = 44100


def fake_tensors(n_inst):
    """Variables con los nombres y formas de un checkpoint real, con valores aleatorios pequeños."""
    rng = np.random.default_rng(0)
    enc = (2, 16, 32, 64, 128, 256, 512)
    dec_out = (256, 128, 64, 32, 16, 1)
    dec_in = (512, 512, 256, 128, 64, 32)
    t = {}

    def name(base, n):
        return base if n == 0 else f"{base}_{n}"

    def bn(label, c):
        t[f"{label}/gamma"] = np.ones(c, np.float32)
        t[f"{label}/beta"] = np.zeros(c, np.float32)
        t[f"{label}/moving_mean"] = np.zeros(c, np.float32)
        t[f"{label}/moving_variance"] = np.ones(c, np.float32)

    for k in range(n_inst):
        for i in range(6):
            n = name("conv2d", k * 7 + i)
            t[f"{n}/kernel"] = (rng.standard_normal((5, 5, enc[i], enc[i + 1])) * 0.02).astype(np.float32)
            t[f"{n}/bias"] = np.zeros(enc[i + 1], np.float32)
            bn(name("batch_normalization", k * 12 + i), enc[i + 1])
            n = name("conv2d_transpose", k * 6 + i)
            t[f"{n}/kernel"] = (rng.standard_normal((5, 5, dec_out[i], dec_in[i])) * 0.02).astype(np.float32)
            t[f"{n}/bias"] = np.zeros(dec_out[i], np.float32)
            bn(name("batch_normalization", k * 12 + 6 + i), dec_out[i])
        n = name("conv2d", k * 7 + 6)
        t[f"{n}/kernel"] = (rng.standard_normal((4, 4, 1, 2)) * 0.1).astype(np.float32)
        t[f"{n}/bias"] = np.zeros(2, np.float32)
    return t


def test_registered_with_expected_stems():
    ids = {s["id"] for s in available_separators()}
    assert {"spleeter4", "spleeter5"} <= ids
    assert sp.Spleeter4StemsSeparator(device="cpu").stems == ("vocals", "drums", "bass", "other")
    assert sp.Spleeter5StemsSeparator(device="cpu").stems == ("vocals", "piano", "drums", "bass", "other")


def test_unet_shapes_and_state_conversion_is_strict():
    tensors = fake_tensors(2)
    for k in range(2):
        net = sp.build_unet().eval()
        net.load_state_dict(sp.unet_state_from_tf(tensors, k), strict=True)
    x = torch.rand(1, 2, 64, 64)                                  # divisible por 64 (6 reducciones a la mitad)
    assert net(x).shape == (1, 2, 64, 64)


def test_transposed_convolution_crop_matches_tf_same_padding():
    """'SAME' de TF con stride 2: el resultado completo mide 2n+3 y se recorta [1 : 1+2n]."""
    conv = torch.nn.ConvTranspose2d(1, 1, 5, stride=2, bias=False)
    with torch.no_grad():
        conv.weight.zero_()
        conv.weight[0, 0, 2, 2] = 1.0                              # centro del núcleo
        x = torch.zeros(1, 1, 4, 4)
        x[0, 0, 1, 1] = 1.0
        y = sp.build_unet()._same_up(conv, x)
    assert y.shape == (1, 1, 8, 8)
    assert y[0, 0].nonzero().tolist() == [[3, 3]]                  # TF coloca el impulso en 2*1+2-1 = 3




def make_checkpoint_folder(tmp_path, n_inst):
    """Escribe un checkpoint TF2 mínimo (model.index + model.data) legible por read_tf_checkpoint."""
    tensors = fake_tensors(n_inst)
    data = bytearray()
    entries = []
    for key in sorted(tensors):
        arr = tensors[key]
        entry = _entry(arr, len(data))
        data += arr.tobytes()
        entries.append((key.encode(), entry))
    (tmp_path / sp.FILES[1]).write_bytes(bytes(data))
    (tmp_path / sp.FILES[0]).write_bytes(_sstable([(b"", b"")] + entries))
    return tensors


def _v(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _field(num, wire, payload):
    return _v((num << 3) | wire) + payload


def _entry(arr, offset):
    shape = b"".join(_field(2, 2, _v(len(_field(1, 0, _v(d)))) + _field(1, 0, _v(d))) for d in arr.shape)
    return (_field(1, 0, _v(1)) + _field(2, 2, _v(len(shape)) + shape) + _field(4, 0, _v(offset))
            + _field(5, 0, _v(arr.nbytes)))


def _block(entries):
    out = bytearray()
    for key, value in entries:
        out += _v(0) + _v(len(key)) + _v(len(value)) + key + value
    out += struct.pack("<I", 0) + struct.pack("<I", 1)                # un punto de reinicio
    return bytes(out)


def _sstable(entries):
    data_block = _block(entries)
    file = bytearray(data_block) + b"\x00" + b"\x00\x00\x00\x00"        # tipo 0 (sin comprimir) + crc ficticio
    handle = _v(0) + _v(len(data_block))
    index_block = _block([(b"k", handle)])
    index_offset = len(file)
    file += index_block + b"\x00" + b"\x00\x00\x00\x00"
    footer = _v(0) + _v(0) + _v(index_offset) + _v(len(index_block))
    return bytes(file) + footer.ljust(40, b"\x00") + b"\x00" * 8


def test_checkpoint_reader_roundtrip(tmp_path):
    original = make_checkpoint_folder(tmp_path, 1)
    loaded = sp.read_tf_checkpoint(tmp_path)
    assert set(loaded) == set(original)
    for key in original:
        np.testing.assert_array_equal(loaded[key], original[key])


@pytest.fixture
def audio():
    t = np.arange(SR * 3) / SR
    return np.stack([0.3 * np.sin(2 * np.pi * 220 * t), 0.3 * np.sin(2 * np.pi * 330 * t)], 1).astype(np.float32)


@pytest.mark.parametrize("cls,n", [(sp.Spleeter4StemsSeparator, 4), (sp.Spleeter5StemsSeparator, 5)])
def test_separates_with_the_expected_shape(tmp_path, audio, cls, n):
    make_checkpoint_folder(tmp_path, n)
    sep = cls(device="cpu", weights_dir=tmp_path)
    events = []
    stems = sep.separate(audio, SR, progress=lambda f, m: events.append(f))
    assert set(stems) == set(sep.stems) and len(stems) == n
    for data in stems.values():
        assert data.shape == audio.shape and data.dtype == np.float32 and np.isfinite(data).all()
    assert events == sorted(events) and events[0] == 0.0 and events[-1] == 1.0


def test_masks_sum_to_one_so_stems_sum_to_the_band_limited_mix(tmp_path, audio):
    """Las máscaras de razón suman 1 por bin: los stems suman la mezcla (salvo por encima de ~11 kHz)."""
    make_checkpoint_folder(tmp_path, 4)
    stems = sp.Spleeter4StemsSeparator(device="cpu", weights_dir=tmp_path).separate(audio, SR)
    total = sum(stems.values())
    middle = slice(SR // 2, SR * 2)                               # lejos de los bordes sin solape completo
    np.testing.assert_allclose(total[middle], audio[middle], atol=2e-3)


def test_cancel_and_bad_input(tmp_path, audio):
    make_checkpoint_folder(tmp_path, 4)
    sep = sp.Spleeter4StemsSeparator(device="cpu", weights_dir=tmp_path)
    with pytest.raises(SeparationCancelled):
        sep.separate(audio, SR, is_cancelled=lambda: True)
    with pytest.raises(ValueError):
        sep.separate(audio, 22050)
    with pytest.raises(ValueError):
        sep.separate(audio[:, :1], SR)


def test_missing_or_corrupt_weights(tmp_path, audio):
    sep = sp.Spleeter4StemsSeparator(device="cpu", weights_dir=tmp_path)
    assert sep.weights_status() == "remote"
    for name in sp.FILES:
        (tmp_path / name).write_bytes(b"basura")
    with pytest.raises(SeparatorUnavailable):
        sep.separate(audio, SR)


def test_download_extracts_only_the_two_weight_files(tmp_path):
    import io
    import tarfile
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, payload in (("model.index", b"i"), ("model.data-00000-of-00001", b"d"),
                              ("model.meta", b"m"), ("../evil", b"x")):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))

    class Resp:
        headers = {"Content-Length": str(len(buf.getvalue()))}

        def __init__(self):
            self._b = io.BytesIO(buf.getvalue())

        def read(self, n):
            return self._b.read(n)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    sep = sp.Spleeter4StemsSeparator(device="cpu", weights_dir=tmp_path / "w")
    sep.download_weights(opener=lambda url: Resp())
    assert sorted(p.name for p in (tmp_path / "w").iterdir()) == sorted(sp.FILES)
    assert not (tmp_path / "evil").exists()
