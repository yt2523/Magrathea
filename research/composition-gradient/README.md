# TOI-732 c：静态水／HHe组成梯度与物理反馈搜索

2026-12-18，基线86bcfec；分支research/composition-gradient。DeepSeek编写梯度C++与Python生产逻辑；Codex制定合同、机械接入、执行、独立复算与验收。原MAGRATHEA积分器、两张密度EOS和规定TP未改公式。

这是静态候选试验：输入总质量、铁核比例和局部组成函数，先正向计算半径，再比较观测和相条件。计算不需要形成历史或演化轨迹。**规定测试TP不是自洽混合绝热线；氦、混合热闭合及完整Ledoux稳定仍未知，输出不能称完整物理允许区。**

## 组成模型和守恒

Plo/Phi在输入中用bar，内部压力用dyn/cm²，CSV输出GPa；1GPa=10000bar。Z是包层当地水质量分数，不是水摩尔分数；HHe内部Y=.275。令u=ln(P/Plo)/ln(Phi/Plo)：

- P<=Plo：Z=Zout；P>=Phi：Z=Zin。
- 线性过渡：Z=Zout+(Zin-Zout)u。
- 平滑过渡：Z=Zout+(Zin-Zout)(3u²-2u³)。

约束0<=Zout<=Zin<=1，0<Plo<Phi。它们是参数少的候选函数，不是推导出的真实水分布。端部平台可在实际包层P范围之外而消失；零梯度回到均匀混合。质量坐标分段线性是另一个可选方案，但需要质量感知EOS接口，本节点未实现。

每次ODE密度查询、接受态及输出重算都用当地Z(P)：1/rho=(1-Z)/rho_HHe(P,T)+Z/rho_water(P,T)。占位的半水半气质量数只用来安排一个总包层槽位，不进入实际密度或总物质预算。

**总水/HHe是派生输出：** Mwater=∫envelope Z(P(m))dm，MHHe=Menvelope-Mwater。不能同时声称它等于旧固定W/G；不同梯度候选的总水量可能不同。本试验M=8.04M地球、Fe=.2991，其余预算由结果积分；pool支持每个候选另给M/Fe，但本轮未扫描质量不确定性。

## 检查与反馈

检查器分别保存数值结果、观测半径比较、逐点Gupta二元相判据和UNKNOWN。Gupta水氢摩尔转换先剔除He质量，不能认证三元平衡。逐保存点及区间中点检查；平滑过渡不绕过两相区。这里只有真实铁核/包层界面，数值转折不是额外相界面。

先算初始点；发现已知相冲突后，在同内端Z下选择较小组成幅度的未算候选；每隔一次自适应选择强制探索参数空间。UNKNOWN不作冲突，单点失败不删除其他区域。这是有限候选池上的最小启发闭环，不是连续可行面积的证明。

元数据拟合检查使用原生内外解的R/P/T残差；观测R仅在结果后比较。单位、零质量层、材料身份、TP/EOS域、保存值、预算求积与梯度解析均有检查。质量网格上的几何平均压力求积是启发诊断，不称严格Simpson；独立质量坐标求积及同参数加严另存证据。

## 手动构建及运行

需要WSL/Linux、g++、GSL开发库及Python3标准库。NumPy/Matplotlib只用于独立科学分析和画图。无需AI插件、API或凭据。以下从仓库根目录运行，输出目录必须新建，不能复用已冻结目录：

```bash
bash research/composition-gradient/build.sh /mnt/d/Codex/downloads/NEW-gradient-build
python3 -B research/composition-gradient/feedback_loop.py --pool research/composition-gradient/inputs/pool.json --out /mnt/d/Codex/downloads/NEW-gradient-build/campaign --binary /mnt/d/Codex/downloads/NEW-gradient-build/gradient_planet --profile /mnt/d/Codex/downloads/NEW-gradient-build/profile.csv --backend /mnt/d/Codex/downloads/NEW-gradient-build/backend --checker research/composition-gradient/gradient_check.py --gupta research/allocation-search/gupta_boundary.py --steps 4 --timeout 420
```

该控制器不恢复旧目录：它会拒绝覆盖。每个候选先检查Plo/Phi在提供的TP节点内；输入文件保留了原1782节点并在梯度范围加节点，T–lnP函数保持在舍入精度内一致，不外推或截断。原始stdout/stderr、失败、输入身份、选择原因和未探索ID均保留。batch退出0只说明流程完成，不说明每个候选通过或物理成立。

单例二进制接口：`gradient_planet profile.csv OUT.csv normal|tight Mearth Fe linear|smooth Zout Zin Plo_bar Phi_bar`。CSV字段i,R_earth,P_GPa,M_earth,rho_gcm3,T_K,material,phase_id,rho_recomputed,T_prescribed,Z,dZ_dlnP；元数据是OUT.csv.meta.csv无表头key,value。输出拒绝覆盖。固定测试外边界.1bar/350K，TP以100bar为规定热分界，不是推导/观测RCB。

## 证据与边界

本轮真实点、计时、相状态和精度见evidence/RESULTS.md及summary/逐例证据；SYNTHETIC/MOCK只用于控制器/破坏验收，不混入科学结果。没有密网格参考、边界漏检评估或相同任务的ATHENAIA计时比较，因此没有加速结论。

完整静态认证仍需要混合热力学一致性、相图域外/氦条件和完整浮力判断。本节点独立冻结当地Z计算EOS偏导及组成浮力项，未把动态Z(P)带进固定组成偏导；单调重元素梯度本身不等于完整Ledoux稳定。

[文献依据与相图选择](RESEARCH_BASIS.md)。Morf & Helled、Rigby、ATHENAIA已有静态混合/梯度工作；本项目不声称首次考虑它们。Gupta与Howard不同相图不静默替换。

[唯一共享交接](https://www.zotero.org/groups/6595176/items/VDGBVMRW)只同步大节点。详细个人记录：D:/Codex/downloads/toi732c-gradient-search-20261218/PERSONAL_RESEARCH_LOG.md。新窗口先读最近共享节点及该个人MD，不自动重跑历史实验。

工程范围：当前原生拟合点须在铁核内，Fe>.20001；低铁比例属于未支持域，不能判物理不可能。全部新结果限规定测试热结构。
