"""Audit periodic COMSOL contact events and synthesize an optically resolved chalk line."""

import argparse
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
from observation_model import camera_response, footprint_kernel, render_mass

OUTPUT = ROOT / "simulations" / "V4_COMSOL_stable_dashes_2026-12-03"
CASES = ("stable", "refined", "perturbed", "lower_speed", "rigid_control", "beveled_sidewall")
SETTLED_FROM = .35
BIN_M = 1e-5
FOOTPRINT = (.00025, .00004, .25, .000025)
COMMON = ("time_s", "board_speed_m_s", "gap_m", "normal_n", "side_n", "angle_rad", "bend_m",
          "centre_x_m", "centre_y_m", "vx_m_s", "vy_m_s", "omega_rad_s", "bend_rate_m_s",
          "mechanical_j", "board_power_w", "friction_power_w", "damping_power_w")
COLUMNS = COMMON + tuple(f"s{i}_{key}" for i in range(8) for key in ("board_m", "wear_w", "loss_w"))


def load_case(path):
    with path.open(encoding="utf-8-sig") as source:
        for line in source:
            if tuple(line.removeprefix("%").strip().split(",")) == COLUMNS:
                break
        else:
            raise ValueError(f"Unexpected COMSOL headers in {path}")
        matrix = np.loadtxt(source, delimiter=",", comments="%", ndmin=2)
    data = dict(zip(COLUMNS, matrix.T))
    time = data["time_s"]
    if (matrix.shape[1] != len(COLUMNS) or not np.isfinite(matrix).all() or time[0] != 0 or
            not np.isclose(time[-1], .48) or np.any(np.diff(time) <= 0)):
        raise ValueError(f"Incomplete or invalid COMSOL trace in {path}")
    return data


def variation(values):
    return float(np.std(values) / np.mean(values))


def events(data):
    t, g = data["time_s"], data["gap_m"]
    up = np.flatnonzero((g[:-1] <= 0) & (g[1:] > 0))
    down = np.flatnonzero((g[:-1] > 0) & (g[1:] <= 0))

    def roots(indices):
        return t[indices] - g[indices] * (t[indices + 1] - t[indices]) / (g[indices + 1] - g[indices])

    liftoff, touchdown = roots(up), roots(down)
    ends = np.searchsorted(touchdown, liftoff)
    valid = (liftoff >= SETTLED_FROM) & (ends < touchdown.size)
    liftoff, touchdown = liftoff[valid], touchdown[ends[valid]]
    # Retain resolved airborne intervals. These independently require geometric gap and zero normal load.
    keeps = (touchdown - liftoff) >= 80e-6
    liftoff, touchdown = liftoff[keeps], touchdown[keeps]
    in_air = g > 0
    np.testing.assert_allclose(data["normal_n"][in_air], 0, atol=1e-10)
    return liftoff, touchdown


def shape_gaps(data, tip_inset):
    z = np.repeat([1, .97, 2/3, 1/3], 2)
    radius = (0.0035 - np.r_[tip_inset, tip_inset, np.zeros(6)]) * np.tile([-1., 1.], 4)
    phi = .5*z**2*(3-z) + .15 - 1.05*z
    slope = (3*z - 1.5*z**2 - 1.05) / .08
    bend, angle = data["bend_m"][:, None], data["angle_rad"][:, None]
    along = (z-.5)*.08 - radius*np.sin(bend*slope)
    across = bend*phi + radius*np.cos(bend*slope)
    nodes = data["centre_y_m"][:, None] - along*np.cos(angle) + across*np.sin(angle)
    np.testing.assert_allclose(nodes.min(axis=1), data["gap_m"], atol=2e-12, rtol=0)
    return nodes


def powder_transfer(dt, source, activity, attach_time=.00012, air_time=.0012):
    """Piecewise-constant generation, transfer and loss from a local powder reservoir."""
    capture = activity / attach_time
    escape = (1-activity) / air_time
    rate = capture + escape
    produced = source * dt[:, None]
    gain = -np.expm1(-rate * dt[:, None])
    supplied = source * gain / rate
    reservoir = np.zeros(source.shape[1])
    attached = np.empty_like(source)
    lost = np.empty_like(source)
    for i, (decay, refill) in enumerate(zip(gain, supplied)):
        remaining = (1-decay)*reservoir + refill
        outgoing = np.maximum(reservoir + produced[i] - remaining, 0)
        attached[i] = outgoing * capture[i] / rate[i]
        lost[i] = outgoing * escape[i] / rate[i]
        reservoir = remaining
    np.testing.assert_allclose(produced.sum(), attached.sum() + lost.sum() + reservoir.sum(), rtol=2e-12)
    stats = {"transfer_fraction": float(attached.sum() / produced.sum()) if produced.sum() else 0.,
             "escaped_fraction": float(lost.sum() / produced.sum()) if produced.sum() else 0.,
             "stored_fraction": float(reservoir.sum() / produced.sum()) if produced.sum() else 0.}
    return attached, stats


def deposition(data, law="wear", attach_time=.00012, tip_inset=0):
    time = data["time_s"]
    gap = shape_gaps(data, tip_inset)
    pressure_depth = np.maximum(-gap, 0)
    activity = pressure_depth / (pressure_depth + 2e-6)
    midpoint = lambda a: (a[:-1] + a[1:]) / 2
    powder, stats = powder_transfer(np.diff(time),
        midpoint(np.column_stack([data[f"s{i}_{law}_w"] for i in range(8)])), midpoint(activity), attach_time)
    positions = midpoint(np.column_stack([data[f"s{i}_board_m"] for i in range(8)]))
    active = powder > 0
    start = np.floor(positions[active].min() / BIN_M) * BIN_M
    stop = np.ceil(positions[active].max() / BIN_M) * BIN_M
    edges = start + BIN_M*np.arange(int(round((stop-start)/BIN_M))+2)
    weights, _ = np.histogram(positions[active], edges, weights=powder[active])
    np.testing.assert_allclose(weights.sum(), powder.sum(), rtol=1e-11)
    return edges[0] + BIN_M/2, weights, stats


def observe(source, footprint=FOOTPRINT):
    origin, counts, _ = source
    half_y, sigma_x, tilt, blur = footprint
    kernel = footprint_kernel(half_y / BIN_M, sigma_x / BIN_M, tilt)
    x, y, field = render_mass(counts, kernel, source_x0=origin / BIN_M, psf_sigma_px=blur / BIN_M)
    np.testing.assert_allclose(field.sum(), counts.sum(), rtol=1e-11)
    # Unitless reflectance under a fixed saturating response. Gain is a display scenario.
    reflected = camera_response(field, gain=.8 / field.max(), mode="saturating")
    return x * BIN_M, y * BIN_M, reflected


def energy(data, start=SETTLED_FROM):
    keep = data["time_s"] >= start
    t = data["time_s"][keep]
    work = {key: float(np.trapezoid(data[key][keep], t)) for key in
            ("board_power_w", "friction_power_w", "damping_power_w")}
    mech = data["mechanical_j"][keep]
    storage = float(mech[-1] - mech[0])
    residual = work["board_power_w"] - work["friction_power_w"] - work["damping_power_w"] - storage
    scale = sum(abs(value) for value in work.values()) + abs(storage)
    rel = abs(residual) / max(scale, 1e-12)
    if rel > .003:
        raise ValueError(f"Mechanical work balance failed: {rel}")
    return {"board_input_j": work["board_power_w"], "friction_work_j": work["friction_power_w"],
            "damper_loss_j": work["damping_power_w"], "stored_change_j": storage, "relative_residual": rel}


def contact_summary(data):
    lift, land = events(data)
    t = data["time_s"]
    keep = t >= SETTLED_FROM
    result = {
        "speed_m_s": float(data["board_speed_m_s"][0]), "complete_flights": int(lift.size),
        "window_start_s": SETTLED_FROM, "window_end_s": float(t[-1]),
        "peak_gap_m": float(data["gap_m"][keep].max()), "peak_force_n": float(data["normal_n"][keep].max()),
        "peak_side_force_n": float(data["side_n"][keep].max()),
        "bending_range_m": float(np.ptp(data["bend_m"][keep])), "energy": energy(data),
    }
    if lift.size < 3:
        return result, lift, land
    periods = np.diff(lift)
    result.update({"period_s": float(np.median(periods)), "period_cv": variation(periods),
                   "flight_s": float(np.median(land-lift)), "flight_cv": variation(land-lift),
                   "period_drift": float(abs(np.median(periods[:len(periods)//2]) /
                                             np.median(periods[len(periods)//2:]) - 1))})
    return result, lift, land


def event_coordinates(data, times, inset):
    time = data["time_s"]
    gaps = shape_gaps(data, inset)
    surface = np.argmin(np.column_stack([np.interp(times, time, gap) for gap in gaps.T]), axis=1)
    paths = np.column_stack([np.interp(times, time, data[f"s{i}_board_m"]) for i in range(8)])
    return paths[np.arange(times.size), surface]


def image_summary(image, speed, period, board_lift):
    x, _, field = image
    profile = field.max(axis=0)
    pitch = speed * period
    # Exclude edge phases by taking only the span between interior mechanical liftoffs.
    left, right = board_lift[2], board_lift[-2]
    padded = (x >= left-pitch) & (x < right+pitch)
    peaks, _ = find_peaks(profile[padded], distance=max(1, int(.60*pitch/BIN_M)),
                          prominence=.20*profile[padded].max())
    global_peaks = np.flatnonzero(padded)[peaks]
    global_peaks = global_peaks[(x[global_peaks] >= left) & (x[global_peaks] < right)]
    mask = (x >= left) & (x < right)
    xs, p = x[mask], profile[mask]
    peaks = global_peaks - np.flatnonzero(mask)[0]
    if peaks.size < 3:
        return {"resolved_peaks": int(peaks.size)}, (xs, p / max(p.max(), 1e-30))
    normalized = p / np.median(p[peaks])
    pitches = np.diff(xs[peaks])
    phase = np.interp(xs[peaks], board_lift, np.arange(board_lift.size))
    centre_phase = float(np.angle(np.mean(np.exp(2j*np.pi*phase))) / (2*np.pi))
    # A mark near liftoff can straddle the phase origin. Count cycles centred
    # on the common peak phase, retaining only complete phase windows.
    cycles = np.rint(phase-centre_phase).astype(int)
    complete = np.arange(int(np.ceil(2.5-centre_phase)),
                         int(np.floor(board_lift.size-2.5-centre_phase))+1)
    phase_counts = np.array([np.count_nonzero(cycles == cycle) for cycle in complete])
    gaps = {}
    for level in (.05, .10, .20):
        spans = []
        for l, r in zip(peaks[:-1], peaks[1:]):
            blank = normalized[l:r+1] < level
            edges = np.flatnonzero(np.diff(np.r_[False, blank, False]))
            spans.append(max((b-a for a, b in zip(edges[::2], edges[1::2])), default=0)*BIN_M)
        gaps[f"gap_min_at_{level:g}_m"] = float(min(spans))
        gaps[f"gap_median_at_{level:g}_m"] = float(np.median(spans))
    info = {"resolved_peaks": int(peaks.size), "pitch_m": float(np.median(pitches)),
            "pitch_cv": variation(pitches), "peak_amplitude_cv": variation(p[peaks]),
            "peak_phase_offset_cycles": centre_phase,
            "peak_phase_rms_cycles": float(np.sqrt(np.mean((phase-centre_phase-cycles)**2))),
            "periods_with_one_peak_fraction": float(np.count_nonzero(phase_counts == 1) / phase_counts.size),
            "pitch_over_speed_period": float(np.median(pitches)/pitch), **gaps}
    return info, (xs, normalized)


def validate_stable(name, mechanical, optical):
    if (mechanical["complete_flights"] < 20 or mechanical.get("period_cv", 1) >= .02 or
            mechanical.get("period_drift", 1) >= .015 or mechanical.get("flight_cv", 1) >= .025 or
            optical["resolved_peaks"] < 15 or optical.get("gap_min_at_0.05_m", 0) <= 2*BIN_M or
            optical.get("pitch_cv", 1) >= .04 or optical.get("peak_amplitude_cv", 1) >= .10 or
            optical.get("periods_with_one_peak_fraction", 0) < .94 or
            optical.get("peak_phase_rms_cycles", 1) > .10 or
            abs(optical.get("pitch_over_speed_period", 0) - 1) >= .035):
        raise ValueError(f"Stable dashes did not pass time and image checks for {name}: {mechanical}, {optical}")


def draw(path, data, image, profile, lift, land, stats):
    x, y, field = image
    px, density = profile
    origin = px[0]
    width = stats["pitch_m"] * 10
    crop = (x >= origin) & (x <= origin+width)
    select = (px >= origin) & (px <= origin+width)
    t = data["time_s"]
    time_select = (t >= lift[1]) & (t <= lift[6])
    shifted = 1e3*(t[time_select]-lift[1])
    fig, axes = plt.subplots(3, 1, figsize=(11, 6.9), layout="constrained", height_ratios=(.7, 1, 1.35))
    fig.suptitle("Chalk dashes from a stable contact–flight cycle", fontsize=16)
    xx = 1e3*(x[crop]-origin)
    axes[0].imshow(field[:, crop], extent=(xx[0], xx[-1], y[0]*1e3, y[-1]*1e3), aspect="auto",
                   cmap="gray", vmin=0, vmax=.64, interpolation="nearest")
    axes[0].set(title="Synthetic trace with powder transfer and finite footprint", ylabel="Width (mm)")
    axes[0].tick_params(labelbottom=False)
    axes[1].plot(1e3*(px[select]-origin), density[select], color="#00715d", lw=1.3)
    axes[1].axhline(.05, color="0.5", lw=.75, ls="--", label="5% of median peak")
    axes[1].set(xlabel="Distance on board (mm)", ylabel="Relative optical intensity", xlim=(xx[0], xx[-1]))
    axes[1].legend(frameon=False, loc="upper right")
    right = axes[2].twinx()
    gap_line, = axes[2].plot(shifted, 1e3*data["gap_m"][time_select], color="#126d97", label="Gap")
    force_line, = right.plot(shifted, data["normal_n"][time_select], color="#a64f27", label="Normal force")
    for start, end in zip(lift[1:6], land[1:6]):
        axes[2].axvspan(1e3*(start-lift[1]), 1e3*(end-lift[1]), alpha=.10, color="#126d97")
    axes[2].axhline(0, lw=.6, color="0.65")
    axes[2].set(xlabel="Time after lift-off (ms)", ylabel="All-point gap (mm)")
    right.set_ylabel("Normal force (N)")
    axes[2].legend(handles=[gap_line, force_line], frameon=False, loc="upper right")
    fig.savefig(path, dpi=175)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=OUTPUT)
    args = parser.parse_args()
    outdir = args.outdir
    results = {}
    for case in CASES:
        data = load_case(outdir / (case + ".csv"))
        mechanical, lift, land = contact_summary(data)
        results[case] = mechanical
        if lift.size < 3:
            continue
        inset = .0022 if case == "beveled_sidewall" else 0
        source = deposition(data, tip_inset=inset)
        image = observe(source)
        board_lift = event_coordinates(data, lift, inset)
        mechanical["liftoff_pitch_m"] = float(np.median(np.diff(board_lift)))
        args_image = mechanical["speed_m_s"], mechanical["period_s"], board_lift
        optical, profile = image_summary(image, *args_image)
        mechanical.update({"optical": optical, "powder_balance": source[2]})
        if case in ("stable", "refined", "perturbed", "lower_speed", "beveled_sidewall"):
            validate_stable(case, mechanical, optical)
        if case == "stable":
            regularity = {
                "relaxation_proxy": (deposition(data, law="loss"), FOOTPRINT),
                "slower_powder_capture": (deposition(data, attach_time=.00024), FOOTPRINT),
                "wider_footprint": (source, (.00035, .00008, .31, .00005)),
            }
            mechanical["optical_sensitivity"] = {}
            for name, (scenario, footprint) in regularity.items():
                metrics, _ = image_summary(observe(scenario, footprint), *args_image)
                validate_stable(name, mechanical, metrics)
                mechanical["optical_sensitivity"][name] = metrics
            draw(outdir / "stable_dashes.png", data, image, profile, lift, land, optical)
            np.savetxt(outdir / "stable_profile.csv", np.column_stack(profile), delimiter=",", comments="",
                       header="board_m,relative_intensity", fmt="%.10g")
            np.savetxt(outdir / "stable_events.csv", np.column_stack([lift, land, land-lift, board_lift]), delimiter=",",
                       comments="", header="liftoff_s,recontact_s,flight_s,board_liftoff_m", fmt="%.10g")
    reference = results["stable"]
    for variant in ("refined", "perturbed"):
        compare = results[variant]
        if (abs(compare["period_s"]/reference["period_s"]-1) > .005 or
                abs(compare["optical"]["pitch_m"]/reference["optical"]["pitch_m"]-1) > .015):
            raise ValueError(f"COMSOL numerical or initial-perturbation comparison failed: {variant}")
    (outdir / "summary.json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
