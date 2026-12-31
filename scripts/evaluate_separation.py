"""
Evalúa un separador con una canción.

    python scripts/evaluate_separation.py cancion.mp3
    python scripts/evaluate_separation.py cancion.mp3 --separator scnet --model scnet_large
    python scripts/evaluate_separation.py cancion.wav --reference-dir refs/ --out resultado.json

Mide, para una canción y un modelo:
  - tiempo de separación y factor de tiempo real (RTF = tiempo / duración; < 1 = más rápido que el audio)
  - pico de memoria del proceso
  - ¿suman los stems la mezcla? (SNR de reconstrucción)
  - energía de cada stem y correlación entre stems (indicio de "sangrado")
  - si das --reference-dir con stems reales (vocals.wav, drums.wav, bass.wav, other.wav): SDR y SI-SDR por stem

Para que el pico de memoria sea fiable, ejecuta UN proceso nuevo por canción y modelo.
Todas las métricas son "simples": no equivalen al SDR de BSS-Eval/museval (ver metrics.py).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.audio.decoder import decode_audio                                       # noqa: E402
from app.core.evaluation import metrics                                                # noqa: E402
from app.core.processors.separation.base import SeparatorUnavailable                   # noqa: E402
from app.core.processors.separation.registry import (  # noqa: E402
    available_separators, create_separator, default_separator, options_for)
from app.core.storage.stem_store import StemStore                                      # noqa: E402
from app.services.separation_service import SeparationService                          # noqa: E402

REFERENCE_EXTENSIONS = (".wav", ".flac", ".mp3", ".ogg", ".m4a")


def find_reference(directory: Path, stem: str) -> Path | None:
    for ext in REFERENCE_EXTENSIONS:
        candidate = directory / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluación inicial de la separación")
    parser.add_argument("song", type=Path)
    parser.add_argument("--separator", default=default_separator(), choices=[s["id"] for s in available_separators()])
    parser.add_argument("--model", help="modelo, si el separador tiene varios (por defecto, el suyo)")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--weights-dir", type=Path)
    parser.add_argument("--reference-dir", type=Path, help="carpeta con <stem>.wav de referencia")
    parser.add_argument("--out", type=Path, help="guarda el informe en JSON")
    parser.add_argument("--keep", action="store_true", help="guarda los stems en la biblioteca (por defecto, temporal)")
    args = parser.parse_args()

    options = options_for(args.separator, args.model, None, args.weights_dir, device=args.device)
    separator = create_separator(args.separator, **options)

    with tempfile.TemporaryDirectory(prefix="songscanner_eval_") as tmp:
        store = StemStore() if args.keep else StemStore(Path(tmp))
        service = SeparationService(store)

        print(f"Separando '{args.song.name}' con {args.separator}"
              + (f" ({options['model']})" if "model" in options else "") + " ...")
        try:
            report = service.separate_song(
                args.song, separator, force=True,
                progress=lambda f, m: print(f"\r  {f * 100:5.1f}%  {m:<24}", end="", flush=True),
            )
        except SeparatorUnavailable as exc:
            print(f"\nERROR: {exc}")
            return 1
        print()

        mix = decode_audio(args.song)
        stems = {name: decode_audio(path) for name, path in report.stems.items()}

        result = {
            "song": args.song.name,
            "separator": report.info.get("separator"),
            "model": report.info.get("model"),
            "device": report.info.get("device"),
            "system": report.info.get("system"),
            "audio_seconds": round(report.audio_seconds, 2),
            "elapsed_seconds": round(report.elapsed_seconds, 2),
            "realtime_factor": round(report.realtime_factor, 3),
            "peak_memory_mb": report.peak_memory_mb,
            "reconstruction_snr_db": round(metrics.reconstruction_snr(mix, stems), 2),
            "stems": {},
            "correlations": metrics.stem_correlations(stems),
        }
        shares = metrics.energy_shares(stems)
        for name, data in stems.items():
            result["stems"][name] = {"rms_dbfs": round(metrics.rms_dbfs(data), 1),
                                     "energy_share_pct": round(shares[name], 1)}

        if args.reference_dir:
            for name, data in stems.items():
                ref_path = find_reference(args.reference_dir, name)
                if ref_path is None:
                    continue
                ref = decode_audio(ref_path)
                result["stems"][name]["sdr_db"] = round(metrics.sdr(ref, data), 2)
                result["stems"][name]["si_sdr_db"] = round(metrics.si_sdr(ref, data), 2)

    # ------------------------------------------------------------- informe
    print("\n=== RESULTADOS ===")
    sysinfo = result["system"] or {}
    print(f"Máquina:   {sysinfo.get('platform')} | Python {sysinfo.get('python')} | "
          f"{sysinfo.get('cpu_count')} CPU | RAM {sysinfo.get('ram_gb')} GB")
    print(f"Duración:  {result['audio_seconds']} s   Tiempo: {result['elapsed_seconds']} s   "
          f"RTF: {result['realtime_factor']}   Pico de memoria: {result['peak_memory_mb']} MB")
    print(f"Reconstrucción (¿suman los stems la mezcla?): {result['reconstruction_snr_db']} dB")
    has_ref = any("sdr_db" in s for s in result["stems"].values())
    print(f"\n{'stem':<10}{'RMS dBFS':>10}{'energía %':>11}" + (f"{'SDR dB':>9}{'SI-SDR dB':>11}" if has_ref else ""))
    for name, s in result["stems"].items():
        row = f"{name:<10}{s['rms_dbfs']:>10}{s['energy_share_pct']:>11}"
        if has_ref:
            row += f"{s.get('sdr_db', '-'):>9}{s.get('si_sdr_db', '-'):>11}"
        print(row)
    print("\nCorrelación entre stems (cerca de 0 = independientes; alta = posible sangrado):")
    for a, row in result["correlations"].items():
        print(f"  {a:<8}" + "  ".join(f"{b}:{v:+.2f}" for b, v in row.items()))

    if args.out:
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nInforme guardado en {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
