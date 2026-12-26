# 接点科学影响与条件搜索比较

research/join-impact-search，原物理基线be6c8ee。**Stage1完成并独立验收；Stage2运行中，尚无效率结论。第三项RCE气内循环不做。**

## 已实现与结果

固定M=8.04M⊕、Fe=.2991、气体内He=.275；改连接压0.8/1/1.25GPa，原EOS/solver不改。每例用该接点原规定TP温度重新算深部组成耦合热路径，再正向求R。实际总水气量积分检查，少量气量扰动量化库存/组成效应，不用观测R调EOS。

11次新整星均数值验收通过（6接点、4气量响应、1曲线加密）；旧1GPa结果复用。max接点dR=.001180188R⊕；固定R气量局部修正可达.00025123，即整星.30%→约.325%，相对气量8.37%。预算一阶校正后，温和/强梯度相对均匀信号变化约.934%/.922%；强加密dR1.27124e-6。

同P/T接点比容差主要来自水来源变化，1GPa贡献约91.1–98.4%。并未宣称接缝已经修复/是真相变，也不作完整相、连续全稳定、输运或组成后验认证。只支持固定join条件粗搜索比较，不把局部接点幅度外推为全域误差界。uniform旧原生输入与当前热回放有极小离散差，不能称字节同一；见evidence/WARMSTART-NOTE.md。

[完整报告](STAGE1-REPORT.md) · [对照图](stage1-impact.png) · [独立验收](evidence/stage1-independent-review.json)。

## 最小架构与代码

DeepSeek生产实现，Codex独立数学/数据验收。study_runner.py负责已有热/native调用及单位/身份/防覆盖；feedback_select.py是纯选点器，保留全局3×3和4中心，按边界/UNKNOWN/物理状态/曲率加点；inventory_correction.py按实际库存平移Z端点，不改幅度、不裁切、不用R；prepare_search.py复用原Gupta与候选自身必含压力证明。query_join.cpp仅同状态局部EOS对照。test_*与check_results.py是独立验收。

未验收的大自动controller、原始AI响应、密钥、原论文/水Fortran源码不发布。调度器默认本项目固定D盘环境；物理手动运行不需AI工具链。当前inputs含11个冻结例，evidence含压缩原始13列输出、源身份/实际检查/旧失败验收。

## 手动计算冻结单例

WSL/Linux，g++/GSL/Python3。仓库根目录，复用已验收父构建；新目录必须D盘且不存在。冻结曲线native无需DeepSeek/Fortran：

    repo="$PWD"
    build=/mnt/d/Codex/downloads/NEW-join-impact-native
    bash research/native-thermal-coupling/build.sh "$build"
    cd "$build/backend"
    case="$repo/research/join-impact-search/inputs/uniform_j0p8"
    TOI_DEEP_CURVE="$case/thermal.csv" TOI_DENSITY_BACKEND=path "$build/coupled_planet" "$case/profile.csv" "$build/results/NEW-case.csv" normal 8.04 .2991 smooth .9957197888429162 .9957197888429162 100000 1000000

此例R约2.2822809243R⊕，用数值容差比较；其他冻结例按case.json的Z/精度输入，压力CLI是bar。输出拒绝覆盖。生成新热路径需官方water21后端，来源与构建见[父热节点](../composition-thermal-path/README.md)。不能把另一组成的冻结热曲线拿来用。

## 第二步进度与约束

同模型同两历史起点，5×5 seedgas×beta，加4非网格验证；先真实自适应计算再增量补齐密参考。25廉价热路径已准备，本切片0预拒绝，不能说物理预筛已节省调用。原生试探失败/预算未闭合/相未知/不匹配分别保留。所有初始化、失败、校正重算与检查计成本；密参考工作成本重建不叫独立测得的总墙时加速。冻结协议见evidence/SEARCH-PROTOCOL.md。

全部新文件D盘，master/run/CID手动库不动。阶段只记本地个人日志D:/Codex/downloads/toi732c-gradient-search-20261218/PERSONAL_RESEARCH_LOG.md，不写Zotero/双方交接。
