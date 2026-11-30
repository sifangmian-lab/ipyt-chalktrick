<!-- ppt-master-schema: spec-lock/v1 -->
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
- primary: #132C32
- secondary_text: #40585A
- accent: #006C61
- divider: #C9D8D3
- background: #FFFFFF

## typography
- font_family: Microsoft YaHei
- title_family: Microsoft YaHei
- body_family: Microsoft YaHei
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
- stroke_profiles: images/stroke_profiles.png | source=user | crop=no-crop
- endpoint_comparison: images/endpoint_comparison.png | source=user | crop=no-crop
- audio_marks: images/audio_marks.png | source=user | crop=no-crop
- e1_lugre: images/e1_lugre.png | source=user | crop=no-crop
- s7_constitutive: images/s7_constitutive.png | source=user | crop=no-crop
- s8_forward: images/s8_forward.png | source=user | crop=no-crop
- v1_kc: images/v1_kc.png | source=user | crop=no-crop
- s6b_contact: images/s6b_contact.png | source=user | crop=no-crop

## page_rhythm
- P01: anchor
- P02: anchor
- P03: dense
- P04: dense
- P05: breathing
- P06: breathing
- P07: dense
- P08: dense
- P09: dense
- P10: dense
- P11: dense
- P12: dense
- P13: dense
- P14: anchor
- P15: dense
- P16: dense

## pptx_structure
- mode: flat

## forbidden
- `mask`, `<style>`, `class`, external CSS, `<foreignObject>`, `textPath`, `@font-face`, `<animate*>`, `<set>`, `<script>` / event attributes, `<iframe>`
- HTML named entities in text; write typography as raw Unicode and escape XML reserved characters
