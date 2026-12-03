"""Verify COMSOL v3 traces and map deposition proxies to the moving board."""

import argparse
import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import find_peaks

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
from deposit_profile import deposit_profile, profile_integral, total_deposit, trace_coordinate

DEFAULT_OUTPUT = ROOT / "simulations" / "V3_COMSOL_chalk_2026-12-03"
BASELINE = ROOT / "simulations" / "V3_单痕基准_2026-11-17"
CONTINUOUS = ROOT / "simulations" / "V3_全量复算_2026-11-17"
COLUMNS = (
    "time_s", "xi_m", "x_c_m", "y_c_m", "theta_deg", "x_tip_m", "y_tip_m",
    "relative_speed_m_s", "normal_n", "tangential_force_n", "lugre_z_m",
    "m1_rate_n_m_s", "m2_rate_w", "trial_normal_n", "tip_vy_m_s", "friction_scale_n",
)
CASES = {
    "speed_0p10": (0.1, 0.05),
    "nominal": (0.5, 0.2),
    "speed_1p00": (1.0, 0.05),
    "nominal_check": (0.5, 0.2),
}


def read_trace(path, speed, end):
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            cells = tuple(cell.strip() for cell in line.removeprefix("%").strip().split(","))
            if cells == COLUMNS:
                break
        else:
            raise ValueError(f"Missing COMSOL trajectory column headers in {path}")
        matrix = np.loadtxt(stream, delimiter=",", comments="%", ndmin=2)
    if matrix.shape[1] != len(COLUMNS) or not np.isfinite(matrix).all():
        raise ValueError(f"Unexpected trajectory shape or nonfinite COMSOL values in {path}")
    trace = dict(zip(COLUMNS, matrix.T))
    t = trace["time_s"]
    if t[0] != 0 or not np.isclose(t[-1], end) or np.any(np.diff(t) <= 0):
        raise ValueError(f"Missing, duplicate, or unordered output times in {path}")
    np.testing.assert_allclose(
        [trace["xi_m"][0], trace["theta_deg"][0], trace["relative_speed_m_s"][0],
         trace["normal_n"][0], trace["y_tip_m"][0]],
        [0, 20, speed, 4, -0.0002], atol=1e-9, rtol=0,
    )
    return trace


def first_stop(trace):
    t, v = trace["time_s"], trace["relative_speed_m_s"]
    crossings = np.flatnonzero((v[:-1] > 0) & (v[1:] <= 0))
    if not crossings.size:
        return None
    i = crossings[0]
    fraction = v[i] / (v[i] - v[i + 1])
    stop_time = t[i] + fraction * (t[i + 1] - t[i])

    def through_stop(values):
        return np.r_[values[:i + 1], values[i] + fraction * (values[i + 1] - values[i])]

    stop_t = through_stop(t)
    return {
        "end_time_s": float(stop_time),
        "span_m": float(through_stop(trace["xi_m"])[-1]),
        "normal_at_end_n": float(through_stop(trace["normal_n"])[-1]),
        "m1_integral_n_m": total_deposit(stop_t, through_stop(trace["m1_rate_n_m_s"])),
        "m2_dissipation_j": total_deposit(stop_t, through_stop(trace["m2_rate_w"])),
    }


def crossing_time(t, values, index):
    return float(t[index] - values[index] * (t[index + 1] - t[index]) /
                 (values[index + 1] - values[index]))


def contact_transition(t, trial, height, index, loading):
    direction = -1 if loading else 1
    crossings = [crossing_time(t, values, index) for values in (trial, -height)
                 if direction * values[index] >= 0 and direction * values[index + 1] < 0]
    if crossings:
        return (max if loading else min)(crossings)
    # A sampled endpoint can be exactly zero after unilateral clipping.
    return float(t[index if loading else index + 1])


def summarize(trace, speed):
    t, xi, v, n, h = (trace[key] for key in
                      ("time_s", "xi_m", "relative_speed_m_s", "normal_n", "y_tip_m"))
    reversal = np.flatnonzero((v[:-1] >= 0) & (v[1:] < 0))
    unload = np.flatnonzero((n[:-1] > 0) & (n[1:] <= 0))
    gap = np.flatnonzero((h[:-1] < 0) & (h[1:] >= 0))
    reload = np.flatnonzero((n[:-1] <= 0) & (n[1:] > 0))
    upright = 90 - np.abs(trace["theta_deg"])
    horizontal = np.flatnonzero((upright[:-1] > 0) & (upright[1:] <= 0))
    trial = trace["trial_normal_n"]
    friction_work = total_deposit(t, -trace["tangential_force_n"] * v)
    z = trace["lugre_z_m"]
    stored = 0.5e5 * (z[-1]**2 - z[0]**2)
    m2 = total_deposit(t, trace["m2_rate_w"])
    result = {
        "board_speed_m_s": speed,
        "samples": int(t.size),
        "window_s": float(t[-1]),
        "first_stop": first_stop(trace),
        "normal_min_n": float(n.min()), "normal_max_n": float(n.max()),
        "tip_height_max_m": float(h.max()),
        "approach_to_backslip_count": int(reversal.size),
        "unload_entry_count": int(unload.size), "opening_entry_count": int(gap.size),
        "reload_entry_count": int(reload.size),
        "first_unload_s": contact_transition(t, trial, h, unload[0], loading=False) if unload.size else None,
        "first_opening_s": crossing_time(t, h, gap[0]) if gap.size else None,
        "first_reload_s": contact_transition(t, trial, h, reload[0], loading=True) if reload.size else None,
        "first_horizontal_s": crossing_time(t, upright, horizontal[0]) if horizontal.size else None,
        "reload_count_before_horizontal": int(np.count_nonzero(reload < horizontal[0]))
        if horizontal.size else int(reload.size),
        "unloaded_sample_count": int(np.count_nonzero(n <= 0)),
        "open_sample_count": int(np.count_nonzero(h >= 0)),
        "m1_integral_n_m": total_deposit(t, trace["m1_rate_n_m_s"]),
        "m2_dissipation_j": m2,
        "dry_lugre_balance_relative_error": float(abs(friction_work - stored - m2) / m2),
        "board_coordinate_error_m": float(np.max(np.abs(xi - trace_coordinate(t, v)))),
    }
    if result["dry_lugre_balance_relative_error"] > 1e-3 or result["board_coordinate_error_m"] > 3e-7:
        raise ValueError(f"Coordinate or LuGre work balance failed at {speed:g} m/s: {result}")
    return result


def spatial_profiles(trace, outdir, case, end, bin_m=5e-5):
    if end is not None:
        valid = trace["time_s"] < end
        trace = {key: values[valid] for key, values in trace.items()}
    # Include the interval ending immediately after the last nonzero trapezoid endpoint.
    active = np.flatnonzero((trace["m1_rate_n_m_s"] > 0) | (trace["m2_rate_w"] > 0))
    span = slice(max(0, active[0] - 1), active[-1] + 2)
    t, xi = trace["time_s"][span], trace["xi_m"][span]
    n_bins = int(np.ceil(np.ptp(xi) / bin_m))
    rows = []
    for key in ("m1_rate_n_m_s", "m2_rate_w"):
        q = trace[key][span]
        centres, density = deposit_profile(t, q, xi=xi, nbins=n_bins, sigma_bins=0)
        np.testing.assert_allclose(profile_integral(centres, density),
                                   total_deposit(trace["time_s"], trace[key]), rtol=1e-10)
        rows.append(density)
    np.savetxt(outdir / f"profile_{case}.csv", np.column_stack((centres, *rows)), delimiter=",",
               header="xi_m,m1_density_n,m2_density_j_m", comments="", fmt="%.12g")
    return centres, *rows


def nominal_dynamics(trace, opening_time):
    t, v, n = (trace[k] for k in ("time_s", "relative_speed_m_s", "normal_n"))
    windows = []
    for lo, hi in ((0.0, 0.05), (0.05, 0.1), (0.1, opening_time)):
        mask = (t >= lo) & (t <= hi)
        peak, _ = find_peaks(v[mask], prominence=0.005)
        periods = np.diff(t[mask][peak])
        windows.append({
            "start_s": lo, "end_s": hi,
            "vslip_min_m_s": float(v[mask].min()), "vslip_max_m_s": float(v[mask].max()),
            "normal_min_n": float(n[mask].min()), "normal_max_n": float(n[mask].max()),
            "velocity_peaks_prominence_0p005_count": int(peak.size),
            "peak_spacing_median_s": float(np.median(periods)) if periods.size else None,
            "peak_spacing_cv": float(np.std(periods) / np.mean(periods)) if periods.size > 1 else None,
        })
    return windows


def compare_references(traces, summaries):
    with (BASELINE / "summary.json").open(encoding="utf-8") as stream:
        expected = json.load(stream)["result"]
    nominal = summaries["nominal"]["first_stop"]
    check = summaries["nominal_check"]["first_stop"]
    relative_archive = {key: abs(nominal[key] / expected[key] - 1) for key in nominal}
    relative_refinement = {key: abs(nominal[key] / check[key] - 1) for key in nominal}
    if max(relative_archive.values()) > 3e-4 or max(relative_refinement.values()) > 3e-4:
        raise ValueError(f"Nominal first-slip validation failed: {relative_archive}, {relative_refinement}")
    fine, coarse = summaries["nominal"], summaries["nominal_check"]
    events = ("first_unload_s", "first_opening_s", "first_horizontal_s", "first_reload_s")
    event_differences = {key: abs(fine[key] - coarse[key]) for key in events}
    count_fields = ("unload_entry_count", "opening_entry_count", "reload_entry_count")
    if max(event_differences.values()) > 2e-5 or any(fine[key] != coarse[key] for key in count_fields):
        raise ValueError(f"Long-window nominal contact convergence failed: {event_differences}")
    with (CONTINUOUS / "cases.csv").open(encoding="utf-8", newline="") as stream:
        archived_cases = {float(row["board_speed_m_s"]): row for row in csv.DictReader(stream)
                          if row["study"] == "S9"}
    archive = np.genfromtxt(CONTINUOUS / "post_stop.csv", delimiter=",", names=True)
    comparison = {}
    for case, (speed, _) in CASES.items():
        if case == "nominal_check":
            continue
        original = archive[np.isclose(archive["board_speed_m_s"], speed)]
        trace = traces[case]
        item = {
            key + "_max_abs_error": float(np.max(np.abs(
                np.interp(original["time_s"], trace["time_s"], trace[key]) - original[archive_key]
            ))) for key, archive_key in (("xi_m", "xi_m"), ("normal_n", "normal_n"),
                                        ("relative_speed_m_s", "relative_speed_m_s"),
                                        ("y_tip_m", "tip_height_m"))
        }
        reference_stop = float(archived_cases[speed]["first_stop_s"])
        item["first_stop_abs_error_s"] = abs(summaries[case]["first_stop"]["end_time_s"] - reference_stop)
        if (item["first_stop_abs_error_s"] > 2e-6 or item["xi_m_max_abs_error"] > 2e-6 or
                item["normal_n_max_abs_error"] > 0.02 or item["relative_speed_m_s_max_abs_error"] > 0.01 or
                item["y_tip_m_max_abs_error"] > 1e-6):
            raise ValueError(f"S9 cross-solver verification failed at {speed:g} m/s: {item}")
        comparison[case] = item
    return {"first_slip_archive_relative_error": relative_archive,
            "first_slip_refinement_relative_change": relative_refinement,
            "long_window_event_abs_changes_s": event_differences,
            "s9_trace": comparison}


def plot(outdir, traces, profiles, summaries):
    colors = {"speed_0p10": "#3268a8", "nominal": "#006a59", "speed_1p00": "#ae542b"}
    nominal = traces["nominal"]
    t = nominal["time_s"] * 1e3
    stop = summaries["nominal"]["first_stop"]["end_time_s"] * 1e3
    first_mask = t <= 5
    fig, axs = plt.subplots(3, 2, figsize=(11, 9), layout="constrained")
    fig.suptitle("Chalk trick | COMSOL 6.4 transient simulation", fontsize=16)
    axes = axs[0, 0], axs[1, 0]
    for ax, key, label in zip(axes, ("relative_speed_m_s", "normal_n"),
                              ("Relative tip speed (m/s)", "Normal force (N)")):
        ax.plot(t[first_mask], nominal[key][first_mask], color=colors["nominal"])
        ax.axvline(stop, color="0.35", ls="--", lw=1, label=f"First stop {stop:.3f} ms")
        ax.axhline(0, color="0.7", lw=0.8)
        ax.set(xlabel="Time (ms)", ylabel=label)
    axes[0].legend(frameon=False)
    axes[0].set_title("Nominal startup at 0.50 m/s")
    for case, color in colors.items():
        trace = traces[case]
        common = trace["time_s"] <= 0.05
        axs[0, 1].plot(1e3 * trace["time_s"][common], trace["relative_speed_m_s"][common],
                       color=color, label=f"{CASES[case][0]:.2f} m/s")
    axs[0, 1].axhline(0, color="0.7", lw=0.8)
    axs[0, 1].set(title="Board speed comparison", xlabel="Time (ms)", ylabel="Relative tip speed (m/s)")
    axs[0, 1].legend(frameon=False)
    centres, m1, m2 = profiles["nominal"]
    axs[1, 1].plot(1e3 * centres, m1 / m1.max(), color="#805826", label="M1 load × slip")
    axs[1, 1].plot(1e3 * centres, m2 / m2.max(), color="#006a59", label="M2 dry LuGre loss")
    axs[1, 1].set(title="Nominal deposition before rod reaches horizontal", xlabel="Board coordinate (mm)",
                  ylabel="Per-curve normalized density")
    axs[1, 1].legend(frameon=False)
    extended = summaries["nominal"]
    events = ((extended["first_unload_s"], "#ad592d", "First unload"),
              (extended["first_horizontal_s"], "0.3", "Rod horizontal"))
    for ax, key, scale, label in (
        (axs[2, 0], "normal_n", 1, "Normal force (N)"),
        (axs[2, 1], "y_tip_m", 1e3, "Tip height (mm)"),
    ):
        ax.plot(t, scale * nominal[key], color=colors["nominal"])
        ax.axhline(0, color="0.7", lw=0.8)
        ax.axvspan(1e3 * extended["first_horizontal_s"], t[-1], color="0.35", alpha=0.12)
        for when, color, event in events:
            ax.axvline(1e3 * when, color=color, ls="--", lw=1, label=event)
        ax.set(xlabel="Time (ms)", ylabel=label, xlim=(0, 200))
    axs[2, 0].set_title("Nominal extended transient")
    axs[2, 1].set_title("Tip opening and post-release rotation")
    axs[2, 1].legend(frameon=False)
    for ax in axs.flat:
        ax.grid(alpha=0.16)
    fig.savefig(outdir / "chalk_comsol.png", dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTPUT)
    outdir = parser.parse_args().outdir
    traces = {case: read_trace(outdir / f"{case}.csv", *inputs) for case, inputs in CASES.items()}
    summaries = {case: summarize(traces[case], speed) for case, (speed, _) in CASES.items()}
    comparison = compare_references(traces, summaries)
    profiles = {case: spatial_profiles(trace, outdir, case, summaries[case]["first_horizontal_s"])
                for case, trace in traces.items() if case != "nominal_check"}
    plot(outdir, traces, profiles, summaries)
    result = {"cases": summaries, "verification": comparison,
              "nominal_velocity_peak_windows": nominal_dynamics(traces["nominal"],
                                                               summaries["nominal"]["first_opening_s"])}
    text = json.dumps(result, indent=2, allow_nan=False)
    (outdir / "summary.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
