# 整星接入：同源热／密度路径、组成梯度及有界初始化

基线212c5886d44a647b995f4c8eb65d693019850172；分支research/native-thermal-coupling。DeepSeek生产编码，Codex实验、数据、数学/独立测试与未参与实现的Codex验收。进度只写个人本地`D:/Codex/downloads/toi732c-gradient-search-20261218/PERSONAL_RESEARCH_LOG.md`；本轮不写Zotero/双方交接。用户已明确授权编程所需完整本地源码发送DeepSeek，密钥/凭据不包括在内。

## 现在能做什么

已把之前的混合物热路径真正接回MAGRATHEA，给定质量、铁核和组成剖面后正向求半径。新增平滑水组成梯度及其热梯度/浮力项，完成代表单例和精度检查；也恢复了两个初始试探失败的模型。共9次真实native启动：7次成功、2次失败保留。7次不是7种独立物理情景，包含精度复算和诊断控制。旧网格未重跑，未运行大网格、质量后验或演化。

采用M=8.04M⊕、Fe=.2991、无硅酸盐；测试参考面.1bar/350K，EOS/热处理在1GPa连接。它们是明确规定的测试边界，不是观测RCB或完整大气交付。观测比较区间2.28–2.49R⊕仅作同参考面假设下的比较，不称后验/联合68%或自动当准确transit半径。

| 模型 | R/R⊕ | 全球水质量分数 | 说明 |
|---|---:|---:|---|
| 均匀混合 | 2.2834611124 | .6979000000 | 深部热/密度同源 |
| 均匀，加严且曲线加密 | 2.2834611545 | .6979000000 | 差4.22e−8R⊕ |
| 温和梯度 | 2.2854516720 | .6978999253 | 同预算容差内 |
| 温和梯度，较粗曲线 | 2.2854518622 | .6978999252 | 粗细差1.90e−7R⊕ |
| 较强梯度 | 2.3001067588 | .6978949449 | 目标预算差−5.06e−6，容差1e−5；未单独加严R |
| 新T＋旧密度控制，1000GPa输入 | 2.2694042696 | .6979000000 | 故意不一致的诊断，不作物理方案 |
| 同一控制，700GPa＋改初始化 | 2.2694039775 | .6979000000 | 与前项差−2.92e−7R⊕ |

三种分布代表在本条件模型中都落比较区间；不是完整物理允许区域，不能据此唯一确定真实行星的混合方式。较强梯度只在声明的预算容差内匹配，未声称严格相同预算。

## 构建思路和计算顺序

1. 用同一P/T及当地水质量分数Z查询HHe受控单势和官方2021水EOS。HHe气体内He质量比仍.275。
2. 以固定Z加性G近似构造混合热物性：v=(1−Z)/rho_g+Z/rho_w；cp=(1−Z)cp_g+Zcp_w；alpha=[(1−Z)alpha_g/rho_g+Zalpha_w/rho_w]/v；nabla_ad=alpha*P/(rho*cp)。没有把混合密度套到纯HHe绝热线上。
3. 给定Z(P)，解温度ODE；保存同源联合曲线P→T/rho/Z，再交原native求m/r结构。这是可分离热ODE的消元；若热律依赖m/r/L/opacity或未知边界则需额外耦合。当前闭合不解完整能量通量。
4. 浅部P<1GPa保留原规定TP和HHe/AQUA密度。深部使用每个组成独立计算的联合曲线。T按T–lnP，rho按lnrho–lnP；native每次查询核对T/Z，禁止把曲线用于另一热状态或组成。端点只允许1e−12相对舍入吸附，不作物理外推；不跨接缝插值。
5. 原生四槽质量为{Fe,0,volatile,0}。独立气槽为零不等于HHe总量为零：水/HHe实际库存由∫Zdm及∫(1−Z)dm核算。R在前向计算后才与区间比较。

复用的检查器需要12列schema，因此验收用去掉新增`eos_region`列的确定性视图；原始13列CSV不改。独审核对视图逐字段同一性。旧检查器总thermal未知标签未适配新深部模型，详见新增同源/热/稳定审计；外部TP与接缝的未知仍保留。

## 梯度和稳定性

Z在10–100GPa按logP平滑变化。温和Zout=.9931770186274658、Zin=.9961770186274658；较强Zout=.9745300370474953、Zin=.9995300370474953。先用均匀模型质量分布居中目标预算，再由新结构实际核查，不先假定预算精确匹配。

固定P/T的组成偏导chiZ=∂lnrho/∂Z=rho(v_g−v_w)，delta=alpha*T，B=chiZ/delta*dZ/dlnP；规定nabla_T=nabla_ad+eta*B，eta=.01为本研究热情景参数。归一化Ledoux裕量L=nabla_ad+B−nabla_T=(1−eta)B；密度判据D=delta*L，不能混用L/D数值阈值。eta不是实测输运效率。

热源独立差分192点：chiZ/delta/B相对差约7.72e−11/4.70e−6/4.05e−6，温度ODE中点相对残差2.48e−6。无梯度端点与原混合绝热末温差1.28e−6K；温和热路径粗细末温相对差3.31e−9。

实际整星样本192点均匀分布核查：温和/较强各69个目标稳定、123个分辨率边际，目标已知不稳定0；不是所有保存点的严格连续稳定证明。实际T–lnP插值背景在中性绝热区会产生小导数误差：温和/较强table-L最小约−3.10e−4/−6.13e−4，已明确保留分辨率限制，不把它硬判真实不稳定，也不冒称表逐点稳定。双扩散/完整输运/长期过程未认证。

诊断CSV的chiZ在dZ/dlnP=0时跳过计算而写0占位，不代表真实EOS组成偏导为0；只有乘积B在该区确为0。源EOS差分检查仅对active梯度比较这一列，实际profile审计则独立重算真实偏导。

## 找到并解决的工程问题

原caller只允许10次初始半径试探。有效范围窄时，试探耗尽并不等于模型不存在。现在只改`src/hydro.cpp`一行，find_radius_bracket(...,10)→32；原算法、无效区间屏障、异号判据、EOS和所有精度阈值不改。

8个解析ASAN/UBSAN回归守住窄域、全无效、同号、反斜率、零根、多根和无效洞：窄域10次失败、17次找到有限异号括区。两个真实旧失败分别在13次试探后、用完全同一700GPa输入恢复；没有继续延表/截断/赋假残差。此前控制实验真正计算700→1000GPa尾段后也可初始化，但最终底压仍约635GPa；更深输入不是最终星球必需的证据。

新generic曲线头最初存在每次查询复制全部节点的性能回归，DeepSeek已改为相邻两节点插值。15项解析/异常ASAN测试与源插值复算通过；10万次联合查询零动态分配。该微基准不当整星加速倍数。

## 模型误差和仍未解决的物理

1GPa接点的两套近似EOS仍有约4.1–4.35%的人工密度反转。P/T/m/r连续，但该rho差不是物相跳变。它不因R匹配而得到物理认证；控制backend全旧密度没有实际施加此接缝，其旧metadata中的new/old差只是假想对比，已在check中澄清。

相同新温度下，换密度后R增加.01405684；单独换温度而留旧密度，R减少.01442183；净差仅−.00036499。两效应接近抵消，不能据此称模型等价。此拆分有顺序依赖，不是独立高斯误差项。

源HHe重构保真度仍是上一节点公开的真实偏差，不恢复任意统一1%否决；正热容/压缩率、域、守恒和实际科学影响检查保留。官方2021水源、HHe势/数据身份见[前一热节点](../composition-thermal-path/README.md)。新native接受深部状态对同源EOS抽查误差约2e−8–2.5e−7；源模型偏差与插值/积分误差分开。

沿当前模型采样Gupta原二元代理，未知/冲突分别保存，氦未从结构EOS删除；三元平衡、低温相域、人工接缝及完整大气/通量未闭合。四条较强梯度cheap热/相样本没有已知冲突，未减少需要求结构的点；不能声称预筛已加速本切片。没有公平密参考、连续区域漏检或整体速度证据。也未逐一重跑修复旧历史8个叉。

## 手动构建和运行

WSL/Linux，g++/GSL/Python3；已提供冻结联合曲线，运行native不需DeepSeek或Fortran。发布脚本已在D盘新目录实际编译，程序与验收用cap32程序SHA256完全一致，见evidence/manual-release-verification.json。以下仓库根目录执行，新目录必须D盘：

```bash
repo="$PWD"
build=/mnt/d/Codex/downloads/NEW-native-thermal-build
bash research/native-thermal-coupling/build.sh "$build"
cd "$build/backend"
TOI_DEEP_CURVE="$repo/research/native-thermal-coupling/inputs/uniform-curve.csv" TOI_DENSITY_BACKEND=path "$build/coupled_planet" "$repo/research/native-thermal-coupling/inputs/uniform-profile.csv" "$build/results/NEW-uniform.csv" normal 8.04 .2991 smooth .9957197888429162 .9957197888429162 1000 1000000
TOI_DEEP_CURVE="$repo/research/native-thermal-coupling/inputs/mild-curve.csv" TOI_DENSITY_BACKEND=path "$build/coupled_planet" "$repo/research/native-thermal-coupling/inputs/mild-profile.csv" "$build/results/NEW-mild.csv" normal 8.04 .2991 smooth .9931770186274658 .9961770186274658 100000 1000000
TOI_DEEP_CURVE="$repo/research/native-thermal-coupling/inputs/strong-curve.csv" TOI_DENSITY_BACKEND=path "$build/coupled_planet" "$repo/research/native-thermal-coupling/inputs/strong-profile.csv" "$build/results/NEW-strong.csv" normal 8.04 .2991 smooth .9745300370474953 .9995300370474953 100000 1000000
```

输出拒绝覆盖。CLI依次为TP、结果、精度、M、Fe、shape、Zout、Zin、Plo_bar、Phi_bar。全部内部压力cgs，结果P_GPa；bar→cgs×1e6，cgs→Pa×.1，kg/m³→g/cm³÷1000。默认初始化cap32；原档各个cap10/32版本、源/输入/二进制身份见evidence/cases/receipts，R复现以数值容差而非日志字节相同判断。

热路径生成需要官方2021水Fortran后端，来源/构建见前一热节点。`thermal_gradient.cpp`复用其EOS；编译时加`-Iresearch/composition-thermal-path`及本新build的source路径，链接`libwater21`。其CLI见源文件，nabla_ad输出列始终是真正局部绝热梯度，实际nabla_T/L另存`.thermo.csv`。改热边界、Z形状或eta必须重新生成曲线并核验，不能只改native参数。当前发布driver eta元数据固定.01，只支持这一已声明情景。

## 文件入口与后续

`test_gradient.cpp`组织原生调用与输出；`deep_curve.h`负责单位/联合插值/域检查；`thermal_gradient.cpp`计算组成耦合温度；`source-used.tar.gz`保存精确最终native源（含cap32）；`evidence/`保存7压缩原始剖面、两次失败、验收/身份及限制。图PNG/PDF可直接查看，README和冻结输入足以手动运行；没有密钥、AI响应、原论文或Fortran源码依赖上传。

下一阶段先处理浅部—深部EOS接缝与低温相边界，再扩大总组成/质量及热情景、构建同物理公平搜索参考；不要把本次三点图当完整允许面积或后验。CID手动库、master/run未改；旧未提交thermal-consistency保留。以后阶段记录只在个人本地日志。
