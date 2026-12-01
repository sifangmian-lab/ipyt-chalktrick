"""Draw the nominal v3 chalk free-body diagram at the board-speed step."""
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Arc, Polygon, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
from v3_single_mark import Benchmark, Parameters


def main():
    model = Benchmark(Parameters())
    p = model.p
    state = model.initial
    normal, resistance, *_ = model.sample_contact(state, p.board_speed_m_s)
    support_force = model.spring_preload
    net, torque, _ = model.loads(state, p.board_speed_m_s)
    np.testing.assert_allclose(net, 0, atol=1e-11)
    np.testing.assert_allclose(torque, 0, atol=1e-12)

    installed = set(font_manager.get_font_names())
    chinese = next(name for name in ("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC")
                   if name in installed)
    regular = font_manager.FontProperties(family=chinese)
    bold = font_manager.FontProperties(family=chinese, weight="bold")
    plt.rcParams.update({"mathtext.fontset": "dejavusans", "svg.fonttype": "path"})
    fig = plt.figure(figsize=(14.4, 8.1), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], aspect="equal", xlim=(0, 16), ylim=(0, 9))
    ax.axis("off")
    ink, grey = "#192f3b", "#516673"
    spring, contact, gravity = "#176b91", "#ae4c22", "#5d547d"

    def label(x, y, value, size=13, color=ink, heavy=False, **kw):
        return ax.text(x, y, value, fontsize=size, color=color, va="center",
                       fontproperties=bold if heavy else regular, **kw)

    def arrow(start, end, color, width=2.6, head=17):
        ax.annotate("", xy=end, xytext=start, zorder=5,
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=width,
                                    mutation_scale=head, shrinkA=0, shrinkB=0))

    def line(start, end, color, **kw):
        ax.plot(*zip(start, end), color=color, **kw)

    label(.62, 8.39, "粉笔虚线 v3 受力分析", 27, heavy=True)
    label(.64, 7.86, "名义单痕基准　/　板面刚开始向左运动的瞬间", 14, grey)
    line((.64, 7.53), (15.36, 7.53), ink, lw=1)
    line((7.63, .90), (7.63, 7.26), "#d0dadd", lw=.9)

    # Keep the nominal tilt and both arm lengths. Suppress the tiny penetration
    # in the drawing so the contact-force tails meet the indicated surface.
    tip = np.array([4.82, 1.77])
    angle = state[2]
    direction = np.array([np.sin(angle), -np.cos(angle)])
    side = np.array([np.cos(angle), np.sin(angle)])
    scale = 5.26 / p.length_m
    centre = tip - scale * model.arm * direction
    support = centre - scale * model.support_arm * direction
    sx, sy = support
    cx, cy = centre
    tx, ty = tip
    ax.add_patch(Rectangle((.75, ty - .22), 6.38, .22, facecolor="#d9e1e3",
                           edgecolor="none", hatch="///"))
    line((.75, ty), (7.13, ty), grey, lw=1.3)
    hull = [support-.15*side, support+.15*side, tip-.33*direction+.15*side,
            tip, tip-.33*direction-.15*side]
    ax.add_patch(Polygon(hull, closed=True, fc="#dce6e9", ec="#657d86", lw=1.4))
    line(support, tip, "#9cabb0", lw=.8, ls="--")

    arrow(support, (sx+1.61, sy), spring)
    arrow(support, (sx, sy-1.18), spring)
    label(sx+1.72, sy, r"$S_x$", 15, spring)
    label(sx-.16, sy-1.22, r"$S_y$", 15, spring, ha="right")
    line((sx, sy-1.23), (sx, sy-2.44), "#84959b", lw=.9, ls=(0, (3, 3)))
    ax.add_patch(Arc(support, 3.24, 3.24, theta1=270,
                     theta2=270+p.angle_deg, color=grey, lw=1.25))
    label(sx+.29, sy-1.94, r"$\theta$", 14, grey)

    arrow(centre, (cx, cy-1.04), gravity)
    label(cx-.14, cy-.94, r"$mg$", 15, gravity, ha="right")
    arrow(tip, (tx, ty+1.54), contact)
    arrow(tip, (tx-1.69, ty), contact)
    label(tx+.11, ty+1.48, r"$N$", 15, contact)
    label(tx-1.56, ty+.23, r"$-R$", 15, contact)
    for point, name, offset in [(support, "H", (-.43,.20)),
                                (centre, "C", (.24,.13)), (tip, "T", (.17,.16))]:
        ax.scatter(*point, s=24, color=ink, zorder=6)
        label(*(point+offset), name, 15, heavy=True)

    arrow((1.05, 4.29), (1.91, 4.29), grey, 1.2, 11)
    arrow((1.05, 4.29), (1.05, 5.15), grey, 1.2, 11)
    label(2.02, 4.29, r"$x$", 13, grey)
    label(1.05, 5.31, r"$y$", 13, grey, ha="center")
    arrow((3.16, 1.15), (1.78, 1.15), grey, 1.4, 13)
    label(3.38, 1.15, rf"板速 $U = {p.board_speed_m_s:.2f}$ m/s", 13, grey)

    label(8.05, 6.92, "三个作用点", 18, heavy=True)
    for y, title, values, color in [
        (6.36, "H　双弹簧连接点", rf"$S_x = +{support_force[0]:.3f}$ N　　$S_y = {support_force[1]:.3f}$ N", spring),
        (5.19, "C　粉笔质心", rf"$mg = {model.weight:.4f}$ N，竖直向下", gravity),
        (4.02, "T　板面接触点", rf"摩擦力 $-R = -{resistance:.3f}$ N　　法向力 $N = +{normal:.3f}$ N", contact),
    ]:
        label(8.06, y, title, 15, color, heavy=True)
        label(8.06, y-.45, values, 14)
    line((8.05, 3.09), (15.36, 3.09), "#d0dadd", lw=.9)
    label(8.05, 2.70, "平动与绕 C 的转动", 17, heavy=True)
    label(8.06, 2.14, r"$m\ddot{x}_C = S_x-R$      $m\ddot{y}_C = S_y+N-mg$", 14)
    label(8.06, 1.60, r"$I_C\ddot{\theta} = a(N\sin\theta-R\cos\theta)-b(S_x\cos\theta+S_y\sin\theta)$", 12.7)
    label(8.06, 1.08, r"$a=CT$，$b=CH$，逆时针力矩为正。", 12.5, grey)
    line((.64, .72), (15.36, .72), "#d0dadd", lw=.85)
    label(.65, .38, r"$\theta_0 = 20^\circ$，$a=b=40$ mm。箭长仅示方向，尖端微小压入量已省略。", 11.6, grey)

    base = ROOT / "figures/结果图/v3_粉笔受力分析_2026-12-01"
    fig.savefig(base.with_suffix(".png"), dpi=180)
    fig.savefig(base.with_suffix(".svg"))
    plt.close(fig)


if __name__ == "__main__":
    main()
