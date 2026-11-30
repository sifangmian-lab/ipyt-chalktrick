"""Verify archived-table coverage, exported conservation and spatial resolution."""
from pathlib import Path
import csv
import gzip
import importlib.util
import json
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "ipyt-chalktrick"
OUT = ROOT / "simulations/V1_kc_epsilon_intensity_2026-11-03"
sys.path.insert(0, str(ROOT / "code"))
spec = importlib.util.spec_from_file_location("export_v1", ROOT / "code/export_v1_scan_intensity.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


def main():
    with (OUT / "condition_summary.csv").open(encoding="utf-8-sig") as f:
        summary = list(csv.DictReader(f))
    assert len(summary) == 171
    good = [r for r in summary if r["status"] == "ok"]
    bad = [r for r in summary if r["status"] == "invalid_geometry"]
    assert len(good) == 168 and len(bad) == 3
    assert all(float(r["kc"]) == 1000 and float(r["N0"]) == 8 for r in bad)
    profiles = {}
    with (OUT / "spatial_profiles.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            profiles.setdefault(row["case_id"], []).append([float(row["xi_mm"]) * 1e-3,
                                                           float(row["I_raw_J_per_m"]),
                                                           float(row["I_J_per_m"])])
    max_conservation, max_trajectory_energy_diff = 0.0, 0.0
    for row in good:
        values = np.asarray(profiles[row["case_id"]])
        assert len(values) == 400 and np.isfinite(values).all() and (values[:, 1:] >= 0).all()
        dx = float(np.mean(np.diff(values[:, 0])))
        energy = float(row["I_2nd_J"])
        error = np.max(np.abs(values[:, 1:].sum(axis=0) * dx / energy - 1))
        assert error < 1e-9
        max_conservation = max(max_conservation, float(error))
        with gzip.open(OUT / row["trajectory_file"], "rt", encoding="utf-8-sig") as f:
            trajectory = np.loadtxt(f, delimiter=",", skiprows=1)
        assert np.isfinite(trajectory).all() and np.all(np.diff(trajectory[:, 0]) > 0)
        assert abs(trajectory[-1, 3]) < max(1e-7, float(row["N0"]) * 1e-8)
        trajectory_energy = np.trapezoid(trajectory[:, 5], trajectory[:, 0] * 1e-3)
        trajectory_diff = abs(trajectory_energy / energy - 1)
        max_trajectory_energy_diff = max(max_trajectory_energy_diff, float(trajectory_diff))
        assert trajectory_diff < 0.005
        assert (OUT / row["figure_file"]).is_file()

    cases = model.read_cases()
    selections = [
        ("S1_fixed_N0", 1e3, 4.0, 0.02),
        ("S1_fixed_N0", 1e7, 4.0, 0.02),
        ("S1_fixed_delta0", 1e7, 2000.0, 0.02),
        ("S2_epsilon", 1e3, 4.0, 0.0001),
        ("S2_epsilon", 2e4, 4.0, 0.0001),
        ("S2_epsilon", 31622.78, 4.0, 1.0),
    ]
    checks = []
    model.NBINS, model.SIGMA_BINS = 800, 4.0  # same smoothing width in metres
    for series, kc, n0, eps in selections:
        case = next(c for c in cases if c["series"] == series and np.isclose(c["kc"], kc)
                    and np.isclose(c["N0"], n0) and c["eps"] == eps and c["omega0"] == 0)
        high = model.simulate(case)
        low = np.asarray(profiles[case["case_id"]])[:, 2]
        projected = high["intensity"].reshape(400, 2).mean(axis=1)
        l1 = float(np.sum(np.abs(projected - low)) / np.sum(low))
        peak = float(abs(projected.max() / low.max() - 1))
        assert l1 < 0.05 and peak < 0.10, (case["case_id"], l1, peak)
        checks.append(dict(case_id=case["case_id"], relative_L1=l1, relative_peak_change=peak))
        print(f"[PASS] 400/800 bins {case['case_id']}: L1={l1:.3%}, peak={peak:.3%}", flush=True)

    report = dict(conditions=171, valid=168, geometry_invalid=3,
                  individual_pngs=len(list((OUT / "conditions").glob("*.png"))),
                  family_pngs=len(list((OUT / "families").glob("*.png"))),
                  max_csv_conservation_error=max_conservation,
                  max_exported_trajectory_integral_relative_difference=max_trajectory_energy_diff,
                  spatial_resolution_checks=checks)
    assert report["individual_pngs"] == 168 and report["family_pngs"] == 19
    (OUT / "export_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
