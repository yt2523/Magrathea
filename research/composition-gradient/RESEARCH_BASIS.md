# Literature and audit decisions / 文献与审计依据
2026-12-18. Full-text online checked; not downloaded PDF if no verifiedPDFbytes.

Morf & Helled2026, Composition gradients in sub-Neptunes, arXiv2609.04318v3, §2,Eqs2–4. https://arxiv.org/html/2609.04318v3
静态组成梯度已有先例：组成恒定/随r线性，迭代静水平衡/EOS；梯度温度取nabla_ad+Rrho B，Rrho=.01，.1敏感性；不解热输运。本文的Z(logP)是工程选择，不是照搬其公式/参数。The paper establishes overlapping prior static-gradient work; it does not justify an arbitrary function or certify our fixed TP.

Howard etal2025, DOI10.1051/0004-6361/202556322, arXiv2507.06288, §2.1–2.2. https://arxiv.org/html/2507.06288
它是演化模型，初始已有组成梯度，并非都从完全均匀出发。其相图结合实验/Bergermann，Lorentzian样式拟合、温度偏移，用QEOS；不同于Gupta自由能拟合。对相图/EOS误差的提醒值得采用；本轮不静默换相图。它指出AQUA/Mazevet熵问题，与本项目前期熵/原生热梯度不一致相关。Thermal caveat remains unresolved; no new mixed adiabat is inferred from AVL density.

Gupta, Stixrude & Schlichting2025, ApJL982L35, DOI10.3847/2041-8213/adb631. https://doi.org/10.3847/2041-8213/adb631
已从原交接核实这是导师推荐判据。官方发表版UCLA存档 https://escholarship.org/content/qt3r75d8g9/qt3r75d8g9.pdf?t=suk5ia ，AppendixA.3/Table1域T750–6000K,P.25–2000GPa；直接模拟P.5–2000GPa。沿用已验过中值WH=-599.08,WS=-16.08,WV1=-26.12,WV2=981.78,lambda1=2.62,lambda2=-.68，归一化T/1000；保留WV2单位标头歧义及模型不确定性。相图是二元氢水，不认证He。massZ转换必须先剔除He质量再转换H2/H2O摩尔数。连续梯度逐局部检查，共存组成只用于真实突变界面；不把平滑当跨越两相区的许可证。密度AVL与自由能相图非同一个热力学势，物理结论需保留该近似。

CanoAmoros etal2024, arXiv2410.21099, §5.4–5.5. https://arxiv.org/html/2410.21099
讨论陡峭/渐变界面与相图假设。可作为候选家族的依据；不能照搬天海王星的界面压力。

Rigby & Madhusudhan2026, arXiv2511.16722v1, §2.3.1. https://arxiv.org/html/2511.16722v1
加和体积密度1/rho=sum(z_i/rho_i)及混合热梯度已有文献。我们的密度局部使用同P,T的两表值，不用理想气体MMW替代高压EOS。热梯度不因密度式成立而自动成立。

ATHENAIA, arXiv2512.01805v3. https://arxiv.org/html/2512.01805v3
主流程是静态大气/内部耦合、相条件和观测推断，不是完整形成分层演化。效率比较必须统一物理任务，不能把少算热输运当纯搜索算法提速。

Miguel2022木星erf质量参数化：参考候选，不搬端值；本轮AA原文工具返回无法访问，未将其公式当已全文核验的实现依据。

本轮选择：logP线性与cubic smoothstep，保持当地Z有界且向内增大。质量坐标方案留作有固定预算需求时的下一接口工作。总水/HHe预算由∫Zdm导出，和旧固定W/G比较必须看实际预算；固定TP是TEST_CONDITIONAL。静态需逐项检查静水平衡、相兼容、浮力/对流稳定、热输运闭合，形成/长期演化不是本任务门槛。
