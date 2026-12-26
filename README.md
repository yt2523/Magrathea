Current branch research/join-impact-search: Stage1 join-impact and Stage2 finite conditional search benchmark independently accepted; RCE feedback not performed. [Results, principles, manual example](research/join-impact-search/README.md).

Current branch research/native-thermal-coupling: forward native models with same-source deep thermal/density curves, smooth composition gradients and bounded initialization32. See [principles, checked results and manual commands](research/native-thermal-coupling/README.md). Personal progress is local-only; no Zotero/shared-handoff updates.

Current branch research/composition-thermal-path: composition-coupled thermal ODE now computes to700GPa; local/deep independent checks pass. See [principles, data and manual run](research/composition-thermal-path/README.md). Whole-planet coupling is next.

> **Current branch: `research/eos-impact`.** Completed 13 real forward sensitivity solves: quantify the radius impact of H/He density and imposed thermal-gradient perturbations. [Results, assumptions, revised acceptance and manual commands](research/eos-impact/README.md). This closes the sensitivity subtask, not the complete thermal model. Earlier milestones are preserved.

> **Current branch: `research/phase-prescreen` (2026-12-18).** Conservative phase checks before a full planet solve, conditional on the radius cap and the adopted binary single-phase criterion. See [proof, manual commands and limits](research/phase-prescreen/README.md) and [final acceptance](research/phase-prescreen/evidence/acceptance-final.json). Strict archive replay: three pre-rejections, one actual profile recheck, zero new real native solves. Unknown is not a pass or a rejection; no speedup factor is established. Earlier milestones below are preserved.

> **Current branch: `research/composition-gradient` (2026-12-18).** Static water/HHe composition gradients and a real model–physics-check–next-point loop. Start with [the branch module README](research/composition-gradient/README.md), [results and limits](research/composition-gradient/evidence/RESULTS.md), and [the figure](research/composition-gradient/gradient-pilot.png). This is a prescribed-TP conditional milestone; thermal closure/helium remain unknown, and no search-speed advantage is established. Earlier workflow documentation below is preserved.

## Current experimental branch: water / mixture / atmosphere

`research/water-mix-atmosphere` adds one prescribed four-layer forward case, independently verified at two precision settings. **Numerics pass; physical phase-equilibrium boundaries are not certified.** See [purpose, equations, results, limitations and manual build commands](research/water-mix-atmosphere/README.md). This is the yt2523 development repository; the CID manual-release repository is unchanged. Shared progress stays in the single linked Zotero note.

# 当前开发任务：水／HHe混合端元（2026-11-29）

**条件数值对照通过；严格熵一致性未通过；均匀相平衡未验证。** 相同M、铁／水／HHe预算和规定TP下，分层R=2.524987590、混合R=2.283826352 R⊕，差9.55%。已在4次单例后停止，无新网格。DeepSeek编码、Codex独立验收。

[原理、局限及手动运行命令](research/water-hhe-mixing/README.md) · [结果图](research/water-hhe-mixing/layering-effect.png) · [熵一致性失败诊断](research/water-hhe-mixing/thermal-identity-check.png)

分支research/water-hhe-mixing，基线8d13e51；开发归档目标yt2523，CID手动库/master/run未改。进度仍只记[唯一Zotero交接](https://www.zotero.org/groups/6595176/items/VDGBVMRW)。下方为此前历史说明。

---

> 项目协作先读唯一Zotero交接：[TOI-732 c 输入与 TP 交付核查](https://www.zotero.org/groups/6595176/items/VDGBVMRW)，再读[统一规则](docs/workflow/YEAR4_PROJECT_RULES.md)。以后进度按日期追加该条，目录按任务复用；DeepSeek仅每日共享100次，无项目累计总cap。以下为已完成科研交付的概览，不能自动重开实验。

# TOI-732 c：有水与两种无水粗组成约束

2026-11-13交付，可重复运行的开发版。**当前350K/.1bar/100bar测试热结构下，有水、铁＋硅酸盐＋气体、纯铁＋气体均有真实匹配点；不能说必须含水。** 正式TP/气候结构与组成后验尚未完成。

[手动运行指南](docs/TOI732C_RUN_GUIDE.md) · [结果、方程与问题解释](research/composition-constraints-20261112/delivery/README.md) · [协作交接](research/composition-constraints-20261112/delivery/HANDOFF.md)

三个质量7.56/8.04/8.54 M⊕分别正向计算m_i=f_iM，再比较观测R；没有把观测半径强设成计算结果。175次扫描/验证模型通过独立保存状态审核（170542行、最大密度误差1.36e-7），最终150点插值＋25点验证分开。6个新局部中心线误差≤.00311R⊕；边缘仍有.01142，不声称整片面积精度、物理认证或后验。

![有水/无水气体比例粗约束](research/composition-constraints-20261112/delivery/figures/gas-fractions.png)

[三元图](research/composition-constraints-20261112/delivery/figures/ternary.png) · [质量切片图](research/composition-constraints-20261112/delivery/figures/mass-slices.png)，均有同名PDF。蓝色是中心质量的半径比较带，橙色是三质量条件包络；白色未评估不等于物理排除。

运行入口只有run/{scan_compositions,execute_scan,plot_compositions}.py，复用C++主程序，不需AI API。前两者只用Python标准库，绘图用NumPy/Matplotlib/SciPy。输入模板和精确AQUA子表在input/toi732c-test，原始大表不改。DeepSeek编程，Codex定义验收和执行，独立Codex核验。

根src已合入有外部TP时的有限域半径初始化修复；短TP仍拒绝，不外推/截断表。本轮网格使用无外部TP的统一真实H/He等温-绝热近似。详见[TP修复证据](research/composition-constraints-20261112/stageB/README.md)。

开发与新猜想只在yt2523/Magrathea的research/composition-constraints-20261112。cid02399021手动仓库及master/run本轮未动。原始结果按新目录归档，保留旧失败。204次任务启动中199模型、5旧失败；该科研任务DeepSeek历史43次已记账；当前执行每日100共享规则，无项目总上限。**本轮计算已停止**，不因为剩余额度自动补扫。

English: coarse conditional delivery, not a posterior. Wet and both dry controls have real native matches. Three mass knots propagate conditional sensitivity; local centreline checks pass, full-area edges remain approximate. Follow run guide and handoff before changes. Preserve all old bytes; never silently change TP, EOS or interpolation assumptions.

[Zotero归档与回执](research/composition-constraints-20261112/delivery/zotero-delivery.json)：输入、数值摘要和图已分流到对应新子目录，三个stored附件MD5验证通过。
