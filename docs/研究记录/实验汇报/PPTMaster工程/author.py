from __future__ import annotations

import html
import json
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

PROJECT = Path(__file__).resolve().parent
REPO = PROJECT.parents[2] / 'ipyt-chalktrick'
SVG = PROJECT / 'svg_output'
INK = '#132C32'
MUTED = '#40585A'
TEAL = '#006C61'
LINE = '#C9D8D3'
PAPER = '#FFFFFF'
DARK = '#102C31'
LIGHT = '#BCEDE0'
PALE = '#E8F4EF'
FONT = 'Microsoft YaHei'

FIGURES = {
    'stroke_profiles': 'experiments/E6_20261113_profiles/stroke_profiles.png',
    'endpoint_comparison': 'experiments/E6_20261113_profiles/endpoint_comparison.png',
    'audio_marks': 'experiments/E5E6_20261029_audio_marks/comparison.png',
    'e1_lugre': 'simulations/E1_LuGre_2026-11-12/E1_LuGre.png',
    's7_constitutive': 'simulations/S7_v2本构对比/S7_v2本构对比.png',
    's8_forward': 'simulations/S8_有限足迹观测模型/forward_comparison.png',
    'v1_kc': 'simulations/V1_kc_epsilon_intensity_2026-11-03/overview_kc.png',
    's6b_contact': 'simulations/S6b_v2角度摩擦平面/S6b_角度摩擦相图.png',
}


class Slide:
    def __init__(self, n, slug, title, role, section='', subtitle='', source='', dark=False):
        self.n, self.slug, self.title, self.role = n, slug, title, role
        self.source = source
        self.dark = dark
        self.items = []
        self.formulas = []
        self.figures = []
        self.note = ''
        self.items.append(f'<rect id="page-background" x="0" y="0" width="1280" height="720" fill="{DARK if dark else PAPER}" data-pptx-role="background"/>')
        if section:
            with self.group('heading', 60, 18, 1160, 138):
                self.text(64, 43, section, 18, LIGHT if dark else TEAL, bold=True)
                self.text(64, 105, title, 45, PAPER if dark else INK, bold=True)
                if subtitle:
                    self.text(66, 148, subtitle, 22, LIGHT if dark else MUTED)

    @contextmanager
    def group(self, name, x, y, w, h):
        self.items.append(f'<g id="{name}" data-pptx-bounds="{x} {y} {w} {h}">')
        yield
        self.items.append('</g>')

    def text(self, x, y, value, size=25, color=INK, *, bold=False, anchor='start'):
        weight = ' font-weight="700"' if bold else ''
        align = '' if anchor == 'start' else f' text-anchor="{anchor}"'
        self.items.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}"{weight}{align}>{html.escape(value)}</text>')

    def lines(self, x, y, values, *, size=24, step=34, color=INK, bold=False):
        first, *continuation = values
        weight = ' font-weight="700"' if bold else ''
        runs = ''.join(f'<tspan x="{x}" dy="{step}">{html.escape(value)}</tspan>' for value in continuation)
        self.items.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}"{weight}>{html.escape(first)}{runs}</text>')

    def line(self, x1, y1, x2, y2, color=LINE, width=1):
        self.items.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>')

    def rect(self, x, y, w, h, fill):
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>')

    def image(self, key, x, y, w, h):
        path = PROJECT / 'images' / f'{key}.png'
        with Image.open(path) as source:
            sw, sh = source.size
        scale = min(w / sw, h / sh)
        iw, ih = round(sw * scale, 3), round(sh * scale, 3)
        ix, iy = round(x + (w - iw) / 2, 3), round(y + (h - ih) / 2, 3)
        with self.group(f'figure-{key}', x, y, w, h):
            self.items.append(f'<image x="{ix}" y="{iy}" width="{iw}" height="{ih}" preserveAspectRatio="xMidYMid meet" href="../images/{key}.png"/>')
        self.figures.append(key)

    def formula(self, name, x, y, w, h, latex, preview, size=31):
        meta = json.dumps({'latex': latex, 'display': 'block', 'font_size': size, 'color': INK, 'align': 'center'}, ensure_ascii=False)
        attrs = f'data-pptx-x="{x}" data-pptx-y="{y}" data-pptx-width="{w}" data-pptx-height="{h}" data-pptx-bounds="{x} {y} {w} {h}"'
        self.items.append(f'<g id="{name}" data-pptx-replace-with="formula" {attrs}>')
        self.items.append(f'<metadata type="application/json"><![CDATA[{meta}]]></metadata>')
        self.text(x + w / 2, y + (h + size * 0.65) / 2, preview, size, anchor='middle')
        self.items.append('</g>')
        self.formulas.append(latex)

    def footer(self):
        color = LIGHT if self.dark else MUTED
        with self.group('footer', 60, 669, 1160, 38):
            self.line(64, 674, 1216, 674, '#39615C' if self.dark else LINE)
            self.text(64, 699, self.source, 15, color)
            self.text(1216, 699, f'{self.n:02d} / 16', 15, color, anchor='end')

    @property
    def stem(self):
        return f'{self.n:02d}_{self.slug}'

    def save(self):
        self.footer()
        root = f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720" lang="zh-CN" font-family="{FONT}" data-pptx-page-role="{self.role}">'
        (SVG / f'{self.stem}.svg').write_text('\n'.join([root, *self.items, '</svg>', '']), encoding='utf-8')


def metric(slide, name, x, y, w, value, label, detail=()):
    with slide.group(name, x, y - 18, w, 123 if detail else 92):
        slide.text(x + 1, y + 27, value, 37, TEAL, bold=True)
        slide.text(x + 1, y + 60, label, 23, INK, bold=True)
        if detail:
            slide.lines(x + 1, y + 89, detail, size=20, step=28, color=MUTED)


def note_block(slide, name, x, y, w, title, values, *, dark=False):
    with slide.group(name, x, y - 27, w, 68 + 34 * len(values)):
        slide.text(x + 1, y, title, 26, LIGHT if dark else TEAL, bold=True)
        slide.lines(x + 1, y + 43, values, size=23, step=33, color=PAPER if dark else INK)


def callout(slide, name, y, lines, *, fill=PALE):
    with slide.group(name, 64, y, 1152, 34 + 31 * len(lines)):
        slide.rect(64, y, 1152, 25 + 31 * len(lines), fill)
        slide.rect(64, y, 5, 25 + 31 * len(lines), TEAL)
        slide.lines(84, y + 34, lines, size=23, step=31, color=INK)


def make_lock(slides):
    lock = f'''<!-- ppt-master-schema: spec-lock/v1 -->
# Execution Lock

## canvas
- viewBox: 0 0 1280 720
- format: PPT 16:9

## communication
- primary_language: zh-CN
- audience: 粉笔虚线项目组与物理实验汇报听众
- objective: 解释目前实测及仿真的量，并给出从独立标定到留出预测的研究路径。
- core_message: 先闭合单痕强度预测，再以同试次同步数据检验虚线周期。
- consumption_mode: presentation

## mode
- mode: briefing

## visual_style
- visual_style: custom
- visual_style_behavior: 原始证据图占据主要视野，正文保持白底，深色用于封面和研究路线收束。

## colors
- primary: {INK}
- secondary_text: {MUTED}
- accent: {TEAL}
- divider: {LINE}
- background: {PAPER}

## typography
- font_family: {FONT}
- title_family: {FONT}
- body_family: {FONT}
- title: 45
- body: 24
- subtitle: 22
- section: 18
- caption: 20
- footer: 15
- emphasis: 37
- module_heading: 29
- equation: 33
- display: 68

## icons
- library: none
- inventory: none

## images
'''
    lock += ''.join(f'- {key}: images/{key}.png | source=user | crop=no-crop\n' for key in FIGURES)
    lock += '\n## page_rhythm\n'
    lock += ''.join(f'- P{s.n:02d}: {"anchor" if s.n in (1, 2, 14) else "breathing" if s.n in (5, 6) else "dense"}\n' for s in slides)
    lock += '''
## pptx_structure
- mode: flat

## forbidden
- `mask`, `<style>`, `class`, external CSS, `<foreignObject>`, `textPath`, `@font-face`, `<animate*>`, `<set>`, `<script>` / event attributes, `<iframe>`
- HTML named entities in text; write typography as raw Unicode and escape XML reserved characters
'''
    (PROJECT / 'spec_lock.md').write_text(lock, encoding='utf-8')


def stage_assets():
    for key, relative in FIGURES.items():
        shutil.copyfile(REPO / relative, PROJECT / 'images' / f'{key}.png')


def build_slides():
    deck = []

    def page(*args, **kwargs):
        slide = Slide(len(deck) + 1, *args, **kwargs)
        deck.append(slide)
        return slide

    s = page('cover', '粉笔虚线如何形成', 'cover', source='粉笔虚线项目组  /  实验与建模进展', dark=True)
    with s.group('cover-title', 70, 122, 1140, 390):
        s.text(77, 187, '阶段汇报  /  2026 年 11 月 16 日', 23, LIGHT, bold=True)
        s.line(79, 217, 231, 217, LIGHT, 3)
        s.text(76, 333, s.title, 75, PAPER, bold=True)
        s.text(80, 413, '单痕的强度、痕端与虚线的重复节奏', 31, LIGHT)
    s.note = '连续划动为何形成一段段短痕？本次把这个问题落实为可量化的单痕强度和痕端，并明确从单痕走到重复周期需要补齐的同步证据。实验数据截至 11 月 13 日。'

    s = page('research_path', '单痕强度的正向预测链', 'content', '研究问题', '给定速度、夹持与载荷，能否预测笔痕的亮度曲线和结束位置？', '研究计划  /  2026-11-05 修订')
    steps = [
        ('接触动力学', ('板速、夹持与载荷', '决定力和相对滑移'), 'E1–E3  摩擦与柔度'),
        ('粉末转移', ('用力与滑移估算', '每秒留在板上的粉末'), 'E2 / E6-B  判别 M1、M2'),
        ('足迹与成像', ('将沉积投影为', '照片上的亮度剖面'), 'E6 / S8  几何与光学'),
        ('同步验证', ('预报峰位、痕长', '以及结束位置'), 'E4 / E5  力、运动、照片'),
    ]
    for i, (title, lines, task) in enumerate(steps):
        x = 64 + i * 296
        with s.group(f'prediction-step-{i+1}', x, 250, 264, 222):
            s.line(x, 268, x + 247, 268, TEAL, 2)
            s.text(x, 318, title, 29, INK, bold=True)
            s.lines(x, 364, lines, size=23)
            s.text(x, 457, task, 18, TEAL)
        if i < 3:
            with s.group(f'link-{i+1}', x + 265, 250, 30, 42):
                s.text(x + 270, 277, '→', 24, TEAL)
    callout(s, 'period-question', 564, ['完成单痕留出检验后，继续模拟加载、再滑移与接触变化，预测整条虚线的点距和空白。'])
    s.note = '研究先完成单痕的动力学、沉积和成像闭合，再研究接触状态如何跨周期演化。E4/E5 同步测量对照光学痕端、停滑、离面三种时刻。E7/E8 的参数反演和跨材料推广在正向验证之后。来源：docs/研究记录/研究计划_2026-11-05.md。'

    s = page('e6_profiles', '三条笔画的相邻峰距约为 4.6–5.3 mm', 'content', '实验  /  E6 图像处理', '同三条笔画拍摄三档曝光，按统一尺标近似换算。', '程序原图  /  analyze_e6_pretest.py · stroke_profiles.png')
    s.image('stroke_profiles', 381, 165, 829, 492)
    with s.group('observed-count', 64, 180, 299, 105):
        s.text(64, 232, '59 → 50', 48, TEAL, bold=True)
        s.text(65, 273, '候选峰 → 跨曝光可比短痕', 21, INK)
    with s.group('stroke-median-values', 64, 321, 290, 235):
        for x, title in [(65, '笔画'), (147, '峰距'), (247, '痕长')]:
            s.text(x, 344, title, 21, MUTED, bold=True)
        for index, row in enumerate([('1', '4.56', '1.70'), ('2', '4.63', '1.89'), ('3', '5.32', '2.14')]):
            y = 389 + 49 * index
            s.line(64, y - 29, 336, y - 29)
            for x, value in zip((67, 147, 247), row):
                s.text(x, y, value, 25, INK)
        s.text(65, 538, '中位数，单位 mm', 19, MUTED)
    with s.group('e6-unit-context', 64, 574, 298, 77):
        s.lines(65, 600, ('痕长采用正常档 30% 阈值。', '独立笔画数为 3 条。'), size=19, step=27, color=MUTED)
    s.note = '从原图配准、旋转和取样后，在正常档用峰距及显著度判据检出 59 个峰，排除边缘及匹配不稳的候选后保留 50 个。峰距以正常档全部相邻候选峰计算，痕长以保留候选的 30% 阈值起止计算。97 个尺刻度拟合得 14.479 px/mm，依赖尺面与板面近似共面。三条笔画并无载荷、速度、角度时序。数据：experiments/E6_20261113_profiles/{candidates.csv,mark_metrics.csv,summary.json}。'

    s = page('e6_endpoint', '痕端位置对阈值和基线更敏感', 'content', '实验  /  E6 图像处理', '从强度峰值向书写方向寻找首次越过阈值的位置。', '程序原图  /  analyze_e6_pretest.py · endpoint_comparison.png')
    s.image('endpoint_comparison', 374, 181, 839, 471)
    metric(s, 'exposure-shift', 64, 208, 289, '0.42 px', '三档曝光最大差', ('固定 30% 阈值，50 痕',))
    metric(s, 'threshold-shift', 64, 337, 289, '2.43 px', '阈值从 20% 调至 40%', ('固定正常曝光，50 痕',))
    metric(s, 'baseline-shift', 64, 466, 289, '4.24 px', '省去滚动基线扣除', ('正常曝光，30% 阈值，47 痕',))
    with s.group('endpoint-statistic', 64, 604, 298, 47):
        s.text(65, 631, '以上均为位置变化的中位数。', 19, MUTED)
    s.note = '固定阈值的三档曝光最大差有 44/50 小于等于 1 px，最大差为 3.47 px。基线敏感性使用相同窗口，另 3 痕因峰位偏离超过 10 px 排除。经背景扣除的 JPEG 编码灰度用于相对光学剖面。当前痕端位置取决于判据，需同试次力和运动判定停滑、离面或低于检测限。数据：experiments/E6_20261113_profiles/{README.md,summary.json,mark_metrics.csv}。'

    s = page('audio', '两次手绘的声峰间隔相差约两倍', 'content', '实验  /  E5–E6 声音与笔痕', '整条笔画与录音已配对。逐个声峰与短痕仍待同步对齐。', '程序原图  /  analyze_audio_marks.py · comparison.png')
    s.image('audio_marks', 348, 172, 866, 472)
    metric(s, 'audio-29', 64, 225, 274, '19.75 ms', '29 号  /  约 51 Hz', ('代表时段 0.60–1.08 s',))
    metric(s, 'audio-30', 64, 367, 274, '9.75 ms', '30 号  /  约 103 Hz', ('代表时段 0.73–0.92 s',))
    with s.group('audio-caveat', 64, 508, 272, 101):
        s.lines(65, 536, ('声峰间隔取中位数。', '照片空间坐标为像素。', '两组速度与载荷无实测。'), size=20, color=MUTED, step=29)
    s.note = '这两组是 10 月 29 日的手绘探索材料，独立于 11 月 13 日 E6 的三条笔画。29 号配图 1，30 号配图 2。人工挑选的脉冲清晰窗口提供候选时间尺度，未控制速度、压力和角度。照片无尺标，像素趋势仅在同一张图内比较。数据：experiments/E5E6_20261029_audio_marks/{README.md,summary.json}。'

    s = page('e1_static', '斜面初测将静摩擦系数夹逼在约 0.686', 'content', '实验  /  E1 静摩擦', '同一粉笔–板面条件下，用不滑与起滑的高度读数夹逼阈值。', '原始记录  /  E1_斜面静摩擦原始数据_2026-10-29.md')
    note_block(s, 'height-inputs', 65, 227, 337, '斜面几何', ('板长 60.0 cm', '下界最大值 33.9 cm', '上界最小值 34.0 cm'))
    with s.group('coefficient-result', 562, 207, 633, 124):
        s.text(563, 253, '0.68477–0.68775', 51, TEAL, bold=True)
        s.text(565, 305, '静摩擦系数的换算区间', 26, INK)
    s.formula('incline-equations', 432, 357, 760, 106, r'\theta_c=\arcsin\!\left(\frac{h}{L}\right),\qquad \mu_s=\tan\theta_c=\frac{h}{\sqrt{L^2-h^2}}', 'θc = arcsin(h/L)， μs = tan θc = h/√(L²−h²)', 32)
    callout(s, 'e1-condition', 533, ['该区间来自所报界限，成立条件是这些读数夹逼同一个临界点。', '测高、板长与重复放置的不确定度仍待评估。'])
    s.note = '原始上界高度为 37.4、35.5、35.0、34.5、34.0 cm，下界为 33.6、33.8、33.9 cm。两组读数不逐次配对。按 h 为竖直高差、L 为斜边换算。区间中点约 0.6863，不能当作重复测量均值或置信区间。应用到划线工况前要验证样品、板面、接触方式和载荷的可比性。'

    s = page('e1_lugre', '首停跨度对动摩擦参数更敏感', 'content', '仿真  /  E1 输入 v2 LuGre', '在板速 10 mm/s 的算例中，改变摩擦参数并比较首次相对滑移跨度。', '程序原图  /  e1_lugre.py · E1_LuGre.png')
    s.image('e1_lugre', 424, 177, 789, 480)
    metric(s, 'e1-replacement', 64, 214, 346, '0.495 → 0.378 μm', '旧设定 → E1 中点', ('E1 上下界内 0.376–0.380 μm',))
    metric(s, 'mu-k-sensitivity', 64, 345, 346, '0.218–0.810 μm', '扫描动摩擦系数', ('取 0.40 和 0.60',))
    metric(s, 'v-s-sensitivity', 64, 476, 346, '0.193–0.745 μm', '扫描特征速度', ('取 5 和 20 mm/s',))
    s.note = '基线预载 4 N，初始角 20°（相对向下法线），采用干摩擦 LuGre 与软罚接触。7 档板速、8 组摩擦设置共 56 个工况均先发生相对滑速过零。左上主图比较首停跨度，其他子图提供时间和归一化沉积代理。0.378 μm 是单次相对位移，毫米级相邻峰距是照片上的相邻事件尺度。数据：simulations/E1_LuGre_2026-11-12/{结果说明.md,cases.csv,verification.json}。'

    s = page('s7_friction', '相近的法向力可对应不同的末端形状', 'content', '仿真  /  S7 本构对照', '三种摩擦律的法向力均约为 4 N，末端代理强度的变化不同。', '程序原图  /  仿真S7_v2本构对比.py · S7_v2本构对比.png')
    s.image('s7_constitutive', 66, 173, 848, 488)
    with s.group('s7-ratios', 930, 189, 274, 373):
        s.text(931, 219, '末端 / 平台代理强度', 21, INK, bold=True)
        for i, (v, name) in enumerate([('1.002', '干摩擦 LuGre'), ('0.646', '含黏性 LuGre'), ('0.932', 'tanh 平滑对照')]):
            y = 271 + i * 95
            s.line(931, y - 30, 1204, y - 30)
            s.text(932, y + 14, v, 36, TEAL, bold=True)
            s.text(932, y + 48, name, 22, INK)
    with s.group('s7-sim-scope', 932, 576, 273, 71):
        s.lines(932, 605, ('含黏性项的末段下降更强。', '黏性参数仍待独立标定。'), size=19, step=26, color=MUTED)
    s.note = 'S7 使用 0.5 m/s 板速及相同几何、柔度。I_c/I_p 用已有摩擦功率代理的空间强度。干摩擦 LuGre 近似平台末端，含黏性项 LuGre 回落明显。tanh 分支的速度过零只用于数值对照。此图比较代理曲线，并未按照片灰度标定。数据：simulations/S7_v2本构对比/结果说明.md。'

    s = page('lugre', 'LuGre 动力学给出接触力和相对滑移', 'content', '模型  /  动力学', '用接触内态描述预滑移，以 E1–E3 的独立测量约束参数。', '模型依据  /  v2_model.py · 2026-11-05 研究计划 §2.1')
    note_block(s, 'state-explanation', 65, 222, 370, '接触内态', ('z 表示等效弹性变形。', '相对滑速决定内态演化。'))
    note_block(s, 'force-explanation', 65, 370, 370, '速度相关的摩擦力标度', ('滑速增加时，稳态系数', '由静摩擦值向动摩擦值过渡。'))
    s.formula('lugre-state', 448, 183, 750, 79, r'\dot{z}=v_{\mathrm{rel}}-\frac{\sigma_0\lvert v_{\mathrm{rel}}\rvert}{G(v_{\mathrm{rel}},N)}z', 'ż = vᵣₑₗ − σ₀ |vᵣₑₗ| z / G(vᵣₑₗ, N)', 33)
    s.formula('lugre-force', 448, 267, 750, 73, r'F_r=\sigma_0z+\sigma_1\dot{z}+\sigma_2v_{\mathrm{rel}}', 'Fᵣ = σ₀z + σ₁ż + σ₂vᵣₑₗ', 33)
    s.formula('lugre-scale', 448, 383, 750, 90, r'G(v,N)=N\left[\mu_k+(\mu_s-\mu_k)e^{-(v/v_s)^2}\right]', 'G(v, N) = N[μₖ + (μₛ − μₖ) exp(−(v/vₛ)²)]', 32)
    callout(s, 'lugre-contact-limit', 546, ['这些关系用于接触状态。离面和再接触由接触条件处理。'])
    s.note = 'N 是法向力，v_rel 是接触点相对板面的滑速，F_r 是阻力的有符号表达式，运动方程中的方向按代码约定处理。G 与 F_r 的单位均为 N。开离时不在 G=0 处使用分式。E1 为静摩擦约束，E2 扫速和速度阶跃约束动摩擦与瞬态参数，E3 独立标定结构柔度和接触刚度。'

    s = page('deposition', '两种粉末转移假设可以用扫速区分', 'content', '模型  /  粉末转移与观测', '在载荷相同且稳态摩擦系数可测的条件下，比较单位长度沉积量。', '模型依据  /  2026-11-05 研究计划 §2.2–2.3')
    with s.group('m1-label', 65, 181, 550, 62):
        s.text(66, 220, 'M1  载荷 × 滑移速率', 27, TEAL, bold=True)
    with s.group('m2-label', 651, 181, 550, 62):
        s.text(652, 220, 'M2  不可逆摩擦耗散', 27, TEAL, bold=True)
    s.formula('m1-equation', 65, 246, 550, 77, r'q_m=\kappa N\lvert v_{\mathrm{rel}}\rvert', 'qₘ = κ N |vᵣₑₗ|', 34)
    s.formula('m2-equation', 651, 246, 550, 77, r'q_m=\beta P_{\mathrm{diss}}', 'qₘ = β P diss', 34)
    with s.group('m1-steady', 65, 334, 550, 67):
        s.text(66, 369, '稳态单位长度沉积量随载荷变化。', 22, INK)
    with s.group('m2-steady', 651, 334, 550, 67):
        s.text(652, 369, '稳态单位长度沉积量还随摩擦系数变化。', 22, INK)
    with s.group('observation-label', 64, 413, 1151, 57):
        s.line(65, 420, 1214, 420)
        s.text(66, 459, '沉积经足迹和相机映射为亮度', 24, TEAL, bold=True)
    s.formula('observation-equation', 65, 477, 1150, 84, r'\Sigma(\mathbf r)=\int q_m(t)K\bigl(\mathbf r-\mathbf r_c(t)\bigr)\,\mathrm{d}t,\qquad B_{\mathrm{pred}}=C[H*R(\Sigma)]', 'Σ(r) = ∫ qₘ(t) K(r − r꜀(t)) dt，   Bpred = C[H ∗ R(Σ)]', 31)
    with s.group('observation-legend', 65, 575, 1145, 73):
        s.text(66, 611, 'K 为有效足迹，R 为表面光学响应，H 为光学模糊，C 为相机响应。', 23, MUTED)
    s.note = 'q_m 的单位是 kg/s，κ 和 β 为待标定转移系数。M2 在当前干摩擦分支可从摩擦输入功率扣掉内态储能变化，不能把功率幅值直接称为真实耗散。K 面积分归一，图示公式省略其对载荷、角度、磨损状态的依赖。最后对预测图像按与实测相同的口径提取剖面，以保留可比性。'

    s = page('s8_footprint', '有限足迹改变模拟亮度剖面', 'content', '仿真  /  S8 观测对照', '固定沉积源，比较点足迹和有限倾斜足迹。', '程序原图  /  demo_observation_model.py · forward_comparison.png')
    s.image('s8_forward', 70, 171, 838, 485)
    with s.group('s8-summary', 917, 203, 282, 326):
        s.text(919, 231, '归一化均方根误差', 22, INK, bold=True)
        s.text(919, 263, '点足迹 → 有限倾斜足迹', 19, MUTED)
        s.line(918, 284, 1203, 284)
        s.text(919, 318, '候选 44', 22, INK)
        s.text(919, 368, '0.211 → 0.107', 35, TEAL, bold=True)
        s.line(918, 399, 1203, 399)
        s.text(919, 433, '候选 51', 22, INK)
        s.text(919, 483, '0.302 → 0.178', 35, TEAL, bold=True)
    with s.group('s8-caveat', 919, 556, 280, 96):
        s.lines(919, 583, ('足迹几何参考候选 44。', '足迹和相机响应仍需', '独立标定。'), size=20, step=27, color=MUTED)
    s.note = '图上给出沉积输入、有限足迹、二维前向图像及两条光学剖面。数值采用 4 px 弹簧—滑块源和同一比较窗口，匹配时调整正亮度增益及横向位置。两例支持几何会改变剖面，不能用于决定唯一摩擦律或沉积律。数据：simulations/S8_有限足迹观测模型/{comparison_scores.csv,summary.json}。'

    s = page('e2_design', '一次稳态扫速同时标定摩擦并检验沉积', 'content', '下一步  /  E2 扫速与 E6-B 沉积', '固定粉笔、板面、角度与载荷，测切向力、法向力和笔痕。', '试验设计  /  e2_speed_design.py · e2_steady_ratios.csv')
    with s.group('sweep-design', 65, 186, 1150, 120):
        s.text(66, 238, '5     10     20     50', 51, TEAL, bold=True)
        s.text(516, 237, 'mm/s  ·  每档独立重复 3 次', 25, INK)
        s.text(67, 286, '必要时补 100、200 mm/s，检验高速摩擦平台。', 22, MUTED)
    with s.group('ratio-heading', 65, 323, 1145, 62):
        s.line(65, 328, 1214, 328)
        s.text(66, 368, '单位长度沉积量之比（5 mm/s ÷ 50 mm/s）', 27, INK, bold=True)
    s.formula('m1-ratio', 64, 402, 421, 79, r'R_{\mathrm{M1}}=1.00', 'R M1 = 1.00', 35)
    s.formula('m2-ratio', 512, 402, 690, 79, r'R_{\mathrm{M2}}=\frac{\mu_{\mathrm{ss}}(5)}{\mu_{\mathrm{ss}}(50)}', 'R M2 = μss(5) / μss(50)', 33)
    with s.group('ratio-model-conditions', 66, 495, 1145, 49):
        s.text(67, 528, 'M2 当前情景给出 1.13–1.32，正式对照用实测的稳态摩擦系数。', 22, MUTED)
    callout(s, 'e2-next', 571, ['若稳态比值在测量误差内无法区分两种模型，再测速度阶跃的瞬态响应。'])
    s.note = '5、10、20、50 mm/s 是预试验四档。建议在两端点先同步采集照片与稳态力，固定载荷和材料，以标定后的光学积分或独立粉量测量估计单位长度沉积。M1 的等载荷比值为 1；M2 在特征速度分别设为 5、10、20 mm/s 时，合成结果为 1.13、1.27、1.32。合成恢复中设真实特征速度为 10 mm/s，中央 95% 模拟分位为 9.12–10.87 mm/s，依赖设定噪声，供预试验设计。来源：simulations/E1_LuGre_2026-11-12/{e2_steady_ratios.csv,e2_synthetic_recovery.csv,结果说明.md}。'

    s = page('holdout', '按整条独立笔画做两级留出检验', 'content', '验证设计  /  S10', '先用实测力和轨迹检查沉积与成像，再检验完整链条。', '验证依据  /  2026-11-05 研究计划 §3、§6')
    for slug, x, title, rows in [
        ('observed-input', 66, 'A   输入实测力与轨迹', [('输入', '同一次划线的力及轨迹'), ('预测', '亮度曲线、峰位、痕长及强度积分'), ('偏差优先查', '沉积规律、足迹和相机响应')]),
        ('condition-input', 654, 'B   输入驱动与边界', [('输入', '速度、夹持、初始状态等条件'), ('预测', '力、运动、痕端及整条单痕曲线'), ('偏差优先查', '力与运动失配时回查摩擦和柔度')]),
    ]:
        with s.group(slug, x, 190, 545, 320):
            s.line(x, 199, x + 540, 199, TEAL, 2)
            s.text(x, 247, title, 30, INK, bold=True)
            for i, (label, value) in enumerate(rows):
                y = 310 + i * 73
                s.text(x, y, label, 18, TEAL, bold=True)
                s.text(x, y + 35, value, 23, INK)
    callout(s, 'holdout-criteria', 538, ['正式留出检验前，用预试验确定重复性、测量误差和容许偏差。', '参数冻结后再预测新笔画，并对齐图像痕端、停滑与离面时刻。'])
    s.note = '按整次独立书写或日期划分标定与留出。不得逐条改变亮度增益、足迹宽度、横向伸缩和沉积系数。若用留出结果重调模型，该组转入标定并留出新数据。比较应包含力及运动相位、事件时刻、峰位、痕长与强度积分，并保留失败工况和结构化残差。'

    s = page('next_steps', '单痕验证之后，再检验虚线的重复周期', 'ending', '研究路线', '把每一阶段的预测量与同一次实验对应起来。', '阶段任务  /  E1–E6、S9–S10', dark=True)
    stages = [
        ('标定摩擦、柔度和成像', 'E1–E3 / E6', ('完成 E2 四档扫速和 E3 柔度标定。', '测足迹、相机响应和检测限。')),
        ('预测新工况下的一段短痕', 'E4–E6 / S10', ('同步获取力、运动和照片。', '冻结参数后做单痕留出检验。')),
        ('检验整条虚线的重复节奏', 'S9 / S10', ('将加载、再滑移与接触状态跨周期传递。', '对照点距、空白间隙和同步事件间隔。')),
    ]
    for i, (title, task, remarks) in enumerate(stages):
        y = 211 + i * 145
        with s.group(f'next-stage-{i+1}', 65, y - 31, 1150, 118):
            s.line(65, y - 18, 1216, y - 18, '#39615C')
            s.text(65, y + 34, title, 30, PAPER, bold=True)
            s.text(66, y + 72, task, 20, LIGHT)
            s.lines(610, y + 31, remarks, size=23, step=36, color=PAPER)
    s.note = '现阶段已建立笔痕的空间量化和声学时间尺度候选，并从仿真确定需独立约束的摩擦与观测参数。近期交付是一次可复算、可留出检验的单痕预测。若单痕正确而周期失配，重点检查段间再加载和开离/再接触。E7/E8 等反演与跨材料推广待基本预测通过。'

    s = page('v1_stiffness', '接触刚度扫描取决于预载设定', 'content', '附录  /  v1 参数扫描', '固定预载和固定压入量时，刚度改变所对应的初始条件不同。', '程序原图  /  v1 刚度扫描归档 · overview_kc.png')
    s.image('v1_kc', 349, 173, 864, 486)
    metric(s, 'v1-count', 65, 219, 272, '168 / 171', '得到有效强度曲线', ('3 个工况超出几何范围',))
    with s.group('v1-explanation', 65, 365, 274, 228):
        s.text(66, 400, '上排  固定初始法向力', 21, INK, bold=True)
        s.text(66, 467, '下排  固定初始压入量', 21, INK, bold=True)
        s.lines(66, 515, ('固定压入量时，预载', '会随接触刚度一起变化。'), size=20, step=30, color=MUTED)
    s.note = '归档覆盖早期 v1 单次法向力下降段，可作刚度、正则化和初值敏感性参考。原图左列为模型代理幅值、右列按各曲线最大值归一。168 条有效曲线是完整 S1/S2 扫描的总覆盖量，原图是其中的刚度总览。数据：simulations/V1_kc_epsilon_intensity_2026-11-03/{结果说明.md,condition_summary.csv,verification.json}。'

    s = page('s6b_phase', '相图边界随接触模型而变', 'content', '附录  /  S6b 接触模型', '比较不同罚刚度与刚性约束下的停滑、持续滑移与离面分类。', '程序原图  /  仿真S6b_v2角度摩擦平面.py · S6b_角度摩擦相图.png')
    s.image('s6b_contact', 67, 170, 836, 490)
    metric(s, 's6b-boundary', 926, 220, 272, '0.204–0.215', '持续滑移的摩擦边界', ('名义软罚接触情景',))
    with s.group('s6b-qualification', 927, 365, 275, 215):
        s.text(927, 397, '较硬罚接触', 23, TEAL, bold=True)
        s.text(927, 433, '离面判据受阻尼影响。', 20, INK)
        s.text(927, 491, '刚性接触', 23, TEAL, bold=True)
        s.lines(927, 528, ('大角度分类对初始设置', '较敏感。'), size=20, step=28)
    s.note = '名义软罚接触使用 k_n=2×10⁴ N/m、板速 0.5 m/s、N_0=4 N。低摩擦持续滑移边界随所扫角度弱变，条件变化会改变它。欠阻尼硬罚接触的数值抖振及大角度刚性初始化瞬态均可能影响分类。E3 和同步力–运动是判断真实相界的前提。数据：simulations/S6b_v2角度摩擦平面/结果说明.md，另见 _verify_s6b/report_s6b.md。'

    return deck


def write_plan(slides):
    parts = ['''<!-- ppt-master-schema: design-spec/v1 -->
# Chalk Progress - Design Spec

## I. Project Information

| Item | Value |
| --- | --- |
| Project Name | 粉笔虚线阶段汇报 |
| Canvas Format | PPT 16:9 (1280 × 720) |
| Page Count | 16 |
| Primary Language | zh-CN |
| Target Audience | 粉笔虚线项目组与物理实验汇报听众 |
| Communication Intent | 说明实测与仿真结果，梳理单痕生成的研究路径。 |
| Desired Audience Outcome | 能区分各证据量并理解下一轮验证的顺序和条件。 |
| Core Message / Ask / Action | 先闭合单痕强度预测，再以同试次同步数据检验虚线周期。 |
| Delivery Context | 现场阶段汇报 |
| Artifact Afterlife | PowerPoint 演示及项目复核 |
| Reading Mode | presentation |
| Content Strategy | balanced |
| Design Style | 白底原图和中文分析并呈 |
| AI Image Acquisition Path | not applicable |
| Generation Mode | continuous |
| Spec Refinement | disabled |
| Speaker Notes | enabled — supported by the source notes |
| Custom Animations | disabled — workflow default |
| Narration Audio | disabled — workflow default |
| Created Date | 2026-11-16 |

## II. Canvas Specification

| Property | Value |
| --- | --- |
| Format | PPT 16:9 |
| Dimensions | 1280 × 720 |
| viewBox | `0 0 1280 720` |
| Margins | 64 px horizontal |
| Content Area | 1152 × 650 px |

## III. Visual Theme

### Theme Style

- **Mode**: briefing
- **Visual style**: custom
- **Visual Style Behavior**: 保留原图完整显示，结果页以图为主，正文用白底，研究路线用深底。
- **Theme**: 实验研究简报
- **Tone**: 直接、可追溯

### Color Scheme

| Role | HEX | Purpose |
| --- | --- | --- |
| Background | #FFFFFF | 正文页 |
| Secondary background | #102C31 | 开场、研究路线 |
| Primary | #132C32 | 主标题和正文 |
| Accent | #006C61 | 数据和结构提示 |
| Secondary text | #40585A | 注释与限定 |
| Divider | #C9D8D3 | 分隔线 |

## IV. Typography System

### Font Plan

| Role | Character (Reference) | Primary | English if non-English | Fallback tail |
| --- | --- | --- | --- | --- |
| Title | 明确 | Microsoft YaHei | Microsoft YaHei | Microsoft YaHei |
| Body | 清晰 | Microsoft YaHei | Microsoft YaHei | Microsoft YaHei |

- **Title stack**: Microsoft YaHei
- **Body stack**: Microsoft YaHei

### Font Size Hierarchy

| Purpose | Anchor Size (px) |
| --- | ---: |
| Body | 24 |
| Title | 45 |
| Subtitle | 22 |
| Annotation | 20 |
| Module Heading | 29 |
| Equation | 33 |

## V. Layout Principles

- **Hierarchy direction**: 标题、图或公式、定量解释、来源。
- **Composition tendency**: 原图和要点并列，完整显示证据。
- **Cross-page continuity**: 同一字体、色彩及页脚秩序。
- **Spacing posture**: variable by page rhythm
- **Spacing anchors**: 64 / 32 / 20 / 0 / 34 px

## VI. Icon Usage Specification

- **Primary bundled library**: none

| Icon Path | Suitable Scenarios |
| --- | --- |

## VII. Visualization Reference List

| Page | Family | Template | Usage |
| --- | --- | --- | --- |

## VIII. Image Resource List

| Filename | Dimensions | Ratio | Purpose | Type | Image pattern | Crop Policy | Acquire Via | Status | Reference | text_policy | page_role |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
''']
    for key, original in FIGURES.items():
        with Image.open(PROJECT / 'images' / f'{key}.png') as image:
            w, h = image.size
        parts.append(f'| {key}.png | {w} × {h} | {w/h:.3f} | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | {original} | preserve | content |')
    parts.extend(['', '## IX. Content Outline', '', '### Part 1: 单痕证据与后续验证', ''])
    relationships = [
        '单痕形成与完整虚线的重复相衔接', '接触动力学依次连接粉末转移、成像与验证', '按笔画对应峰距与痕长', '比较曝光、阈值及基线变化', '两次手绘对应各自的录音和笔痕照片', '高度界限经斜面几何换算成摩擦系数', '依次比较静摩擦修正、动摩擦扫描及特征速度扫描', '对照三种摩擦律及对应末端比', '内态及滑移决定摩擦力', '两种沉积假设共享后续足迹与光学映射', '同源对比点足迹及有限倾斜足迹', '四档试验约束摩擦，两端点对照沉积', '先验证沉积与成像，再验证完整动力学', '标定、单痕留出、多周期留出依次推进', '对照固定预载与固定初始压入量', '对照软罚、硬罚、刚性接触'
    ]
    for slide in slides:
        parts.extend([
            f'#### Slide {slide.n:02d} - {slide.title}', '',
            f'- **Audience move**: 理解{relationships[slide.n - 1]}。',
            f'- **Relationships**: {relationships[slide.n - 1]}。',
            f'- **Title**: {slide.title}',
            f'- **Core message**: {slide.title}',
            f'- **Content**: {slide.note}',
        ])
        if slide.figures:
            parts.append('- **Images**: ' + '、'.join(f'{key}.png' for key in slide.figures))
        if slide.formulas:
            parts.append('- **Mathematical content**: ' + '；'.join(f'`{latex}`' for latex in slide.formulas))
        parts.append('')
    parts.extend(['## X. Speaker Notes Requirements', '', '- **Generation**: enabled', '- **Filename**: match each SVG filename under `notes/`', '- **Content**: 逐页说明证据适用域及来源。', '- **Total duration**: 按问题讨论', '- **Notes style**: 正式', '- **Presentation purpose**: 支持研究进展汇报与追溯。', ''])
    (PROJECT / 'design_spec.md').write_text('\n'.join(parts), encoding='utf-8')
    make_lock(slides)


def write_notes(slides):
    notes = []
    for slide in slides:
        notes.append(f'# {slide.stem}\n\n{slide.note}\n')
        if slide.formulas:
            for latex in slide.formulas:
                notes.append(f'LaTeX  \\[{latex}\\]\n')
        notes.append('---\n')
    (PROJECT / 'notes' / 'total.md').write_text('\n'.join(notes), encoding='utf-8')


if __name__ == '__main__':
    stage_assets()
    slides = build_slides()
    if sys.argv[1:] == ['plan']:
        write_plan(slides)
    elif sys.argv[1:] == ['notes']:
        write_notes(slides)
    else:
        start, end = (int(value) for value in sys.argv[1:])
        for slide in slides[start - 1:end]:
            slide.save()
