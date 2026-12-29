## canvas
- viewBox: 0 0 1280 720
- format: PPT 16:9

## mode
- mode: custom
- mode_behavior: "严谨学术，并生动展示研究过程：严格沿用用户最终汇报大纲的 8 章顺序与四条严谨性底线，以科研侦探式推进展现问题提出、初测排雷、v1至v4模型演进、P0/P1/P2 审计纠偏、0.75 g 红线触发路线 B 反转、低成本装置工程化及诚实留空待补实验的全过程；每页使用断言式结论标题配量化证据，严格区分程序验证与实物精度，绝不伪造未完成实验数据。"

## visual_style
- visual_style: brutalist

## colors
- bg: #FFFFFF
- secondary_bg: #EEF4F7
- block_shade: #E4EDF2
- primary: #2E6B8A
- accent: #C05227
- secondary_accent: #2E6B8A
- text: #3D4B57
- text_secondary: #5C6F7E
- text_muted: #7A8B99
- border: #CFD8DF
- grid: #DDE4EA
- success: #2A8278
- warning_bg: #F9EFEA
- pending_bg: #F7F9FA

## typography
- font_family: Arial, "Microsoft YaHei", "PingFang SC", sans-serif
- code_family: Consolas, "Courier New", monospace
- cover_title: 56
- hero_number: 72
- title: 28
- subtitle: 22
- body: 18
- annotation: 14
- footnote: 11

## icons
- library: tabler-outline
- stroke_width: 2
- inventory: target, bulb, flask, microscope, math-function, activity, chart-bar, chart-line, alert-triangle, circle-check, clock, tool, settings, cpu, camera, volume, wave-sine, search, shield-check, lock, layers-intersect, git-branch, compass, ruler-measure, scale, help-circle, checklist, bolt, eye, gauge

## images
- exp_audio_marks: images/exp_audio_marks.png | no-crop
- exp_e6_profiles: images/exp_e6_profiles.png | no-crop
- fig_v3_force: images/fig_v3_force.png | no-crop
- fig_p0_energy: images/fig_p0_energy.png | no-crop
- fig_p0_m1m2: images/fig_p0_m1m2.png | no-crop
- fig_p0_basin: images/fig_p0_basin.png | no-crop
- fig_p0_hysteresis: images/fig_p0_hysteresis.png | no-crop
- fig_p0_friction: images/fig_p0_friction.png | no-crop
- fig_v4_s0: images/fig_v4_s0.png | no-crop
- fig_p1_mass: images/fig_p1_mass.png | no-crop
- fig_p1_window: images/fig_p1_window.png | no-crop
- cad_v4r4_overview: images/cad_v4r4_overview.png | no-crop
- cad_v4r4_planA_multiview: images/cad_v4r4_planA_multiview.png | no-crop
- cad_plan_b: images/cad_plan_b.png | no-crop
- fig_p1_daq: images/fig_p1_daq.png | no-crop
- exp_e6_peak_val: images/exp_e6_peak_val.png | no-crop
- exp_p2_rehearsal: images/exp_p2_rehearsal.png | no-crop
- formula_001: images/formula_001.png | no-crop
- formula_002: images/formula_002.png | no-crop
- formula_003: images/formula_003.png | no-crop
- formula_004: images/formula_004.png | no-crop
- formula_005: images/formula_005.png | no-crop
- formula_006: images/formula_006.png | no-crop

## page_rhythm
- P01: anchor
- P02: dense
- P03: dense
- P04: dense
- P05: dense
- P06: dense
- P07: dense
- P08: dense
- P09: dense
- P10: dense
- P11: dense
- P12: dense
- P13: dense
- P14: dense
- P15: dense
- P16: breathing
- P17: dense
- P18: dense
- P19: dense
- P20: dense
- P21: dense
- P22: dense
- P23: dense
- P24: dense
- P25: dense
- P26: anchor

## page_charts
- P05: pipeline_with_stages
- P11: kpi_cards
- P15: horizontal_bar_chart
- P20: basic_table
- P22: basic_table
- P23: basic_table
- P24: basic_table
- P25: labeled_card
- P26: project_schedule_table

## forbidden
- Mixing icon libraries
- rgba()
- `<style>`, `class`, `<foreignObject>`, `textPath`, `@font-face`, `<animate*>`, `<script>`, `<iframe>`, `<symbol>`+`<use>`
- `<g opacity>` (set opacity on each child element individually)
- HTML named entities in text (`&nbsp;`, `&mdash;`, `&copy;`, `&ndash;`, `&reg;`, `&hellip;`, `&bull;`) — write as raw Unicode; XML reserved chars `& < > " '` must be escaped as `&amp; &lt; &gt; &quot; &apos;`.
