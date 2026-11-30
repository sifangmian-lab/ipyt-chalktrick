# -*- coding: utf-8 -*-
"""Item-2 robustness: is the 'contact separation before stop' sensitive to
penalty contact damping cn / stiffness kn?  (claim is stated at kn=2e6, cn=1)"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
REPO = str(Path(__file__).resolve().parents[3] / "code")
sys.path.insert(0, REPO)
import numpy as np  # noqa: E402
import v2_model as vm  # noqa: E402

RATIO = vm.DEFAULT["mu_s"] / vm.DEFAULT["mu_k"]


def P(**over):
    p = dict(vm.DEFAULT)
    p.update(over)
    return p


def run(th, ms, **over):
    p = P(mu_s=ms, mu_k=ms / RATIO, theta0_deg=th, **over)
    kw = {}
    if "kn" in over:
        kw["max_step"] = max(1e-5, 4.0 / np.sqrt(over["kn"] / vm.M))
    info, tr = vm.simulate(p, t_max=6e-3, **kw)
    vr, tt = tr["v_rel"], tr["tt"]
    istop = None
    for i in range(1, len(tt)):
        if tt[i] > 5e-5 and (vr[i] <= 0.0 or abs(vr[i]) < 1e-3):
            istop = i
            break
    N = tr["N"]
    ilim = len(tt) - 1 if istop is None else istop
    return dict(t_end=info["t_end_ms"], touch=info["touch_end"],
                t_stop=None if istop is None else float(tt[istop] * 1e3),
                Nmax=float(N[:ilim + 1].max()),
                Nrel=float(N[:ilim + 1].std() / max(N[:ilim + 1].mean(), 1e-12)),
                vrmin=float(vr[:ilim + 1].min()))


loss_cases = [(20.0, 0.40), (25.0, 0.40), (25.0, 0.62),
              (30.0, 0.40), (30.0, 0.62), (30.0, 0.90)]
print("loss cases at kn=2e6,cn=1 -> vary cn,kn; max_step=4*sqrt(M/kn) scaled")
variants = [("base kn=2e6 cn=1", dict(kn=2.0e6, cn=1.0)),
            ("cn=10", dict(kn=2.0e6, cn=10.0)),
            ("cn=100", dict(kn=2.0e6, cn=100.0)),
            ("kn=2e5 cn=1", dict(kn=2.0e5, cn=1.0)),
            ("kn=2e7 cn=1", dict(kn=2.0e7, cn=1.0))]
for th, ms in loss_cases:
    print("th=%4.1f mu_s=%.2f" % (th, ms))
    for tag, over in variants:
        try:
            r = run(th, ms, **over)
            print("   %-18s t_end=%8.4f touch=%s t_stop=%8s Nmax=%7.3f "
                  "Nrel=%6.3f vr_min=%8.4f"
                  % (tag, r["t_end"], r["touch"],
                     ("%.4f" % r["t_stop"]) if r["t_stop"] else "None",
                     r["Nmax"], r["Nrel"], r["vrmin"]))
        except Exception as e:  # noqa: BLE001
            print("   %-18s EXCEPTION %s" % (tag, e))
