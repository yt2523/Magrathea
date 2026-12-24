# 组成耦合热路径：从局部验证推进到700 GPa

分支research/composition-thermal-path；接续已结项EOS影响小课题467f96449f331f1a4accd519a5d9cb0c6dfd0d64。DeepSeek实现热求解器及受控势拟合器，Codex本地数值调用、参数配置、数据/测试与独立验收。没有新网格；本模块没有完整行星R输出。

## 已经实现什么、计算顺序

**温度由当前混合组成和EOS计算，不再给所有组成硬塞同一条深部TP。** 先给外边界P/T、局部水质量分数Z，再从同一状态的HHe/水热物性构造混合物梯度，沿压力向深处积分。先热后结构适用于给定Z(P)且热律仅依P/T/Z；本次验证均为固定Z。若依赖m/r/L/opacity、未知RCB或质量坐标分布，仍需外循环/额外方程。

本次用固定Z加性Gibbs近似（组分附加混合熵若仅依Z，不改变固定Z的这些导数）：

- v=1/rho=(1−Z)/rho_HHe+Z/rho_water。
- cp=(1−Z)cp_HHe+Zcp_water。
- alpha=[(1−Z)alpha_HHe/rho_HHe+Zalpha_water/rho_water]/v。
- nabla_ad=alpha*P/(rho*cp)，用同一施加压力P。
- dlnT/dlnP=nabla_ad，用RK4积分。每步重新查当前P/T/Z，而非沿纯HHe绝热线。

所有内部量SI；输出P_bar,T_K,Z,rho_kg_m3,cp_J_kg_K,alpha_per_K,nabla_ad。Z=0只查HHe，Z=1只查水。域外带P/T/Z退出，不截断、外推或假造成功结果。

## 实际结果

起点是**TEST暖边界**1GPa、1258.359116298232K，不是观测RCB或完整大气交付。HHe仍含Y=.275。A的均匀Z=.9957197888429162，对应此前Fe/水/HHe=.2991/.6979/.003预算；B的Z=.9907283096100539对应水.6944014722056868/HHe.00649852779431323。但本模块本身没有求m/r，不能说已独立验证整星质量预算。

| 路径及势版本 | 压力终点 | 末温K | 粗/细步长末温相对差 |
|---|---:|---:|---:|
| A，原局部势 | 1.25GPa | 1301.9447922 | 1.15e−8 |
| B，原局部势 | 1.25GPa | 1302.5535114 | 1.92e−8 |
| 纯HHe，原局部势 | 1.25GPa | 1364.0622821 | 2.16e−7 |
| 纯水 | 1.25GPa | 1301.4180897 | 4.44e−15 |
| A，扩域势 | 700GPa | 4004.3428857 | 1.245e−8 |

原局部势向深处试算，在2.19240694GPa、1413.050612K正确报T域外。随后一轮扩域拟合成功，1→700GPa粗/细各657/1312节点；末温差约.00004985K。扩域势是一项新的EOS重构近似，不是单纯延长原表，不能把两势版本的差都归因于积分精度或纯分布效应。

## EOS来源、扩域与误差判断

HHe来自原Y0275 Trho表P/u/s，重构q=a/T，T/rho对数坐标上的C2三次B样条；原HHe成分不改。扩域T794.328–6309.573K、rho79.433–3981.072kg/m³，665训练节点，6个内结点，121个预定seed独立样本。每个样条单元用Bernstein系数正性约束，独立重算cv最小界100.000001J/kg/K，归一化压缩率和P正。源身份见source-identities.json。

| 源保真指标 | P | u | s |
|---|---:|---:|---:|
| 独立121点最大相对差 | 4.858% | 3.844% | 7.435% |
| 独立121点中位相对差 | .3452% | .2971% | .3098% |
| 训练665点最大相对差 | 7.022% | 4.118% | 8.503% |

**这些真实模型误差如实保留，不因超过1%自动终止，也不因温度积分很准便消失。** EOS影响前一小课题已经说明应按科学影响预算判断；本模块尚未给扩域势的整星R/成分误差传播。source fit不是用观测R调参。

水用官方18.08.21单势修正版eoswater21.f。作者原页https://www.ioffe.ru/astro/H2O/index.html，原文件https://www.ioffe.ru/astro/H2O/eoswater21.f，SHA256=`7bf22770d006de16e8c04886c48d1fa9479101e7ee71cf185711536a8b16248b`。旧AQUA跨源拼接不用于本热路径。官方源未附明确再分发许可，原Fortran不重复上传；需要手动从作者取得并核对hash。

## 验收与相检查

两次独立只读验收见evidence/。包括最终源码/二进制/输出身份、原始665训练P/u/s、121独立点未丢且源双线性对照、全cell正性证书，以及仅两项括区配置改变。导出使用全部样条分段点，原生Hermite读表对直接势200点最大相对差8.55e−13。

700GPa路径独立差分：cp从熵温导数、alpha从密度温导数、nabla从熵P/T导数，相对差分别≤2.21e−6/3.42e−6/1.58e−6；沿固定Z熵漂移/cp≤6.62e−7；几何中点ODE残差≤6.59e−6。源模型误差与积分/序列化误差分开报告。

沿新的1312个热路径样本调用原Gupta二元判据：252无分相区、1060允许单相、0已知局部冲突。**这是有限样本的给定二元代理结果**，不是连续全区通过或含He三元平衡。超过实际包层底压的点也不能当实际材料归属；本模块还没有求实际底压。不复用旧规定TP相预筛作为当前热模型硬筛。

当前固定Z绝热闭合不是辐射/传导通量求解；不认证长期混溶、完整稳定性、观测允许面积或搜索提速。

## 手动运行：无AI工具依赖

Linux/WSL，g++、gfortran（另需可用Fortran运行库）。仓库根目录执行。指定新D盘目录，按作者取得并放好已核对的eoswater21.f：

```bash
repo="$PWD"
build=/mnt/d/Codex/downloads/NEW-thermal-path-build
mkdir -p "$build"
# 从作者获得的eoswater21.f放在$build，先核对SHA256。
printf '%s  %s\n' 7bf22770d006de16e8c04886c48d1fa9479101e7ee71cf185711536a8b16248b "$build/eoswater21.f" | sha256sum -c -
gfortran -O2 -shared -fPIC "$build/eoswater21.f" -o "$build/libwater21.so"
g++ -std=c++11 -O2 -Iresearch/composition-thermal-path research/composition-thermal-path/expanded-fit/thermal_probe-expanded-config.cpp -L"$build" -Wl,-rpath,'$ORIGIN' -lwater21 -o "$build/thermal_probe"
"$build/thermal_probe" "$repo/research/composition-thermal-path/expanded-fit/expanded-hhe-potential.txt" 1000000000 1258.359116298232 700000000000 .9957197888429162 .005 "$build/NEW-deep-A.csv" NEW-A
```

CLI次序：势表、起始P(Pa)、起始T(K)、终P(Pa)、Z、dlnP、输出CSV、新标签。输出存在拒绝覆盖。正常成功标记THERMAL_PATH_COMPUTED_NOT_PLANET_OR_PHASE_CERTIFIED。要复核原局部8例，编译本模块根thermal_probe.cpp并用controlled-hhe-potential.txt、终P1250000000。

提供的配置源复用同一DeepSeek算法，扩域版只把HHe rho上括区199.526改3981.072、水rho上括区1600改6000kg/m³；公式/容差不变，独立diff已验收。文件虽有配置重复，但保留了已运行身份。拟合调用与作图仅本机数值组织；私有AI响应/密钥/完整旧研究文件不作为运行依赖。

## 下一步

把当前热路径与同源混合密度一起接回整星，处理大气→深部接点及所需全域；先同预算代表单例与精度，再加入组成梯度热模型和物理反馈扫描。质量预算、稳定性、实际局部相检查随真实结构复核。CID手动库、master/run、未提交thermal-consistency均未改。唯一共享交接VDGBVMRW，个人详记保持原入口。
