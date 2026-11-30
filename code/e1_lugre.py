"""E1 静摩擦初测输入 v2 LuGre，计算第一次滑移的两种沉积代理。"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
from scipy.integrate import cumulative_trapezoid, solve_ivp, trapezoid


BOARD_CM = 60.0
HEIGHTS_CM = {'lower': (33.6, 33.8, 33.9), 'upper': (37.4, 35.5, 35.0, 34.5, 34.0)}
SPEEDS_MM_S = (5, 10, 20, 50, 100, 200, 500)


def estimate_mu_s():
    lower = max(HEIGHTS_CM['lower'])
    upper = min(HEIGHTS_CM['upper'])
    mu_lo, mu_hi = [h / np.sqrt(BOARD_CM**2 - h**2) for h in (lower, upper)]
    return dict(lower=float(mu_lo), center=float((mu_lo + mu_hi) / 2), upper=float(mu_hi))


def cases(vm, estimates):
    base = vm.DEFAULT.copy()
    return {
        'legacy': base,
        **{f'e1_{key}': dict(base, mu_s=mu_s) for key, mu_s in estimates.items()},
        'mu_k_040': dict(base, mu_s=estimates['center'], mu_k=0.40),
        'mu_k_060': dict(base, mu_s=estimates['center'], mu_k=0.60),
        'v_s_005': dict(base, mu_s=estimates['center'], vs=0.005),
        'v_s_020': dict(base, mu_s=estimates['center'], vs=0.020),
    }


def geometry(vm, p, state):
    x, y, angle, vx, vy, omega, _ = state
    x_tip = x + vm.L * np.sin(angle)
    v_rel = vx + vm.L * np.cos(angle) * omega + p['v_board']
    compression = vm.L * np.cos(angle) - y
    compression_rate = -vm.L * np.sin(angle) * omega - vy
    normal_trial = p['kn'] * compression + p['cn'] * compression_rate
    return x_tip, v_rel, compression, normal_trial


def calculate(vm, p, fine):
    # The identities for dissipated power below require sigma1 = sigma2 = 0.
    assert p['friction'] == 'lugre_springslider' and p['sigma1'] == p['sigma2'] == 0
    rhs, initial, _ = vm.rhs_factory(p)

    def first_stop(_, state):
        return geometry(vm, p, state)[1]

    def contact_loss(_, state):
        _, _, compression, normal_trial = geometry(vm, p, state)
        return min(compression, normal_trial / p['kn'])

    for event in (first_stop, contact_loss):
        event.terminal = True
        event.direction = -1

    sol = solve_ivp(
        rhs, (0, 0.008), initial, method='DOP853', dense_output=True,
        events=(first_stop, contact_loss), max_step=5e-6 if fine else 1e-5,
        rtol=1e-10 if fine else 1e-8, atol=1e-12 if fine else 1e-10,
    )
    if not sol.success:
        raise RuntimeError(sol.message)
    stop = bool(sol.t_events[0].size)
    lost = bool(sol.t_events[1].size)
    t = np.linspace(0, sol.t[-1], 16001 if fine else 8001)
    state = sol.sol(t)
    x_tip, velocity, compression, normal_trial = geometry(vm, p, state)
    normal = np.where(compression > 0, np.maximum(normal_trial, 0), 0)
    xi = (x_tip - x_tip[0]) + p['v_board'] * t
    if xi[-1] <= 0 or np.any(np.diff(xi) <= 0):
        raise ValueError('First-slip spatial profile requires a strictly increasing coordinate.')
    elastic_force = p['sigma0'] * state[-1]
    mu_ss = p['mu_k'] + (p['mu_s'] - p['mu_k']) * np.exp(-(velocity / p['vs'])**2)
    g_force = normal * mu_ss
    contact = normal > 1e-9 * p['n0']
    elastic_force_contact = np.where(contact, elastic_force, 0)
    # D = F_r v - d(sigma0*z^2/2)/dt = (sigma0*z)^2 |v| / G.
    # Use the same contact threshold and denominator floor as rhs_factory.
    i_m1 = normal
    i_m2 = elastic_force_contact**2 / np.maximum(g_force, 1e-12)
    rates = np.stack((i_m1, i_m2)) * np.abs(velocity)
    cumulative = cumulative_trapezoid(rates, t, axis=1, initial=0)
    energy_in = trapezoid(elastic_force_contact * velocity, t)
    z_energy_delta = (elastic_force[-1]**2 - elastic_force[0]**2) / (2 * p['sigma0'])
    energy_error = abs(energy_in - z_energy_delta - cumulative[1, -1]) / cumulative[1, -1]

    # Integrate q dt, then divide the integral over each spatial bin by its width.
    # This gives the average density even when the time steps crowd near v = 0.
    edges = np.linspace(0, xi[-1], 201)
    bin_profiles = np.array([np.diff(np.interp(edges, xi, item)) / np.diff(edges) for item in cumulative])
    plateau = bin_profiles[:, 40:160].mean(axis=1)
    tail_ratios = bin_profiles[:, -10:].mean(axis=1) / plateau
    normalized = bin_profiles / plateau[:, None]
    spatial_totals = trapezoid(np.stack((i_m1, i_m2)), xi, axis=1)
    mapping_error = float(np.max(np.abs(spatial_totals / cumulative[:, -1] - 1)))

    record = dict(
        end_reason='first_velocity_zero' if stop else 'contact_loss' if lost else 'time_limit',
        end_time_ms=t[-1] * 1e3, first_stop_ms=t[-1] * 1e3 if stop else None,
        span_mm=xi[-1] * 1e3, normal_min_n=normal.min(), normal_max_n=normal.max(),
        m1_integral_j=cumulative[0, -1], m2_dissipation_j=cumulative[1, -1],
        friction_work_j=energy_in, bristle_energy_change_j=z_energy_delta,
        m1_tail_ratio=tail_ratios[0], m2_tail_ratio=tail_ratios[1],
        shape_mae_pct=100 * np.mean(np.abs(normalized[1] - normalized[0])),
        energy_balance_relative_error=energy_error, spatial_mapping_relative_error=mapping_error,
    )
    profile = dict(x_mm=(edges[:-1] + edges[1:]) * 500, densities=bin_profiles,
                   normalized=normalized)
    return record, profile


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot_summary(rows, profiles, vm, estimates, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    font = Path(r'C:\Windows\Fonts\msyh.ttc')
    if font.is_file():
        font_manager.fontManager.addfont(str(font))
        plt.rcParams['font.family'] = font_manager.FontProperties(fname=str(font)).get_name()
    plt.rcParams['axes.unicode_minus'] = False
    colors = {'legacy': '#7b8796', 'e1_center': '#176e8e', 'mu_k_040': '#c47727', 'mu_k_060': '#6f4f8a'}
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.4), layout='constrained')
    fig.suptitle('E1 静摩擦初测输入 v2 LuGre｜首次滑移与沉积代理', fontsize=17)
    for case, label in [('legacy', '原模型 μs=0.62'), ('e1_center', 'E1 中点'),
                        ('mu_k_040', 'E1 中点，μk=0.40'), ('mu_k_060', 'E1 中点，μk=0.60')]:
        selected = [row for row in rows if row['case'] == case]
        axes[0, 0].plot(SPEEDS_MM_S, [row['span_mm'] * 1000 for row in selected],
                        marker='o', ms=4, lw=1.6, color=colors[case], label=label)
    axes[0, 0].set(xscale='log', yscale='log', xlabel='板速（mm/s）', ylabel='首次滑移跨度（μm）')
    axes[0, 0].legend(fontsize=8)

    axes[0, 1].set(xlabel='相对位置（0 为起点，1 为首次停滑）', ylabel='空间密度 / 中段均值')
    for speed, color in [(5, '#c47727'), (10, '#176e8e'), (20, '#6f4f8a')]:
        row = next(row for row in rows if row['case'] == 'e1_center' and row['speed_mm_s'] == speed)
        profile = profiles['e1_center', speed]
        relative_x = profile['x_mm'] / row['span_mm']
        axes[0, 1].plot(relative_x, profile['normalized'][1], color=color, label=f'M2 · {speed} mm/s')
        axes[0, 1].plot(relative_x, profile['normalized'][0], color=color, alpha=0.55, ls='--')
    axes[0, 1].plot([], [], '--', color='#7b8796', label='M1（同色对应同板速）')
    axes[0, 1].legend(fontsize=8)

    for case, style, label in [('legacy', ':', '原模型 M2'), ('e1_center', '-', 'E1 中点 M2'),
                               ('v_s_005', '--', 'E1 中点 M2，vs=5 mm/s'),
                               ('v_s_020', '-.', 'E1 中点 M2，vs=20 mm/s')]:
        selected = [row for row in rows if row['case'] == case]
        axes[1, 0].plot(SPEEDS_MM_S, [row['m2_tail_ratio'] for row in selected],
                        marker='o', ms=4, ls=style, label=label)
    center = [row for row in rows if row['case'] == 'e1_center']
    axes[1, 0].plot(SPEEDS_MM_S, [row['m1_tail_ratio'] for row in center], color='0.5', label='E1 中点 M1')
    axes[1, 0].set(xscale='log', xlabel='板速（mm/s）', ylabel='末端 5% / 中段 20–80%')
    axes[1, 0].legend(fontsize=8)

    speed_axis = np.geomspace(1, 500, 300)
    mu_k = vm.DEFAULT['mu_k']
    for vs, style in [(5, '--'), (10, '-'), (20, '-.')]:
        mu = mu_k + (estimates['center'] - mu_k) * np.exp(-(speed_axis / vs)**2)
        axes[1, 1].plot(speed_axis, mu, ls=style, label=f'vs={vs} mm/s')
    axes[1, 1].set(xscale='log', xlabel='稳态相对滑速（mm/s）', ylabel='稳态 M2/M1 代理比值')
    axes[1, 1].legend(fontsize=8)
    for ax in axes.flat:
        ax.grid(alpha=0.23)
    fig.savefig(path, dpi=190)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    repo = Path(__file__).resolve().parents[1]
    parser.add_argument('--repo', type=Path, default=repo, help='包含 code/v2_model.py 的项目根目录')
    parser.add_argument('--out', type=Path, default=repo / 'simulations' / 'E1_LuGre_2026-11-12')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str((args.repo / 'code').resolve()))
    import v2_model as vm

    estimates = estimate_mu_s()
    rows, profile_rows, profiles = [], [], {}
    verification = dict(energy_balance=0.0, time_relative=0.0, span_relative=0.0,
                        tail_ratio_absolute=0.0, spatial_mapping_relative=0.0)
    for label, case in cases(vm, estimates).items():
        for speed in SPEEDS_MM_S:
            p = dict(case, v_board=speed * 1e-3)
            coarse, _ = calculate(vm, p, fine=False)
            fine, profile = calculate(vm, p, fine=True)
            if coarse['end_reason'] != fine['end_reason']:
                raise RuntimeError(f'End event did not converge for {label} at {speed} mm/s')
            for key, field in [('time_relative', 'end_time_ms'), ('span_relative', 'span_mm')]:
                verification[key] = max(verification[key], abs(fine[field] - coarse[field]) / fine[field])
            for field in ('m1_tail_ratio', 'm2_tail_ratio'):
                verification['tail_ratio_absolute'] = max(verification['tail_ratio_absolute'], abs(fine[field] - coarse[field]))
            verification['energy_balance'] = max(verification['energy_balance'], fine['energy_balance_relative_error'])
            verification['spatial_mapping_relative'] = max(verification['spatial_mapping_relative'], fine['spatial_mapping_relative_error'])
            rows.append(dict(case=label, speed_mm_s=speed, mu_s=p['mu_s'], mu_k=p['mu_k'],
                             v_s_mm_s=p['vs'] * 1e3, **fine))
            profiles[label, speed] = profile
            for x, i1, i2, i1_norm, i2_norm in zip(profile['x_mm'], *profile['densities'], *profile['normalized']):
                profile_rows.append(dict(case=label, speed_mm_s=speed, x_mm=x, m1_density_n=i1,
                                         m2_density_n=i2, m1_normalized=i1_norm, m2_normalized=i2_norm))

    if max(verification.values()) >= 2e-4:
        raise RuntimeError(f'Numerical checks failed: {verification}')
    model_file = Path(vm.__file__).resolve()
    details = dict(model='code/v2_model.py', model_sha256=hashlib.sha256(model_file.read_bytes()).hexdigest(),
                   baseline_parameters=vm.DEFAULT, e1_board_cm=BOARD_CM, e1_heights_cm=HEIGHTS_CM,
                   e1_conditional_mu_s=estimates, cases=len(rows), checks=verification)
    (args.out / 'verification.json').write_text(json.dumps(details, indent=2) + '\n', encoding='utf-8')
    write_csv(args.out / 'cases.csv', rows)
    write_csv(args.out / 'profiles.csv', profile_rows)
    with tempfile.TemporaryDirectory(prefix='e1-lugre-mpl-') as config_dir:
        os.environ.setdefault('MPLCONFIGDIR', config_dir)
        plot_summary(rows, profiles, vm, estimates, args.out / 'E1_LuGre.png')
    print(json.dumps(details, indent=2))


if __name__ == '__main__':
    main()
