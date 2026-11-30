# -*- coding: utf-8 -*-
"""Quick probe: runtime + which mu convention reproduces the item-1 claim.

Conventions probed:
  A_literal : only mu_s is overridden, mu_k stays at DEFAULT 0.51
  B_ratio   : mu_k = mu_s / 1.2157  (DEFAULT 0.62/0.51 ratio)
  C_equal   : mu_k = mu_s
"""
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


def first_stop(tt, vr, tol=1e-3, t_ignore=5e-5):
    for j in range(1, len(tt)):
        if tt[j] > t_ignore and (vr[j] <= 0.0 or abs(vr[j]) < tol):
            return j
    return None


print("M=%.6f kg  I_C=%.3e" % (vm.M, vm.I_C))
cases = []
for label, ms, mk in [
    ("A", 0.19, 0.51), ("A", 0.22, 0.51),
    ("B", 0.19, 0.19 / 1.2157), ("B", 0.22, 0.22 / 1.2157),
    ("C", 0.19, 0.19), ("C", 0.22, 0.22),
]:
    cases.append((label, ms, mk))

for label, ms, mk in cases:
    p = P(mu_s=ms, mu_k=mk, kn=2.0e4, theta0_deg=20.0)
    t0 = time.time()
    info, tr = vm.simulate(p, t_max=12e-3)
    dt = time.time() - t0
    vr = tr["v_rel"]
    tt = tr["tt"]
    idx = first_stop(tt, vr)
    print("%s mu_s=%.2f mu_k=%.4f | t_end=%.3f touch_end=%s info_i=%d/%d "
          "info_t_stop=%.4f my_i=%s vr_min=%.5f vr_end=%.5f xi_end=%.3f "
          "vr@1ms=%.4f vr@12ms=%.6f wall=%.2fs"
          % (label, ms, mk, info["t_end_ms"], info["touch_end"], info["i_stop"],
             len(tt) - 1, info["t_stop_ms"], str(idx), vr.min(), vr[-1],
             info["xi_end_mm"],
             np.interp(1e-3, tt, vr), vr[-1], dt))
