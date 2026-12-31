import numpy as np
import pytest

from app.core.evaluation import metrics

rng = np.random.default_rng(0)
REF = rng.standard_normal((44100, 2))


def test_sdr_identical_is_capped_and_noise_lowers_it():
    assert metrics.sdr(REF, REF) == metrics.MAX_DB
    noisy = REF + 0.1 * rng.standard_normal(REF.shape)
    assert 15 < metrics.sdr(REF, noisy) < 25          # ruido al 10 % -> ~20 dB


def test_sdr_of_silence_reference_is_nan():
    assert np.isnan(metrics.sdr(np.zeros((100, 2)), REF[:100]))


def test_si_sdr_ignores_gain_but_sdr_does_not():
    quiet = 0.1 * REF
    assert metrics.si_sdr(REF, quiet) == metrics.MAX_DB
    assert metrics.sdr(REF, quiet) < 1


def test_unrelated_signals_score_very_low():
    other = rng.standard_normal(REF.shape)
    assert metrics.si_sdr(REF, other) < -10


def test_reconstruction_snr():
    a, b = REF * 0.4, REF * 0.6
    assert metrics.reconstruction_snr(REF, {"a": a, "b": b}) > 60
    assert metrics.reconstruction_snr(REF, {"a": a}) < 10          # falta señal


def test_energy_shares_sum_to_100():
    shares = metrics.energy_shares({"a": REF, "b": REF * 2})
    assert sum(shares.values()) == pytest.approx(100.0)
    assert shares["b"] == pytest.approx(80.0)


def test_correlations_detect_bleeding():
    other = rng.standard_normal(REF.shape)
    c = metrics.stem_correlations({"a": REF, "b": REF * 0.5, "c": other})
    assert c["a"]["b"] > 0.99 and abs(c["a"]["c"]) < 0.05
