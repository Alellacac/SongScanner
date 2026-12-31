"""museval en la evaluación: CSV con sus columnas, SIR/SAR de museval elegibles, y aviso cuando un modelo no lo tiene
(sin contarlo como empate ni dibujarlo como 0)."""
from __future__ import annotations

import csv
from pathlib import Path

from app.gui import evaluation_feedback as fb
from app.services.benchmark_service import BenchmarkReport, BenchmarkService, TrackResult, summarize
from test_gui_features import app, catalog, asked, evaluate, pump  # noqa: F401


def _summary(sdr: float, museval: bool) -> dict:
    stems = {}
    for stem in ("vocals", "drums", "bass", "other"):
        m = {"sdr": sdr, "sir": sdr + 8, "sar": sdr + 1}
        if museval:
            m.update(museval_sdr=sdr - 0.5, museval_sir=sdr + 7, museval_sar=sdr + 0.5)
        stems[stem] = m
    tracks = [TrackResult("a", 10.0, 5.0, stems)]
    return summarize(tracks)


WITH = ("Con", _summary(10.0, True))
WITHOUT = ("Sin", _summary(6.0, False))


def test_csv_includes_museval_columns(tmp_path):
    report = BenchmarkReport("ds", "sep", tmp_path / "out", [TrackResult("a", 1.0, 1.0, {"vocals": {"sdr": 5.0, "museval_sdr": 4.0}})])
    BenchmarkService(root=tmp_path)._write(report)
    rows = list(csv.DictReader(open(tmp_path / "out" / "report.csv", encoding="utf-8")))
    assert rows[0]["museval_sdr"] == "4.0" and rows[0]["museval_sir"] == ""


def test_museval_sir_sar_are_metrics_with_bands_and_columns():
    assert {"museval_sdr", "museval_sir", "museval_sar"} <= set(fb.available_metrics([WITH[1]]))
    assert fb.normal_band("vocals", "museval_sir") == fb.SIR_NORMAL and fb.normal_band("vocals", "museval_sar") == fb.SAR_NORMAL
    headers, _rows = fb.benchmark_rows(WITH[1])
    assert headers[-4:-1] == ["SDR museval", "SIR museval", "SAR museval"]
    assert "SIR museval" not in fb.benchmark_rows(WITHOUT[1])[0]


def test_model_without_museval_is_named_not_a_tie():
    results = [WITH, WITHOUT]
    assert fb.without_metric(results, "museval_sdr") == ["Sin"] and fb.without_metric(results, "sdr") == []
    assert fb.wins(results, "museval_sdr") == [("Con", 0), ("Sin", 0)]               # nada de «Empate»
    assert fb.wins(results, "sdr") == [("Con", 4), ("Sin", 0)]
    _headers, rows, _w = fb.compare_rows(results, "museval_sdr")
    assert rows[0][2] == "sin museval" and rows[-1][2] == "sin museval"
    assert fb.compare_rows(results, "sdr")[1][0][2] == "6.0 dB"
    assert fb.verdicts(results, "museval_sdr")[0] == "Sin no tiene evaluación de museval"
    assert not any("museval" in v for v in fb.verdicts(results, "sdr"))


def _report(name, summary):
    return BenchmarkReport("ds", name, Path("."), [], summary, title=name)


def _show(page, app, results, kind_index, key):
    from app.gui.pages.evaluate_page import Result
    page.show_results([Result(n, _report(n, s)) for n, s in results])
    ui = page.ui
    ui.chartTypeCombo.setCurrentIndex(kind_index)
    ui.chartMetricCombo.setCurrentIndex(ui.chartMetricCombo.findData(key))
    pump(app)
    return ui.chartView


def test_charts_say_which_model_has_no_museval(app, evaluate):
    page, _jobs = evaluate
    bars = _show(page, app, [WITH, WITHOUT], 0, "museval_sdr")
    assert bars.kind == "bars" and "sin evaluación de museval: Sin" in bars._title
    pie = _show(page, app, [WITH, WITHOUT], 3, "museval_sdr")
    assert pie.kind == "empty" and "al menos dos modelos con evaluación de museval" in pie._message
    third = ("Otro", _summary(7.0, True))
    pie = _show(page, app, [WITH, WITHOUT, third], 3, "museval_sdr")
    assert pie.kind == "pie" and [label for label, _v in pie._slices] == ["Con"]
    assert pie._slice_colors[0] == _show(page, app, [WITH, WITHOUT, third], 3, "sdr")._slice_colors[0]
    none = _show(page, app, [WITHOUT, ("Sin2", WITHOUT[1])], 0, "sdr")
    assert none.kind == "bars"
    page.ui.chartMetricCombo.addItem("SDR museval", "museval_sdr")                   # forzado: nadie lo tiene
    page.ui.chartMetricCombo.setCurrentIndex(page.ui.chartMetricCombo.count() - 1)
    pump(app)
    assert page.ui.chartView.kind == "empty" and "Ningún modelo" in page.ui.chartView._message
