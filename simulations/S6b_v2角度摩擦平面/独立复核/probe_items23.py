# -*- coding: utf-8 -*-
"""Probe: item-2 stiff penalty (kn=2e6) and item-3 rigid runtime / event behavior."""
import sys
from pathlib import Path
import time

sys.dont_write_bytecode = True
REPO = str(Path(__file__).resolve().parents[3] / "code")
sys.path.insert(0, REPO)
import numpy as np  # noqa: E402
import v2_model as vm  # noqa: E402


def P(**over):
    p = dict(vm.DEFAULT)
    p.update(over)
    return p


print("=== item2 probe: kn=2e6, tmax=6ms, ratio conv B ===")
for th in (20.0, 25.0, 30.0):
    for ms in (0.40, 0.62, 0.90):
        p = P(mu_s=ms, mu_k=ms / 1.2157, kn=2.0e6, theta0_deg=th)
        t0 = time.time()
        info, tr = vm.simulate(p, t_max=6e-3)
        dt = time.time() - t0
        vr = tr["v_rel"]
        tt = tr["tt"]
        idx = None
        for j in range(1, len(tt)):
            if tt[j] > 5e-5 and (vr[j] <= 0.0 or abs(vr[j]) < 1e-3):
                idx = j
                break
        print("th=%4.1f mu_s=%.2f | t_end=%.4f touch=%s info_i=%d/%d my_i=%s "
              "t_stop=%.4f vr_min_stop=%.5f Nmin=%.3f Nmax=%.3f Nrel=%.3f wall=%.2fs"
              % (th, ms, info["t_end_ms"], info["touch_end"], info["i_stop"],
                 len(tt) - 1, str(idx), info["t_stop_ms"],
                 info["v_rel_min"], info["N_min"], info["N_max"],
                 info["N_rel_std"], dt))

print("=== item3 probe: rigid, mu_s=0.62, tmax=6ms ===")
for th in (20.0, 30.0, 34.0, 36.0, 40.0):
    p = P(mu_s=0.62, theta0_deg=th, contact="rigid")
    t0 = time.time()
    info, tr = vm.simulate_rigid(p, t_max=6e-3)
    dt = time.time() - t0
    vr = tr["v_rel"]
    tt = tr["tt"]
    idx = None
    for j in range(1, len(tt)):
        if tt[j] > 5e-5 and (vr[j] <= 0.0 or abs(vr[j]) < 1e-3):
            idx = j
            break
    print("th=%4.1f | t_end=%.4f touch=%s rel_ev=%d info_i=%d/%d my_i=%s t_stop=%.4f "
          "Nmax=%.3f Nmin=%.3f vr_min=%.5f vr_max=%.4f max|vr|=%.3f wall=%.2fs"
          % (th, info["t_end_ms"], info["touch_end"], info["release_events"],
             info["i_stop"], len(tt) - 1, str(idx), info["t_stop_ms"],
             info["N_max"], info["N_min"], info["v_rel_min"], info["v_rel_max"],
             np.abs(vr).max(), dt))
