N 是法向力，v_rel 是接触点相对板面的滑速，F_r 是阻力的有符号表达式，运动方程中的方向按代码约定处理。G 与 F_r 的单位均为 N。开离时不在 G=0 处使用分式。E1 为静摩擦约束，E2 扫速和速度阶跃约束动摩擦与瞬态参数，E3 独立标定结构柔度和接触刚度。

LaTeX  \[\dot{z}=v_{\mathrm{rel}}-\frac{\sigma_0\lvert v_{\mathrm{rel}}\rvert}{G(v_{\mathrm{rel}},N)}z\]

LaTeX  \[F_r=\sigma_0z+\sigma_1\dot{z}+\sigma_2v_{\mathrm{rel}}\]

LaTeX  \[G(v,N)=N\left[\mu_k+(\mu_s-\mu_k)e^{-(v/v_s)^2}\right]\]