# TOI-732 c：分层／均匀水-H/He 混合配对测试

2026-11-29；基线 `8d13e51`；分支 `research/water-hhe-mixing`。DeepSeek编码；Codex制定测试、执行与绘图；未参与实现的Codex独立验收。共享进度只更新 [Zotero唯一交接](https://www.zotero.org/groups/6595176/items/VDGBVMRW)。

**条件数值比较通过；严格熵一致性未通过；均匀混合的物理稳定性未验证。** 不能称物理模型已验收或据此发布混合组成反演。本轮在单例与图后停止，无网格、热情景扫描、观测拟合、opacity调整或历史实验重跑。方案见 [plan.md](plan.md)。

![配对结果](layering-effect.png)

## 结果及含义

|结构|M/M⊕|Fe全局质量分数|H₂O全局质量分数|H/He全局质量分数|加严后R/R⊕|
|---|---:|---:|---:|---:|---:|
|A：铁核＋独立水层＋H/He|8.04|.2991|.6979|.0030|2.524987589577|
|B：相同铁核＋均匀混合包层|8.04|.2991|.6979|.0030|2.283826352039|

B小0.241161237538 R⊕（9.550987%）。正常／加严各一对，共4次真实原生计算，只有一个组成配方。加严同时把TP的lnP步长.01减为.005、ODE/拼接阈值收紧；两模型相对半径变化2.11e-8和4.52e-7，未独立分离TP与ODE误差。

观测比较区间沿用2.28..2.49 R⊕（Bonfanti2024，R=2.39 +.10/−.11；[DOI](https://doi.org/10.1051/0004-6361/202348180)）。本例B进入比较框、A在框外；只表示固定M及测试TP下的半径比较，未传播M误差、未构造后验或挑选最优组成。R观测没有作为积分边界或求解目标。

## 原理及最小实现

复用原生 `fitting_method`、铁相选择器、AQUA水密度和Chabrier–Debras Y=.275 H/He密度，不改纯物质EOS公式。由质量积分结构：`dr/dm=1/(4πr²ρ)`、`dP/dm=−Gm/(4πr⁴)`，最后得到R。

A四槽质量为8.04×(.2991,0,.6979,.003)；B为8.04×(.2991,0,0,.7009)。B的水并入第4槽，不能把第3槽为0解释成无水。实际Fe、水、H/He质量分别2.404764、5.611116、.02412 M⊕。B包层内水分数 `Z=.6979/.7009=.9957197888429162`，不同于全行星水分数.6979。

同一(P,T)下，加性体积给出：

`1/ρmix=(1−Z)/ρHHe+Z/ρwater`。

推导是总体积`V=Σm_i/ρ_i`除以包层质量；不是密度的算术平均。它没有提供混合相图或证明互溶。[密度剖面对照](density-effect.png)显示本例外部轻气体分布改变了半径。

`src/thermo_grid.h`读取原始热数据：HHe的 `cp=S*(∂lnS/∂lnT)_P`，S从MJ/kg/K乘1e6变J/kg/K；水的 `cp=(∂S/∂lnT)_P` 来自lnP–lnT单元的双线性熵导数。水的四角相ID不同则拒绝热查询，不跨相补假cp。原HHe表的非正cp节点保留，但涉及它们的查询单元拒绝。

`src/volatile_mixture.h`使用明确声明的近似：

`g_mix=[(1−Z)cp_HHe*g_HHe+Z*cp_water*g_water]/[(1−Z)cp_HHe+Z*cp_water]`。

g为原生`dT/dP`，单位K/GPa。Z=0/1直接返回存在材料的原生密度、梯度，不查询缺席材料、不要求热文件存在。中间比例不能直接按质量平均梯度。

只有纯物质g与其熵导数一致时，上式才等价于Rigby式的 `∇mix=−Σz_i S_(lnP,i)/Σz_i S_(lnT,i)`。本轮发现此前提不成立。**代码执行了声明的近似，不等于完成热力学一致性认证。** 未加入混合物的非理想过剩体积／熵、相平衡或溶解模型。

`tools/extend_mixture_tp.cpp`是显式前处理器：原示范TP400节点和字节不变，在末节点10000bar/T1258.359116K后，以RK4计算 `dT/dlnP=(P_cgs/1e10)*g_mix`。每级及接受点检查域、密度和梯度；不钳制、外推EOS或切理想气体。续至1e7bar，普通/细步长末温5314.2962/5314.2974K；两插值曲线在节点并集最大相对温差2.7114e-6。接点是规定值，不是RCB；保持T连续，未认证斜率连续。

`TPProfile::set_include_water(true)`让同一TP约束水、气两槽；默认仍只有气槽，核心不强设TP。本轮只认证常量AQUA／混合选择器、拟合质量点在Fe内的路径：Mfit1.608 M⊕、Fe质量2.404764 M⊕。水内拟合点及一般水相选择器未获完整投影认证，不能直接扩大用途。旧`gas_base_*`字段会累积整个volatile域；报告另从保存状态算纯HHe气底，B没有独立纯HHe气底。

两结构整个volatile域使用同一曲线，也使用同一接续。因此A深部是人为规定TP，不能称A自身绝热线。P_surface=.1bar、T_surface350K均为测试边界，未作为正式大气交付或已测P_ref；本轮没有调用PICASO。

## 未通过：熵一致性

![热力学差异](thermal-identity-check.png)

沿接续路径，HHe原生梯度与熵导数有45个接受节点符号不同，最大绝对∇差.15138；水的最大差.69505，混合后差.68086。在约57.397GPa、2395.208K，水原生∇=.151213，局部熵导数给.846261。cp为正不代表熵一致。这些差异不是可忽略舍入误差。

HHe表梯度存在裁剪；AQUA熵导数与原生梯度的来源/拼接需要继续定位，尚未查明全部成因。下一步应核对AQUA源EOS拼接及一致的混合热力学闭合，再决定后续模型。本轮不换另一个热方案掩盖失败。固定规定T(P)的分布比较可以保留，不能据此认证严格绝热、真实RCB或均匀混合稳定性。

## 原始数据及入口失误

- HHe热表：Chabrier & Debras2021 `TABLEEOS_2021_TP_Y0275_v1`，[作者原始包](http://perso.ens-lyon.fr/gilles.chabrier/DirEOS/DirEOS2021.tar.gz)，53361行，含S和log熵导数；原README提醒低温高压物态和数值缺陷。矩形域不等于物理域。
- 水热表：Haldemann等2020 [AQUA官方仓库](https://github.com/mnijh/AQUA)，`aqua_eos_pt_v1_0.dat`，328993行；[论文](https://doi.org/10.1051/0004-6361/202038367)。
- 原生四列表：`tabulated/ChabrierHHe0275.txt`、`tabulated/AQUA.txt`。实际文件SHA见`evidence/source-inventory.json`；大热表、论文和私有模型调用记录不进Git。

本轮驱动最初误用了完整AQUA文件，未复用既有公共温度轴backend。独立检查发现高温行不是全局共同坐标。全部793个压力块的前270节点（最高48978K）与版本化 `input/toi732c-test/aqua-commonaxis.txt.gz` 的P/T/ρ/g逐个完全相同；本轮所有保存状态使用的每个插值单元均核对真实坐标和独立密度，通过。本轮TP最高5314.30K。保留结果和实际来源，不认证未访问高温单元，也未做全部试探调用在干净backend中的逐调用重放。

后续必须按下列命令使用公共轴子表，原始表不改。隔离backend的28项EOS/接口检查另通过，不属于额外行星计算。见 `aqua-used-domain-proof.json` 和独立审阅结论。

## Data_explanation / Graph_explanation

独立Codex再次只读核对4模型共266375行：质量预算、中心/表面、质量/半径/压力排序、相ID与质量区间、同TP、独立浮点轴双线性密度及AVL、R/P/T拼接、严格表域和容差。最大独立volatile密度/TP相对误差≤8.89e-16，表域拒绝计数0。正常拼接残差≤5.0e-6，加严≤2.41e-8。日志中的无效`TP_INIT_TRIAL`为保留原因的求根试探，无假残差，不代表终态失败。

- `summary.csv`：4条真实结果，分别列数值、熵一致性、均匀相平衡状态。
- `cases/*/model.csv.gz`：完整原始保存状态，非抽样。R/M为地球单位、P为GPa、ρ为g/cm³、T为K。`rho_recomputed`为原生复算，独立表/AVL复算在checker中；核心的`T_prescribed`列只占位为实际核心T。
- 同目录meta/attempt/stdout/stderr：预算、拼接两侧值、查询计数、容差、二进制和TP哈希、退出记录。
- `inputs/`：示范TP、两种步长的同一规定TP、热诊断；不是观测TP。
- `evidence/`：28项EOS/作用域、38项原有TP、界面回归、10项工具负例/端点、独立复算和失败门槛。
- `driver/`：固定配方单例入口，不需AI账号，不是网格入口。

主图展示预算、R差、质量分布与共同TP；密度图展示轻气体分布；热图展示熵一致性失败。PNG供讨论，PDF可导出。不能由两点画组成可信面积，观测框也不是联合概率区。

## 手动编译与检查（WSL，已有g++/GSL）

从仓库根执行。新目录必须不存在；以下只编译和执行EOS单元检查，不自动启动四模型：

```bash
REPO="$PWD"
TASK="$REPO/research/water-hhe-mixing"
RUN_DIR=/mnt/d/Codex/downloads/my-mixture-test
[ ! -e "$RUN_DIR" ] || exit 1
mkdir -p "$RUN_DIR/backend" "$RUN_DIR/build" "$RUN_DIR/unit"
cp -a "$REPO/tabulated" "$RUN_DIR/backend/"
gzip -dc "$REPO/input/toi732c-test/aqua-commonaxis.txt.gz" > "$RUN_DIR/backend/tabulated/AQUA.txt"
g++ -std=c++11 -O2 -Isrc -I"$TASK/driver" "$TASK/driver/test_pair.cpp" "$TASK/driver/globals.cpp" src/EOS.cpp src/EOSlist.cpp src/phase.cpp src/hydro.cpp src/tp_profile.cpp src/tp_stepper.cpp -lgsl -lgslcblas -lm -o "$RUN_DIR/build/pair"
g++ -std=c++11 -O2 -Isrc tests/test_volatile_mixture.cpp "$TASK/driver/globals.cpp" src/EOS.cpp src/tp_profile.cpp -lgsl -lgslcblas -lm -o "$RUN_DIR/build/test_mix"
g++ -std=c++11 -O2 -Isrc tools/extend_mixture_tp.cpp "$TASK/driver/globals.cpp" src/EOS.cpp src/tp_profile.cpp -lgsl -lgslcblas -lm -o "$RUN_DIR/build/extend_tp"
cd "$RUN_DIR/backend"
"$RUN_DIR/build/test_mix" "$RUN_DIR/unit"
```

复核已有结果，不启动solver（Python需NumPy）；另存图需Matplotlib：

```bash
python3 "$TASK/check_outputs.py"
MPLCONFIGDIR=/mnt/d/Codex/tmp/mpl-mixture python3 "$TASK/plot_effect.py" "$RUN_DIR/replotted"
```

本机原始热文件如下；其它机器从官方来源取得同版本、核对SHA，再设置路径：

```bash
HHE_RAW=/mnt/d/Codex/downloads/toi732c-mixture-endmembers-20261129/literature/TABLEEOS_2021_TP_Y0275_v1
AQUA_RAW=/mnt/d/Codex/downloads/toi732c-composition-constraints-20261112/literature/aqua_eos_pt_v1_0.dat
# 可选：生成新TP，仅EOS前处理，不是行星扫描。
"$RUN_DIR/build/extend_tp" "$TASK/inputs/profile-original.csv" "$RUN_DIR/new-tp.csv" 10000000 .005 .9957197888429162 "$HHE_RAW" "$AQUA_RAW"
# 人工选择A或B；每条启动一次真实模型，已有输出拒绝覆盖。
"$RUN_DIR/build/pair" layered "$TASK/inputs/common-tp-fine.csv" "$RUN_DIR/layered.csv" "$HHE_RAW" "$AQUA_RAW" tight
"$RUN_DIR/build/pair" mixed "$TASK/inputs/common-tp-fine.csv" "$RUN_DIR/mixed.csv" "$HHE_RAW" "$AQUA_RAW" tight
```

接续参数：`input.csv output.csv Pmax_bar max_dlnP Z rawHHe rawAQUA`。单例：`layered|mixed TP output rawHHe rawAQUA normal|tight`。配方固定，不能因入口可运行就自动扫描。

English: Conditional matched-budget numerics pass; the entropy-consistency gate fails substantially. One imposed T(P) is shared by both structures. Homogeneous AVL density is not miscibility certification. No composition/thermal scan was performed; the manual release repository was untouched.

原始计算源码字节快照另存 `evidence/scientific-source.tar.gz`，避免Git换行转换造成来源SHA歧义；task目录用`.gitattributes`保留归档字节。该快照不含大表、凭据或AI工具。

## Zotero归档回执

已写入[唯一交接](https://www.zotero.org/groups/6595176/items/VDGBVMRW)，2026-11-29署名Codex，保留原文。输入、输出、图均按同名科研任务分类，无按运行次数建目录。

- [输入与来源索引](https://www.zotero.org/groups/6595176/items/ZZPVDI4C)
- [结果及图表说明](https://www.zotero.org/groups/6595176/items/Q8NS8FE9)
- 6个stored附件MD5与分类回读通过；keys见[zotero-delivery.json](zotero-delivery.json)。科学代码/结果固定版本为6f6d0dc；后续此回执提交仅增加交付索引。
