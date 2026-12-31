from __future__ import annotations

import json

import numpy as np
import pytest

from app.core.audio.wav import write_wav
from app.core.evaluation import metrics
from app.core.evaluation.datasets import discover_dataset, ground_truth, _slakh_classes
from app.core.processors.separation.fake_separator import FrequencyBandSeparator
from app.services.benchmark_service import BenchmarkService, format_benchmark_report, score_track, summarize
from app.services.chain_analysis import ChainAnalysisService, chain_metrics, format_chain_report
from conftest import needs_ffmpeg

SR = 44100
rng = np.random.default_rng(3)


def tone(freq, seconds=3, amp=0.3, pan=0.0):
    t = np.arange(int(SR * seconds)) / SR
    x = amp * np.sin(2 * np.pi * freq * t)
    return np.stack([x * (1 - pan), x * (1 + pan)], 1).astype(np.float32)


def make_track(folder, seed=0):
    folder.mkdir(parents=True)
    r = np.random.default_rng(seed)
    stems = {"vocals": tone(440), "drums": (0.1 * r.standard_normal((SR * 3, 2))).astype(np.float32),
             "bass": tone(80), "other": tone(1000, pan=0.4)}
    for name, audio in stems.items():
        write_wav(folder / f"{name}.wav", audio)
    write_wav(folder / "mixture.wav", np.clip(sum(stems.values()), -1, 1))
    return stems


# --- métricas

def test_bss_decomposition_separates_interference_from_artifacts():
    n = SR * 2
    v, d, b = (rng.standard_normal((n, 2)) for _ in range(3))
    refs = {"vocals": v, "drums": d, "bass": b}
    leaky = metrics.bss_decomposition(refs, v + 0.3 * d + 0.1 * rng.standard_normal((n, 2)), "vocals")
    assert leaky["sir"] == pytest.approx(10.46, abs=0.4) and leaky["sar"] == pytest.approx(20.4, abs=0.6)
    assert leaky["sdr"] < leaky["sir"] < leaky["sar"]
    half = metrics.bss_decomposition(refs, 0.5 * v, "vocals")
    assert half["captured_db"] == pytest.approx(-6.02, abs=0.01) and half["sdr"] == metrics.MAX_DB      # solo cambia el nivel
    assert np.isnan(metrics.bss_decomposition({"a": np.zeros((100, 2))}, np.ones((100, 2)), "a")["sdr"])
    with pytest.raises(KeyError):
        metrics.bss_decomposition(refs, v, "guitar")


def test_segment_median_ignores_silent_reference_and_energy_ratio():
    ref = np.concatenate([rng.standard_normal((SR * 2, 2)), np.zeros((SR * 2, 2))])
    est = ref + 0.1 * rng.standard_normal(ref.shape)
    assert 15 < metrics.segment_median_sdr(ref, est) < 25
    assert metrics.energy_ratio_db(0.1 * ref, ref) == pytest.approx(-20.0, abs=0.01)
    assert metrics.energy_ratio_db(np.zeros((10, 2)), ref) == -metrics.MAX_DB


# --- datasets

def test_discover_musdb_layout_and_grouping(tmp_path):
    make_track(tmp_path / "test" / "Song A")
    make_track(tmp_path / "test" / "Song B")
    tracks = discover_dataset(tmp_path)
    assert [t.name for t in tracks] == ["Song A", "Song B"] and tracks[0].kind == "musdb"
    assert len(discover_dataset(tmp_path, limit=1)) == 1
    decode = lambda p: np.ones((100, 2), dtype=np.float32) * {"vocals": 1, "drums": 2, "bass": 3, "other": 4}[p.stem]
    four = ground_truth(tracks[0], ("vocals", "drums", "bass", "other"), decode)
    assert set(four) == {"vocals", "drums", "bass", "other"}
    two = ground_truth(tracks[0], ("vocals", "other"), decode, frames=150)          # lo que no pide el modelo se suma a other
    assert two["other"].shape == (150, 2) and two["other"][0, 0] == 2 + 3 + 4 and two["other"][149, 0] == 0
    with pytest.raises(FileNotFoundError):
        discover_dataset(tmp_path / "no")


def test_discover_slakh_layout(tmp_path):
    track = tmp_path / "test" / "Track00001"
    (track / "stems").mkdir(parents=True)
    write_wav(track / "mix.wav", tone(200))
    for sid in ("S00", "S01", "S02"):
        write_wav(track / "stems" / f"{sid}.wav", tone(300))
    (track / "metadata.yaml").write_text(
        "UUID: abc\nstems:\n  S00:\n    inst_class: Bass\n    is_drum: false\n  S01:\n    inst_class: Strings\n"
        "    is_drum: false\n  S02:\n    inst_class: Piano\n    is_drum: false\nother_key: 1\n", encoding="utf-8")
    assert _slakh_classes(track / "metadata.yaml") == {"S00": "Bass", "S01": "Strings", "S02": "Piano"}
    (t,) = discover_dataset(tmp_path)
    assert t.kind == "slakh" and set(t.stems) == {"bass", "other", "piano"}


# --- servicios (con el separador de prueba; necesitan ffmpeg para decodificar)

@needs_ffmpeg
def test_benchmark_runs_resumes_and_reports(tmp_path):
    for i in range(2):
        make_track(tmp_path / "ds" / f"cancion{i}", seed=i)
    service = BenchmarkService(root=tmp_path / "out")
    sep = FrequencyBandSeparator()
    steps = []
    report = service.run(tmp_path / "ds", sep, progress=lambda f, m: steps.append(f))
    assert [t.name for t in report.tracks] == ["cancion0", "cancion1"] and steps[-1] == 1.0
    assert sorted(steps) == steps                                        # el progreso nunca retrocede
    stems = report.summary["stems"]
    assert set(stems) == {"vocals", "drums", "bass", "other"} and report.summary["tracks"] == 2
    assert stems["bass"]["sdr"]["median"] > stems["other"]["sdr"]["median"]       # el reparto por frecuencias acierta el bajo, no el resto
    assert (report.folder / "report.csv").read_text().startswith("track,stem,sdr")
    data = json.loads((report.folder / "report.json").read_text())
    assert data["summary"]["rtf"] is not None
    # segunda vez: se reutilizan los stems guardados (no vuelve a separar)
    class Exploding(FrequencyBandSeparator):
        def separate(self, *a, **k):
            raise AssertionError("no debería separar de nuevo")
    again = service.run(tmp_path / "ds", Exploding())
    assert again.summary["stems"]["bass"]["sdr"] == stems["bass"]["sdr"]
    text = "\n".join(format_benchmark_report(report))
    assert "bass" in text and "NO museval" in text


@needs_ffmpeg
def test_benchmark_can_be_cancelled_and_estimates_time(tmp_path):
    make_track(tmp_path / "ds" / "a")
    service = BenchmarkService(root=tmp_path / "out")
    from app.core.processors.separation.base import SeparationCancelled
    with pytest.raises(SeparationCancelled):
        service.run(tmp_path / "ds", FrequencyBandSeparator(), is_cancelled=lambda: True)
    estimate = service.estimate(tmp_path / "ds", FrequencyBandSeparator(), calibration_seconds=2)
    assert estimate.tracks == 1 and estimate.seconds > 0 and estimate.audio_seconds == pytest.approx(3.0, abs=0.1)
    assert "1 canciones" in estimate.describe()
    with pytest.raises(ValueError):
        service.run(tmp_path / "empty_ds_does_not_exist_yet", FrequencyBandSeparator()) if (tmp_path / "empty_ds_does_not_exist_yet").mkdir() is None else None


def test_score_track_only_scores_shared_stems():
    truth = {"vocals": tone(440), "bass": tone(80)}
    scores = score_track({"vocals": truth["vocals"], "guitar": tone(300)}, truth)
    assert set(scores) == {"vocals"} and scores["vocals"]["sdr"] == metrics.MAX_DB
    assert summarize([])["tracks"] == 0


def test_chain_metrics_detects_residual_and_agreement():
    n = SR * 2
    voice, drums = tone(440, 2), (0.1 * rng.standard_normal((n, 2))).astype(np.float32)
    mix = voice + drums
    a = {"vocals": voice, "drums": 0 * drums, "other": drums}                       # A deja la batería en «other»
    b = {"vocals": voice, "drums": drums, "other": 0 * drums}
    a_on_other_b = {"vocals": 0 * voice, "drums": 0 * drums, "other": 0 * drums}
    b_on_other_a = {"vocals": 0 * voice, "drums": drums, "other": 0 * drums}         # B encuentra batería en el «other» de A
    m = chain_metrics(a, b, b_on_other_a, a_on_other_b, mix)
    assert m["leak"]["A_missed_by"]["vocals"] == -metrics.MAX_DB                     # de la voz no se escapa nada
    assert m["leak"]["B_missed_by"]["drums"] == -metrics.MAX_DB
    assert m["refined"]["drums"]["gain_db"] > 20                                      # con el rescate de B, A se parece a B


@needs_ffmpeg
def test_chain_service_end_to_end_with_cache(tmp_path):
    song = tmp_path / "cancion.wav"
    write_wav(song, tone(440) + tone(80) + 0.05 * rng.standard_normal((SR * 3, 2)).astype(np.float32))
    service = ChainAnalysisService(root=tmp_path / "chain")
    a, b = FrequencyBandSeparator(), FrequencyBandSeparator()
    report = service.run(song, a, b)
    assert set(report.stems) == {"A", "B", "A_then_B", "B_then_A"} and not any(report.from_cache.values())
    for step in report.stems:
        assert (report.folder / step / "other.wav").is_file()
    assert (report.folder / "report.json").is_file()
    text = "\n".join(format_chain_report(report))
    assert "Audio residual" in text and "bass" in text
    again = service.run(song, a, b)
    assert all(again.from_cache.values())
    forced = service.run(song, a, b, force=True)
    assert not any(forced.from_cache.values())


# --- modelos con distintos stems (4 frente a 6) y adaptación de Mega 53

class SixStems(FrequencyBandSeparator):
    """Falso modelo de 6 stems: reparte la mezcla en 6 partes que suman la mezcla (como un modelo_c)."""
    id = "six"
    display_name = "Seis stems (prueba)"

    @property
    def stems(self):
        return ("drums", "bass", "other", "vocals", "guitar", "piano")

    def separate(self, audio, sample_rate, progress=None, is_cancelled=None):
        names = list(self.stems)
        parts = {n: np.zeros_like(audio) for n in names}
        for i, n in enumerate(names):
            parts[n][i::6] = audio[i::6]
        return parts

    def describe(self):
        return {"separator": "six"}


def test_coarsen_folds_extra_stems_into_other():
    from app.services.chain_analysis import coarsen, common_stems
    stems = {"vocals": tone(440), "guitar": tone(300), "piano": tone(500), "other": tone(1000)}
    out, merged = coarsen(stems, ["vocals"])
    assert list(out) == ["vocals", "other"] and merged == ["guitar", "piano"]
    assert np.allclose(out["other"], stems["guitar"] + stems["piano"] + stems["other"], atol=1e-6)
    assert common_stems(FrequencyBandSeparator(), SixStems()) == ["drums", "bass", "vocals"]


def test_chain_compares_4_stems_against_6_stems(tmp_path):
    song = tmp_path / "c.wav"
    write_wav(song, tone(440) + tone(80))
    service = ChainAnalysisService(root=tmp_path / "chain")
    report = service.run(song, FrequencyBandSeparator(), SixStems())
    assert sorted(report.compared) == ["bass", "drums", "vocals"]
    assert report.merged["A"] == [] and sorted(report.merged["B"]) == ["guitar", "piano"]
    assert set(report.metrics["leak"]["A_missed_by"]) == {"bass", "drums", "vocals"}
    assert "también separó guitar, piano" in "\n".join(format_chain_report(report))
    # en disco quedan todos los stems que sacó cada modelo
    saved = json.loads((report.folder / "B" / "stems.json").read_text())
    assert "guitar" in saved and "piano" in saved
    again = service.run(song, FrequencyBandSeparator(), SixStems())          # la segunda vez sale de la caché
    assert all(again.from_cache.values())


def test_chain_without_common_stems_is_rejected(tmp_path):
    class Odd(SixStems):
        @property
        def stems(self):
            return ("kazoo", "other")
    song = tmp_path / "c.wav"
    write_wav(song, tone(440))
    with pytest.raises(ValueError, match="ningún stem en común"):
        ChainAnalysisService(root=tmp_path / "chain").run(song, FrequencyBandSeparator(), Odd())


def test_mega53_default_adapts_to_the_other_models_stems_but_respects_a_custom_selection():
    from app.core.processors.separation.mega53_separator import Mega53Separator
    from app.services.chain_analysis import adapt_pair
    mega, four = Mega53Separator(), FrequencyBandSeparator()
    assert set(mega.stems) == {"vocals", "drums", "bass", "guitar", "piano", "other"}
    adapted, same = adapt_pair(mega, four)
    assert set(adapted.stems) == {"vocals", "drums", "bass", "other"} and same is four
    adapted2, _ = adapt_pair(Mega53Separator(), SixStems())                    # 6 stems: lo mismo que ya tiene Mega 53
    assert set(adapted2.stems) == {"vocals", "drums", "bass", "guitar", "piano", "other"}
    custom = Mega53Separator(instruments=["violin"])
    kept, _ = adapt_pair(custom, four)
    assert kept is custom                                                      # el usuario eligió: no se toca
    assert adapt_pair(Mega53Separator(), Mega53Separator())[0].stems == mega.stems   # dos Mega 53: nada que adaptar


# --- encadenado EN SERIE (ChainedSeparator)

def test_chained_separator_sums_repeated_stems_and_adds_new_ones():
    from app.core.processors.separation.chained_separator import ChainedSeparator
    audio = tone(440) + tone(80) + tone(2500)
    first, second = FrequencyBandSeparator(), SixStems()
    seen = []
    chained = ChainedSeparator([first, second], on_step=lambda i, s, out, entry: seen.append((i, sorted(out), len(entry))))
    assert chained.stems == ("drums", "bass", "vocals", "guitar", "piano", "other") or set(chained.stems) == {
        "drums", "bass", "vocals", "guitar", "piano", "other"}
    assert chained.stems[-1] == "other"
    progress = []
    out = chained.separate(audio, SR, lambda f, m: progress.append((f, m)))
    assert set(out) == set(chained.stems)
    one = first.separate(audio, SR)
    two = second.separate(one["other"], SR)
    for name in ("drums", "bass", "vocals"):                         # repetidos: se suman
        assert np.allclose(out[name], one[name] + two[name], atol=1e-5)
    for name in ("guitar", "piano"):                                  # nuevos: se añaden tal cual
        assert np.allclose(out[name], two[name], atol=1e-5)
    assert np.allclose(out["other"], two["other"], atol=1e-5)         # «other» final = el del último paso
    assert np.allclose(sum(out.values()), audio, atol=1e-4)           # y todo sigue sumando la mezcla
    assert [s[0] for s in seen] == [0, 1] and progress[-1][0] == 1.0 and "Paso 2/2" in " ".join(m for _, m in progress)
    assert all(a[0] <= b[0] + 1e-9 for a, b in zip(progress, progress[1:]))


def test_chained_separator_describe_cancel_and_validation():
    from app.core.processors.separation.base import SeparationCancelled
    from app.core.processors.separation.chained_separator import ChainedSeparator
    from app.core.storage.stem_store import separator_key
    a, b = FrequencyBandSeparator(), SixStems()
    key = separator_key(ChainedSeparator([a, b]).describe())
    assert key.startswith("chain-") and len(key) < 80
    many = ChainedSeparator([a] * 20)                                   # con muchos pasos la clave se resume
    assert len(separator_key(many.describe())) < 40 and many.describe()["model"].startswith("n20-")
    assert separator_key(ChainedSeparator([a, b]).describe()) != separator_key(ChainedSeparator([b, a]).describe())
    with pytest.raises(SeparationCancelled):
        ChainedSeparator([a, b]).separate(tone(440), SR, is_cancelled=lambda: True)
    with pytest.raises(ValueError):
        ChainedSeparator([])


def test_chain_analysis_saves_the_residual_song(tmp_path):
    song = tmp_path / "c.wav"
    write_wav(song, tone(440) + tone(80))
    report = ChainAnalysisService(root=tmp_path / "chain").run(song, FrequencyBandSeparator(), SixStems())
    for name in ("residual_A_luego_B.wav", "residual_B_luego_A.wav"):
        assert (report.folder / name).is_file()
    assert set(report.metrics["residual_vs_mix_db"]) == {"A_then_B", "B_then_A"}
    assert "residual_A_luego_B.wav" in "\n".join(format_chain_report(report))
