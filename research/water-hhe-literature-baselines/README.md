# 文献结构、目标选择与基准核查 / Models, targets and baselines

中：2026-12-07。文献核查完成；未运行新行星、网格或模型编码。建议保留TOI-732 c作为应用目标，先用TOI-270 d的已发表模型及公开数据验证方法。此为建议，未自动更换目标或EOS。

EN: Literature audit only; no new planet, grid or model implementation. Keep TOI-732 c provisionally as the application target and use published TOI-270 d cases/data as benchmarks. This is a recommendation, not an approved change of target or EOS.

## 1. 论文实际假设与基准用途 / Actual assumptions and benchmark roles

| 来源 / Source | 结构与热处理 / Structure and thermal treatment | 基准用途与限制 / Role and limits |
|---|---|---|
| [Rigby & Madhusudhan2024](https://arxiv.org/html/2402.12330v1)，§2、§3.2.3、§4.2 | HyRIS默认Fe/硅酸盐/纯水/HHe分层；§4.2明确未显式加入混合包层。/ Differentiated Fe/silicate/water/HHe; no explicit mixed-envelope calculation. | TOI-732 c已有分层对照。Hycean水含量下限是条件结论，不是观测证明必须有水。/ Same-target layered baseline; Hycean bounds are conditional. |
| [Rigby & Madhusudhan2026](https://arxiv.org/html/2511.16722v1)，§2.2–2.3、§3.4 | TOI-270 d，GENESIS/HyRIS；基准包层掺10%质量水；另考察更富水混合包层；密度AVL，热梯度用混合熵信息。/ Baseline 10%-water envelope plus water-richer cases, with mixed-density and thermal treatment. | 最贴近现有结构对照；先取得一个完整输入、原TP数组和目标输出。AQUA与论文水EOS不同，数值差异不能全归bug。/ Useful structural benchmark; exact inputs and EOS alignment are required. |
| [Benneke等2024，作者预印本v1](https://arxiv.org/html/2403.03325v1)，§V、Fig7 | 岩铁内部＋均匀富金属挥发物/HHe包层；把大气组成联系到包层组成。/ Rocky/iron interior plus a homogeneous metal-rich volatile/HHe envelope. | 全混合对照端元；深包层均匀是模型解释的一部分，不是直接观测。/ Fully mixed reference, not a direct observation of the deep envelope. |
| [Gupta等2025](https://doi.org/10.3847/2041-8213/adb631)，Appendix A | 二元H2–H2O相容性与共存曲线。/ Binary H2–water miscibility/coexistence fit. | 局部物理筛查，不是行星结构solver或He三元相图。/ Local screen, not a planet solver or ternary phase diagram. |
| [Piaulet-Ghorayeb等2026 / ATHENAIA](https://doi.org/10.3847/1538-4357/ae64ff)，§II、IV、VII–IX；本次读v3 | 类地岩铁核幔＋均匀对流HHe/H2O包层，辐射对流大气；AVL密度和组成相关绝热梯度；诊断整层是否进入分相区。/ Earth-like refractory interior plus uniform convective envelope coupled to radiative–convective atmosphere; demixing diagnosis. | 优先外部方法基准。主网格Tint25K；v3有限50/75K测试更热，凸显热依赖。未算分相后的完整演化结构。/ Preferred benchmark with strong thermal assumptions; no full post-demixing evolution. |
| [Howard等2025](https://doi.org/10.1051/0004-6361/202556322)，§2、4–5、Appendix B；作者预印本v1 | CEPAM，岩核＋有水成分梯度的H/He/H2O包层，QEOS水；冷却中按所选相图近似重新分配水。/ CEPAM with composition gradients, QEOS and prescribed redistribution during cooling. | 演化/材料重分布参考，非短期必须重做的全部功能；相图与热剖面有不确定性。/ Redistribution reference, not a required wholesale replacement. |
| [Aguichine等2025](https://doi.org/10.3847/1538-4357/add935)，§II.1脚注3；作者预印本v2 | 岩铁内部＋纯水包层/蒸汽大气的耦合演化。/ Coupled steam-world structure and evolution. | 直接热力学诊断来源：旧Mazevet熵值公式有笔误而导数无误，旧AQUA受影响。不能未经版本核对就认定是本地全部问题的根因。/ Direct source for the entropy-value typo; local attribution remains to be tested. |
| [GASTLI / Acuña等2024](https://arxiv.org/html/2406.10032v1)，§2、引言 | 核＋HHe/水代表金属的包层，与大气/演化耦合；初始论文范围约17ME以上。/ Core plus mixed envelope and atmosphere/evolution, originally validated at Neptune mass and above. | 可借鉴质量×组成×热参数网格，但不能直接认证8ME的TOI-732 c。/ Grid design reference; not the first direct low-mass benchmark. |

中：证据等级：上述方法相关章节已核查全文；ATHENAIA正式DOI元数据与作者预印本v3、Howard期刊元数据与预印本v1、Aguichine期刊元数据与预印本v2分别登记。Benneke按arXiv预印本登记，不虚构期刊。没有逐字审计所有参考文献或重新拟合光谱。

EN: Relevant full-text methods were checked. Versioned author PDFs are distinguished from journal metadata. Benneke is recorded as an arXiv preprint. This is not an exhaustive audit or a spectral reanalysis.

## 2. TOI-732 c合适吗 / Is TOI-732 c suitable?

中：我的判断：适合作为物理模型改进后的应用案例，现有观测不支持承诺唯一识别混合状态。[Rigby等2025，§IV.2](https://arxiv.org/html/2512.15844v1#S4.SS2)仍允许Hycean、mini-Neptune与gas dwarf；H2O及CO/CO2的限制不足以直接确定深部。它已有M/R和JWST资料，且本项目已完成来源核查和数值基建，具有应用价值。目标与科学问题必须配套：检验允许结构范围可行，保证发现水或唯一分相边界不可预先承诺。

EN: My assessment: a useful application target for model improvement, but not one for a guaranteed unique mixing diagnosis. Existing mass/radius and JWST constraints leave multiple interior scenarios. The defensible output is a conditional allowed set and model sensitivity.

中：TOI-270 d更适合先作基准：已有直接讨论均匀混合、分相窗口和耦合热结构的论文及公开结果。它也没有被证明具有唯一已知结构。建议“TOI-270 d基准验证→TOI-732 c应用”，而非现在直接更换主目标。若论文只能做一个行星且最优先的是物理方法复现，TOI-270 d可作为与导师讨论的主目标候选。

EN: TOI-270 d is a stronger initial benchmark because published mixed/demixing calculations and data products exist; its deep structure is not uniquely known either. Prefer benchmarking on it before application to TOI-732 c. A final target change requires a scope decision.

## 3. 实际已拿到什么公开基准 / Public benchmark actually inspected

中：[Zenodo18937844](https://doi.org/10.5281/zenodo.18937844)，v1.0.0，7文件114.5kB，逐文件核对官方MD5并记录SHA。三个半径数组均7×19×14；实际质量坐标2.86972662–20ME（不等于网页概略的2.6下限），对应三种Teq336/361/381K情景。混合稳定性数组3×7×15×24，有3393个NaN。没有运行作者脚本或任何solver。

EN: Seven files were downloaded with MD5 and SHA checks. Radius arrays are 7×19×14, actual mass coordinates span 2.86972662–20 Earth masses, and the stability array is 3×7×15×24 with 3393 NaNs. No author script or planet solver was executed.

中：必须保留四个限制：(1) 半径定义在20mbar，我们当前例子为.1bar，不能未经处理直接相减；(2) 低质量平坦半径含作者说明的无效占位，不能当物理解或跨越插值；(3) 分相数组NaN不能当稳定；示范画图脚本把NaN改成绘图值不能作为物理分类；(4) 下载的是结果网格及读图脚本，未核实完整结构solver开源。它们目前是独立趋势/数据基准，不是已经复现的TOI-732 c模型。

EN: Match radius reference pressure; exclude documented placeholder radii; preserve NaNs as unevaluated; do not confuse plotting conventions with physical flags. The release contains result grids and plotting scripts, not a verified complete open-source structural solver. These are external benchmarks, not our model outputs.

## 4. 建议的下一步 / Recommended next step

中：先选一个输入完整的基准，冻结质量、岩铁比例、局部Z与总包层预算、EOS/热数据版本、TP或Tint/照射、半径参考压力和比较量。优先核实本地熵数据是否涉及已发表笔误，区分密度/原生导数与熵值问题。对齐条件后才做一个MAGRATHEA对照单例，再决定是否扩大。原生跨EOS数值差异应先作物理系统差异，不自动判代码错。当前纯铁试验端元不等于ATHENAIA类地核心；本轮不恢复硅酸盐或改EOS。

EN: Freeze a complete benchmark contract, check the local entropy-data version, then compare a single aligned MAGRATHEA case before expansion. Different EOSs create physical systematics; they are not automatically code bugs. No core composition or EOS has been changed in this review.

中：创新范围需要与导师重定：加入混合密度或画分相窗口已有先例。可探索的贡献是独立实现/复核、对当前MAGRATHEA热闭合与边界处理的可验证改进，以及对TOI-732 c条件约束的应用；是否足以构成目标paper，应由具体完成程度和导师判断，不能声称未有人做过。

EN: Novelty must be scoped honestly: mixture densities and demixing-window studies already exist. Independent implementation, validated thermal/boundary improvements and a carefully qualified application are potential contributions, not established novelty claims.
