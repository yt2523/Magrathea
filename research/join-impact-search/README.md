# 接点科学影响与条件搜索比较

research/join-impact-search，原物理基线be6c8ee。**Stage1与Stage2已完成独立验收；仅为固定模型有限切片基准，第三项RCE气内循环不做。**

## 已实现与结果

固定M=8.04M⊕、Fe=.2991、气体内He=.275；改连接压0.8/1/1.25GPa，原EOS/solver不改。每例用该接点原规定TP温度重新算深部组成耦合热路径，再正向求R。实际总水气量积分检查，少量气量扰动量化库存/组成效应，不用观测R调EOS。

11次新整星均数值验收通过（6接点、4气量响应、1曲线加密）；旧1GPa结果复用。max接点dR=.001180188R⊕；固定R气量局部修正可达.00025123，即整星.30%→约.325%，相对气量8.37%。预算一阶校正后，温和/强梯度相对均匀信号变化约.934%/.922%；强加密dR1.27124e-6。

同P/T接点比容差主要来自水来源变化，1GPa贡献约91.1–98.4%。并未宣称接缝已经修复/是真相变，也不作完整相、连续全稳定、输运或组成后验认证。只支持固定join条件粗搜索比较，不把局部接点幅度外推为全域误差界。uniform旧原生输入与当前热回放有极小离散差，不能称字节同一；见evidence/WARMSTART-NOTE.md。

[完整报告](STAGE1-REPORT.md) · [对照图](stage1-impact.png) · [独立验收](evidence/stage1-independent-review.json)。

## 最小架构与代码

DeepSeek生产实现，Codex独立数学/数据验收。study_runner.py负责已有热/native调用及单位/身份/防覆盖；feedback_select.py是纯选点器，保留全局3×3和4中心，按边界/UNKNOWN/物理状态/曲率加点；inventory_correction.py按实际库存平移Z端点，不改幅度、不裁切、不用R；prepare_search.py复用原Gupta与候选自身必含压力证明。query_join.cpp仅同状态局部EOS对照。test_*与check_results.py是独立验收。

未验收的大自动controller、原始AI响应、密钥、原论文/水Fortran源码不发布。调度器默认本项目固定D盘环境；物理手动运行不需AI工具链。当前inputs含59条冻结输入（包括热回放、校正与边界诊断），evidence含压缩原始13列输出、源身份/实际检查/旧失败验收。

## 手动计算冻结单例

WSL/Linux，g++/GSL/Python3。仓库根目录，复用已验收父构建；新目录必须D盘且不存在。冻结曲线native无需DeepSeek/Fortran：

    repo="$PWD"
    build=/mnt/d/Codex/downloads/NEW-join-impact-native
    bash research/native-thermal-coupling/build.sh "$build"
    cd "$build/backend"
    case="$repo/research/join-impact-search/inputs/uniform_j0p8"
    TOI_DEEP_CURVE="$case/thermal.csv" TOI_DENSITY_BACKEND=path "$build/coupled_planet" "$case/profile.csv" "$build/results/NEW-case.csv" normal 8.04 .2991 smooth .9957197888429162 .9957197888429162 100000 1000000

此例R约2.2822809243R⊕，用数值容差比较；其他冻结例按case.json的Z/精度输入，压力CLI是bar。输出拒绝覆盖。生成新热路径需官方water21后端，来源与构建见[父热节点](../composition-thermal-path/README.md)。不能把另一组成的冻结热曲线拿来用。

## 第二步结果与范围

固定M/Fe，目标气体总量g×梯度beta的5×5切片：双方共同warm2，自适应新算18位置、普通参考新算23；库存校正也计后26对35次native，少25.71%。全部25条热路径前置开销双方均计；累计任务墙时工作量3411.46/4500.48秒。参考使用同一新算池增量补齐，因此不是两次独立端到端速度实验。

省略5点的预测最大误差5.38677e−6R地球；四个预定非网格验证点另6次native（含2校正），最大误差.000333366<事先目标.001。完整25格分类一致，23IN/2BELOW；只有5格是新预测验证，另20本来共享观测。2.49上边界未被本域包住，不是完整连续允许面积/后验。此切片0相预筛拒绝，收益来自边界/曲率反馈，不能归功于相预筛。

另2次近边界诊断不计选点成绩：同Z端点的grid_g0_b2在join.8/1/1.25GPa得到2.279642551/2.280810535/2.280678815，BELOW/IN/IN。实际库存全在容差内但不假称完全相等；必须保留接点敏感性。人工接缝、He三元相、低温表域与完整输运/连续稳定未知均未被这些数值通过解决。

[完整第二步报告](STAGE2-REPORT.md) · [原理与第三项解释](METHOD-AND-LIMITS.md) · [搜索对照图](stage2-search.png) · [独立验收](evidence/stage2-independent-review.json) · [25点CSV](search/grid-comparison.csv) · [验证CSV](search/validation-comparison.csv) · [边界接点CSV](search/boundary-join-comparison.csv) · [冻结协议](search/PROTOCOL.md) · [成本账本](search/cost-ledger.json)。

图横轴为目标气量；实际积分总量逐行见CSV/JSON。图b虚线是完整参考的插值轮廓引导，不是自适应连续认证边界。原始13列输出均压缩保存evidence/cases；54次新native=Stage1 11+参考共享池35+验证6+边界2，包含14次库存校正，不将两个臂双计。

## 手动看代码与复用

先看METHOD-AND-LIMITS.md，再看feedback_select.py（纯选点，无solver）、study_runner.py（已有程序调用与身份检查）、inventory_correction.py（库存平移）及check_results.py（独立验收）。大型controller原型没有通过，不在发布包，也没有执行。当前是可核查模块与批次数据，不声称跨机器通用全自动产品；调度器默认固定D盘后端路径，完整重建见父热节点。真实手动单例仍可按上面的构建命令，不需AI API。

仓库根运行下面命令只重放终态选点，输出DONE，不进行行星计算：

    python3 research/join-impact-search/feedback_select.py research/join-impact-search/search/adaptive-state.json

若要重画图，将plot_stage2.py和search/benchmark-summary.json按相同相对布局复制到D盘新目录运行，需NumPy/Matplotlib；图脚本拒绝覆盖现有图。最终图/数据已经包含，查看不需安装AI工具。

另一个冻结网格例可沿用上面构建，case改inputs/grid_g0_b0，Zout=Zin=.9978598944214582，其余M/Fe/压力参数相同，输出使用新文件名，R应约2.2764189308。不同组成必须用自己的case.json和热曲线，不能拿别例曲线替代。

全部新文件D盘，只更新yt2523研究分支；master/run/CID手动库及旧未跟踪thermal-consistency不动。进度只记本地个人日志D:/Codex/downloads/toi732c-gradient-search-20261218/PERSONAL_RESEARCH_LOG.md，不写Zotero/双方交接。
