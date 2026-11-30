<!-- ppt-master-schema: design-spec/v1 -->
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

| stroke_profiles.png | 1920 × 1280 | 1.500 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | experiments/E6_20261113_profiles/stroke_profiles.png | preserve | content |
| endpoint_comparison.png | 1920 × 1088 | 1.765 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | experiments/E6_20261113_profiles/endpoint_comparison.png | preserve | content |
| audio_marks.png | 2560 × 1280 | 2.000 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | experiments/E5E6_20261029_audio_marks/comparison.png | preserve | content |
| e1_lugre.png | 2090 × 1406 | 1.486 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | simulations/E1_LuGre_2026-11-12/E1_LuGre.png | preserve | content |
| s7_constitutive.png | 1800 × 1200 | 1.500 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | simulations/S7_v2本构对比/S7_v2本构对比.png | preserve | content |
| s8_forward.png | 2100 × 1200 | 1.750 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | simulations/S8_有限足迹观测模型/forward_comparison.png | preserve | content |
| v1_kc.png | 2000 × 1328 | 1.506 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | simulations/V1_kc_epsilon_intensity_2026-11-03/overview_kc.png | preserve | content |
| s6b_contact.png | 1950 × 1500 | 1.300 | 可复核的程序原图 | Scientific figure | 与主要数值并列 | no-crop | user | Existing | simulations/S6b_v2角度摩擦平面/S6b_角度摩擦相图.png | preserve | content |

## IX. Content Outline

### Part 1: 单痕证据与后续验证

#### Slide 01 - 粉笔虚线如何形成

- **Audience move**: 理解单痕形成与完整虚线的重复相衔接。
- **Relationships**: 单痕形成与完整虚线的重复相衔接。
- **Title**: 粉笔虚线如何形成
- **Core message**: 粉笔虚线如何形成
- **Content**: 连续划动为何形成一段段短痕？本次把这个问题落实为可量化的单痕强度和痕端，并明确从单痕走到重复周期需要补齐的同步证据。实验数据截至 11 月 13 日。

#### Slide 02 - 单痕强度的正向预测链

- **Audience move**: 理解接触动力学依次连接粉末转移、成像与验证。
- **Relationships**: 接触动力学依次连接粉末转移、成像与验证。
- **Title**: 单痕强度的正向预测链
- **Core message**: 单痕强度的正向预测链
- **Content**: 研究先完成单痕的动力学、沉积和成像闭合，再研究接触状态如何跨周期演化。E4/E5 同步测量对照光学痕端、停滑、离面三种时刻。E7/E8 的参数反演和跨材料推广在正向验证之后。来源：docs/研究记录/研究计划_2026-11-05.md。

#### Slide 03 - 三条笔画的相邻峰距约为 4.6–5.3 mm

- **Audience move**: 理解按笔画对应峰距与痕长。
- **Relationships**: 按笔画对应峰距与痕长。
- **Title**: 三条笔画的相邻峰距约为 4.6–5.3 mm
- **Core message**: 三条笔画的相邻峰距约为 4.6–5.3 mm
- **Content**: 从原图配准、旋转和取样后，在正常档用峰距及显著度判据检出 59 个峰，排除边缘及匹配不稳的候选后保留 50 个。峰距以正常档全部相邻候选峰计算，痕长以保留候选的 30% 阈值起止计算。97 个尺刻度拟合得 14.479 px/mm，依赖尺面与板面近似共面。三条笔画并无载荷、速度、角度时序。数据：experiments/E6_20261113_profiles/{candidates.csv,mark_metrics.csv,summary.json}。
- **Images**: stroke_profiles.png

#### Slide 04 - 痕端位置对阈值和基线更敏感

- **Audience move**: 理解比较曝光、阈值及基线变化。
- **Relationships**: 比较曝光、阈值及基线变化。
- **Title**: 痕端位置对阈值和基线更敏感
- **Core message**: 痕端位置对阈值和基线更敏感
- **Content**: 固定阈值的三档曝光最大差有 44/50 小于等于 1 px，最大差为 3.47 px。基线敏感性使用相同窗口，另 3 痕因峰位偏离超过 10 px 排除。经背景扣除的 JPEG 编码灰度用于相对光学剖面。当前痕端位置取决于判据，需同试次力和运动判定停滑、离面或低于检测限。数据：experiments/E6_20261113_profiles/{README.md,summary.json,mark_metrics.csv}。
- **Images**: endpoint_comparison.png

#### Slide 05 - 两次手绘的声峰间隔相差约两倍

- **Audience move**: 理解两次手绘对应各自的录音和笔痕照片。
- **Relationships**: 两次手绘对应各自的录音和笔痕照片。
- **Title**: 两次手绘的声峰间隔相差约两倍
- **Core message**: 两次手绘的声峰间隔相差约两倍
- **Content**: 这两组是 10 月 29 日的手绘探索材料，独立于 11 月 13 日 E6 的三条笔画。29 号配图 1，30 号配图 2。人工挑选的脉冲清晰窗口提供候选时间尺度，未控制速度、压力和角度。照片无尺标，像素趋势仅在同一张图内比较。数据：experiments/E5E6_20261029_audio_marks/{README.md,summary.json}。
- **Images**: audio_marks.png

#### Slide 06 - 斜面初测将静摩擦系数夹逼在约 0.686

- **Audience move**: 理解高度界限经斜面几何换算成摩擦系数。
- **Relationships**: 高度界限经斜面几何换算成摩擦系数。
- **Title**: 斜面初测将静摩擦系数夹逼在约 0.686
- **Core message**: 斜面初测将静摩擦系数夹逼在约 0.686
- **Content**: 原始上界高度为 37.4、35.5、35.0、34.5、34.0 cm，下界为 33.6、33.8、33.9 cm。两组读数不逐次配对。按 h 为竖直高差、L 为斜边换算。区间中点约 0.6863，不能当作重复测量均值或置信区间。应用到划线工况前要验证样品、板面、接触方式和载荷的可比性。
- **Mathematical content**: `\theta_c=\arcsin\!\left(\frac{h}{L}\right),\qquad \mu_s=\tan\theta_c=\frac{h}{\sqrt{L^2-h^2}}`

#### Slide 07 - 首停跨度对动摩擦参数更敏感

- **Audience move**: 理解依次比较静摩擦修正、动摩擦扫描及特征速度扫描。
- **Relationships**: 依次比较静摩擦修正、动摩擦扫描及特征速度扫描。
- **Title**: 首停跨度对动摩擦参数更敏感
- **Core message**: 首停跨度对动摩擦参数更敏感
- **Content**: 基线预载 4 N，初始角 20°（相对向下法线），采用干摩擦 LuGre 与软罚接触。7 档板速、8 组摩擦设置共 56 个工况均先发生相对滑速过零。左上主图比较首停跨度，其他子图提供时间和归一化沉积代理。0.378 μm 是单次相对位移，毫米级相邻峰距是照片上的相邻事件尺度。数据：simulations/E1_LuGre_2026-11-12/{结果说明.md,cases.csv,verification.json}。
- **Images**: e1_lugre.png

#### Slide 08 - 相近的法向力可对应不同的末端形状

- **Audience move**: 理解对照三种摩擦律及对应末端比。
- **Relationships**: 对照三种摩擦律及对应末端比。
- **Title**: 相近的法向力可对应不同的末端形状
- **Core message**: 相近的法向力可对应不同的末端形状
- **Content**: S7 使用 0.5 m/s 板速及相同几何、柔度。I_c/I_p 用已有摩擦功率代理的空间强度。干摩擦 LuGre 近似平台末端，含黏性项 LuGre 回落明显。tanh 分支的速度过零只用于数值对照。此图比较代理曲线，并未按照片灰度标定。数据：simulations/S7_v2本构对比/结果说明.md。
- **Images**: s7_constitutive.png

#### Slide 09 - LuGre 动力学给出接触力和相对滑移

- **Audience move**: 理解内态及滑移决定摩擦力。
- **Relationships**: 内态及滑移决定摩擦力。
- **Title**: LuGre 动力学给出接触力和相对滑移
- **Core message**: LuGre 动力学给出接触力和相对滑移
- **Content**: N 是法向力，v_rel 是接触点相对板面的滑速，F_r 是阻力的有符号表达式，运动方程中的方向按代码约定处理。G 与 F_r 的单位均为 N。开离时不在 G=0 处使用分式。E1 为静摩擦约束，E2 扫速和速度阶跃约束动摩擦与瞬态参数，E3 独立标定结构柔度和接触刚度。
- **Mathematical content**: `\dot{z}=v_{\mathrm{rel}}-\frac{\sigma_0\lvert v_{\mathrm{rel}}\rvert}{G(v_{\mathrm{rel}},N)}z`；`F_r=\sigma_0z+\sigma_1\dot{z}+\sigma_2v_{\mathrm{rel}}`；`G(v,N)=N\left[\mu_k+(\mu_s-\mu_k)e^{-(v/v_s)^2}\right]`

#### Slide 10 - 两种粉末转移假设可以用扫速区分

- **Audience move**: 理解两种沉积假设共享后续足迹与光学映射。
- **Relationships**: 两种沉积假设共享后续足迹与光学映射。
- **Title**: 两种粉末转移假设可以用扫速区分
- **Core message**: 两种粉末转移假设可以用扫速区分
- **Content**: q_m 的单位是 kg/s，κ 和 β 为待标定转移系数。M2 在当前干摩擦分支可从摩擦输入功率扣掉内态储能变化，不能把功率幅值直接称为真实耗散。K 面积分归一，图示公式省略其对载荷、角度、磨损状态的依赖。最后对预测图像按与实测相同的口径提取剖面，以保留可比性。
- **Mathematical content**: `q_m=\kappa N\lvert v_{\mathrm{rel}}\rvert`；`q_m=\beta P_{\mathrm{diss}}`；`\Sigma(\mathbf r)=\int q_m(t)K\bigl(\mathbf r-\mathbf r_c(t)\bigr)\,\mathrm{d}t,\qquad B_{\mathrm{pred}}=C[H*R(\Sigma)]`

#### Slide 11 - 有限足迹改变模拟亮度剖面

- **Audience move**: 理解同源对比点足迹及有限倾斜足迹。
- **Relationships**: 同源对比点足迹及有限倾斜足迹。
- **Title**: 有限足迹改变模拟亮度剖面
- **Core message**: 有限足迹改变模拟亮度剖面
- **Content**: 图上给出沉积输入、有限足迹、二维前向图像及两条光学剖面。数值采用 4 px 弹簧—滑块源和同一比较窗口，匹配时调整正亮度增益及横向位置。两例支持几何会改变剖面，不能用于决定唯一摩擦律或沉积律。数据：simulations/S8_有限足迹观测模型/{comparison_scores.csv,summary.json}。
- **Images**: s8_forward.png

#### Slide 12 - 一次稳态扫速同时标定摩擦并检验沉积

- **Audience move**: 理解四档试验约束摩擦，两端点对照沉积。
- **Relationships**: 四档试验约束摩擦，两端点对照沉积。
- **Title**: 一次稳态扫速同时标定摩擦并检验沉积
- **Core message**: 一次稳态扫速同时标定摩擦并检验沉积
- **Content**: 5、10、20、50 mm/s 是预试验四档。建议在两端点先同步采集照片与稳态力，固定载荷和材料，以标定后的光学积分或独立粉量测量估计单位长度沉积。M1 的等载荷比值为 1；M2 在特征速度分别设为 5、10、20 mm/s 时，合成结果为 1.13、1.27、1.32。合成恢复中设真实特征速度为 10 mm/s，中央 95% 模拟分位为 9.12–10.87 mm/s，依赖设定噪声，供预试验设计。来源：simulations/E1_LuGre_2026-11-12/{e2_steady_ratios.csv,e2_synthetic_recovery.csv,结果说明.md}。
- **Mathematical content**: `R_{\mathrm{M1}}=1.00`；`R_{\mathrm{M2}}=\frac{\mu_{\mathrm{ss}}(5)}{\mu_{\mathrm{ss}}(50)}`

#### Slide 13 - 按整条独立笔画做两级留出检验

- **Audience move**: 理解先验证沉积与成像，再验证完整动力学。
- **Relationships**: 先验证沉积与成像，再验证完整动力学。
- **Title**: 按整条独立笔画做两级留出检验
- **Core message**: 按整条独立笔画做两级留出检验
- **Content**: 按整次独立书写或日期划分标定与留出。不得逐条改变亮度增益、足迹宽度、横向伸缩和沉积系数。若用留出结果重调模型，该组转入标定并留出新数据。比较应包含力及运动相位、事件时刻、峰位、痕长与强度积分，并保留失败工况和结构化残差。

#### Slide 14 - 单痕验证之后，再检验虚线的重复周期

- **Audience move**: 理解标定、单痕留出、多周期留出依次推进。
- **Relationships**: 标定、单痕留出、多周期留出依次推进。
- **Title**: 单痕验证之后，再检验虚线的重复周期
- **Core message**: 单痕验证之后，再检验虚线的重复周期
- **Content**: 现阶段已建立笔痕的空间量化和声学时间尺度候选，并从仿真确定需独立约束的摩擦与观测参数。近期交付是一次可复算、可留出检验的单痕预测。若单痕正确而周期失配，重点检查段间再加载和开离/再接触。E7/E8 等反演与跨材料推广待基本预测通过。

#### Slide 15 - 接触刚度扫描取决于预载设定

- **Audience move**: 理解对照固定预载与固定初始压入量。
- **Relationships**: 对照固定预载与固定初始压入量。
- **Title**: 接触刚度扫描取决于预载设定
- **Core message**: 接触刚度扫描取决于预载设定
- **Content**: 归档覆盖早期 v1 单次法向力下降段，可作刚度、正则化和初值敏感性参考。原图左列为模型代理幅值、右列按各曲线最大值归一。168 条有效曲线是完整 S1/S2 扫描的总覆盖量，原图是其中的刚度总览。数据：simulations/V1_kc_epsilon_intensity_2026-11-03/{结果说明.md,condition_summary.csv,verification.json}。
- **Images**: v1_kc.png

#### Slide 16 - 相图边界随接触模型而变

- **Audience move**: 理解对照软罚、硬罚、刚性接触。
- **Relationships**: 对照软罚、硬罚、刚性接触。
- **Title**: 相图边界随接触模型而变
- **Core message**: 相图边界随接触模型而变
- **Content**: 名义软罚接触使用 k_n=2×10⁴ N/m、板速 0.5 m/s、N_0=4 N。低摩擦持续滑移边界随所扫角度弱变，条件变化会改变它。欠阻尼硬罚接触的数值抖振及大角度刚性初始化瞬态均可能影响分类。E3 和同步力–运动是判断真实相界的前提。数据：simulations/S6b_v2角度摩擦平面/结果说明.md，另见 _verify_s6b/report_s6b.md。
- **Images**: s6b_contact.png

## X. Speaker Notes Requirements

- **Generation**: enabled
- **Filename**: match each SVG filename under `notes/`
- **Content**: 逐页说明证据适用域及来源。
- **Total duration**: 按问题讨论
- **Notes style**: 正式
- **Presentation purpose**: 支持研究进展汇报与追溯。
