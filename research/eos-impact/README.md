# EOS偏差对整星结果的影响：已完成的受控敏感性小课题

分支research/eos-impact；基线63a038710ce6d5e8ff486fc49fbdd0a3ec7f69ce。DeepSeek实现最小诊断驱动，Codex组织实验与独立验收。共13次真实MAGRATHEA前向计算，原EOS、积分器、历史实验不改；不是大网格。代码无需AI凭据运行。

## 结论及目标修订

**本小课题结项；不再把所有EOS字段的最大误差<1%作为统一前置门槛。** 1%原本是工程目标，并未由观测或行星误差预算推导。本次结果支持按实际研究影响判断数%局部偏差，而不是一票否决。原受控势曾未达1%目标的历史结果保留，不回写为通过。

| 受控改变 | 最大半径变化R⊕ |
|---|---:|
| A：HHe密度±1% | .00018910 |
| A：HHe密度±3% | .00057886 |
| A：HHe密度±5% | .00098559 |
| B：HHe密度±5% | .00213535 |
| A：整体深部输入热梯度±5% | .01069025 |

A基线R=2.2838261002923073，B基线R=2.299982665064944。零扰动新驱动与旧A基线R完全相同；A−5%加严复算差1.4242231e−6R⊕，远小于测得信号，但不是全例误差严格上界。所有质量保持8.04M⊕，质量是输入，不是EOS改变后的预测量。

采用的观测比较区间2.28–2.49R⊕，半宽.105不称标准差/后验。最大B密度效应约为半宽2%；热梯度情景约10%。A基线靠近比较区间下边缘，降梯度情景落出区间，不能因此排除同预算其他结构。

## 实验定义与解释边界

铁核分数.2991；A全球水.6979、HHe.003；B全球水.6944014722056868、HHe.00649852779431323。两者均为均匀混合包层，局部Z由固定全球预算计算，不是复用B原梯度分布。HHe内Y=.275。

密度组只改变rho_HHe→(1+epsilon)rho_HHe，epsilon=0,±.01,±.03,±.05；A七例含零回归，加严一例；B三例0/±.05。混合物仍用1/rho=(1−Z)/rho_HHe+Z/rho_water。保持同一TEST TP及水/铁处理。正负变动都计算，未强制单调、未删反斜率/失败。

热组只改变INPUT曲线：P>100bar时 Tnew=Tjoin*(Told/Tjoin)^(1+epsilon)，epsilon=±.05；其对数梯度约为原值的1±.05，CSV实际中点比值误差≤2.10e−6。P<=100bar不改；真实Tjoin=369.35813075598554K，不是350K或实测RCB。所有原节点保留，新增100bar原T–lnP插值节点。

**上述密度stress不是新的热力学一致EOS，热组是独立输入情景，不是动态混合热闭合。** 也不是旧3.31%压力残差的完整误差传播。实际受控势71点的3.31%P偏差在同P/T反解对应最大2.24075%密度偏差、中位数.57751%；这是有限局部区域。其纯HHe局部梯度差中位数7.24%，不能当整个混合物梯度差（需要组成/Cp加权）。

新判断顺序：物理健康性/适用域/守恒与数值可靠性→源数据偏差报告→对R及组成推断的影响预算。正热容、正压缩率等不能因R不敏感而豁免；本固定TP实验未独立认证这些热条件。不可把几种EOS系统差异自动当独立高斯噪声。观测半径只在前向计算后比较，不用于校准EOS或强迫输出R。

## 水问题的准确状态

旧AQUA2020熵版本及跨源拼接会使熵、密度、u、原梯度互不一致。已取得官方2021自由能修正与RevisedAQUA2026对照；单势水后端在1、57、100、600GPa四个深部点通过局部热恒等式。**这不等于整条水层低温相态、所有表域和主程序热耦合全部解决。** 本次整星敏感性保留原水密度基线以隔离扰动。来源见[官方水EOS](https://www.ioffe.ru/astro/H2O/index.html)、[修订数据](https://doi.org/10.5281/zenodo.18609452)。

## 证据与独立核验

完整CSV以gzip保存，原字节SHA及压缩SHA见evidence/profile-identities.json；每例metadata、check、stdout/stderr、启动记录和receipt保留。初始化试探越表域的日志不等于最终模型失败，未放宽表域/截断/外推。inputs身份见evidence/density-provenance.json。数字汇总见evidence/results-summary.json/csv，图为eos-impact.png/pdf。

独立审核通过：原表双线性+缩放+AVL抽查六例density及两例thermal，最大密度相对差≤4e−8；质量预算全行积分及外端M/R、热输入所有节点和保存状态检查通过；热组保存T对各自TP误差≤1.32e−14。回调解析端点、密度guess不当Z、异常及非法scale测试与ASAN/UBSAN通过。数值PASS不认证混溶、三元相平衡或完整物理允许区。

## 手动构建和一例运行

WSL/Linux、g++、GSL及Python3。以下仓库根目录执行，新建D盘目录；旧build脚本先构建原驱动以准备同一源码/表，再只替换本任务driver重编：

```bash
repo="$PWD"
build=/mnt/d/Codex/downloads/NEW-eos-impact-build
bash research/composition-gradient/build.sh "$build"
cp research/eos-impact/test_gradient.cpp "$build/source/tests/test_gradient.cpp"
(cd "$build/source" && g++ -std=c++11 -O2 -Isrc -I. tests/test_gradient.cpp tests/globals.cpp src/EOS.cpp src/EOSlist.cpp src/phase.cpp src/hydro.cpp src/tp_profile.cpp src/tp_stepper.cpp src/tp_diagnostics.cpp -lgsl -lgslcblas -o "$build/impact_planet")
(cd "$build/backend" && TOI_DIAGNOSTIC_GAS_SCALE=1.03 "$build/impact_planet" "$build/profile.csv" "$build/results/NEW.csv" normal 8.04 .2991 smooth .9957197888429162 .9957197888429162 1000 1000000)
```

允许scale=.95,.97,.99,1,1.01,1.03,1.05，默认1；其余拒绝。输出拒绝覆盖。热对照用各归档case的profile.csv，scale=1。B用Z=1−.00649852779431323/.7009。

回调单测：`g++ -std=c++11 -O1 -g -fsanitize=address,undefined research/eos-impact/tests/test_callback.cpp -o /mnt/d/Codex/downloads/NEW-callback-test && /mnt/d/Codex/downloads/NEW-callback-test`。MOCK只在此单元测试中使用，真实13例不是假solver。

## 下一步（本节点不声称完成）

推进组成耦合热ODE，然后接同预算代表结构；不再为了统一1%字段门槛停在局部拟合。对于既定Z(P)和只依P/T/Z的局部热闭合，先解T(P)再交原结构求解器是可分离顺序求解，数学上可与同步积分等价；必须每个组成重新求热路径并验证独立热残差、精度和实际覆盖。若涉及m/r/L、opacity/通量、未知RCB或质量坐标组成，则需额外耦合/外循环，不能套用此等价。固定全球预算还需独立质量积分约束。

唯一共享交接VDGBVMRW仅同步大节点；个人详情仍原PERSONAL_RESEARCH_LOG.md。手动CID/master/run未动，保留未提交热重构研究。
