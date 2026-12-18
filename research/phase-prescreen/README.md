# TOI-732 c：完整求解前的保守相图预筛

分支 `research/phase-prescreen`；基线 `e51459b7edad5c98790a1573b063fd15439d234e`。DeepSeek 编写生产实现，Codex 制定验收、机械接入和执行，未参与实现的独立审查通过。原 native solver、EOS、TP、Gupta 相图和旧控制器字节不变。本次没有新增真实行星计算，也没有重跑旧六例。

**用途：给规定 T(P)、Z(P) 的静态单相候选增加一道便宜检查。只在可以证明冲突点必然属于目标包层时，才跳过完整求解。** 没找到冲突、压力归属不明、相图域外均不等于物理通过。规定 TP、He 和混合热闭合的限制没有因此消失。

## 顺序及文件

```mermaid
flowchart LR
 A[输入与守恒约束] --> B[规定 TP / Z 的相图预筛]
 B -->|安全范围内已知冲突| C[拒绝此单相候选 R为空]
 B -->|无足够否决证据| D[真实求解 或 严格归档复用]
 D --> E[实际剖面重新检查]
 C --> F[物理反馈选下一点]
 E --> F
 F --> A
```

- `phase_prescreen.py`：复用原 TP 插值、组成函数与 Gupta 判据；保存单位、证据点、域、哈希与有限采样分辨率。
- `prescreen_loop.py`：调用未改动的 `composition-gradient/feedback_loop.py`；先筛后算，分别记录拒绝、未算、数值失败、相未知及半径不相容；反馈选点保留全局探索。
- `tests/`：Codex 的独立验收，不需要 DeepSeek API。MOCK 相图只用于软件测试，不能当科研数据。
- `evidence/`：最终代码的真实归档回放及重新检查、明确标记的 MOCK、独立证据点核验。大 CSV 不重复复制，来源在基线 `research/composition-gradient/evidence/cases/`。

## 为什么不知道底压也能安全拒绝一部分候选

不能把整张 TP 表当作实际包层，不能使用另一个候选的核边界压力。这里采用一个充分条件，而不预测未知的底压。

球对称、正密度、静水平衡下，令总质量 M、铁核质量 Mc=fFe M，外边界压力 Ps。在包层质量坐标中：

\[
 P_b-P_s=\int_{M_c}^{M}\frac{Gm}{4\pi r(m)^4}\,dm.
\]

对于在**同一压力参考**定义半径、且 R≤Rcap 的候选，处处 r(m)≤Rcap，故

\[
 P_b\ge P_s+\frac{G(M^2-M_c^2)}{8\pi R_{cap}^4}.
\]

因此从 Ps 到这个下界的压力一定在包层内。若当地 T(P)、Z(P) 在 Gupta 有效域内明确落入两相区，该规定的单相候选无法同时满足采用的相约束和 R≤Rcap，可以不调用 native。Rcap 只是这个**观测相容性的必要条件**，未传给 native 作拟合目标，没有强行把计算 R 设为观测值。

当前 M=8.04 M⊕、fFe=.2991、Rcap=2.49 R⊕、Ps=.1 bar。原常数 G=6.67384e-8 cgs、M⊕=5.9722e27 g、R⊕=6.3781e8 cm。理想下界 87.62998194 GPa；代码使用更大分母 πupper=22/7、向下 1e-10 余量和额外归属余量，得到更弱的 **87.59472511 GPa**。这只保守化证明，不修改物理 EOS。

证明支持域为 M∈[.1,1000] M⊕、Rcap∈[.1,100] R⊕、包层质量分数≥1e-6；极端情况返回待求解。原 solver 的 Fe>.20001 是工程限制，不是物理先验。当前 CLI 固定 .1 bar 参考和 core+continuous-envelope 拓扑；换参考或拓扑必须重新建立证明。现用半径比较区间 2.28–2.49 R⊕，观测与模型半径参考的对应仍是继承的近似。控制器拒绝小于2.49的 cap，以免缩窄原比较域。`--no-radius-cap` 关闭这种条件淘汰。

## 相条件、采样及含义

沿用 Gupta / Stixrude / Schlichting，DOI [10.3847/2041-8213/adb631](https://doi.org/10.3847/2041-8213/adb631) 的既有二元实现，不改为另一相图。原 fit 域为 .25–2000 GPa、750–6000 K；He 仅在质量到二元摩尔数转换中按既有 Y=.275 处理，不认证 H/He/H₂O 三元平衡。

输入 Plo/Phi 与 TP 压力为 bar；判据压力为 GPa，1 GPa=10000 bar。Z 是当地水质量分数；x 是原判据所用氢的二元摩尔分数，不能互换。TP 继续 T–lnP，不外推、不截断、不用近邻补值。

采样原 TP 节点、每 decade 64 个对数网格、组成转折、相图域边界、温度域交点及几何中点；当前每例4433点。两相判定要求 xlow+1e-8 < x < xhigh−1e-8；近边界记为含糊。只要一个可信冲突点属于已证明包层即可否决；没有发现冲突不能证明连续全域无冲突，测试中特意保留了能漏过有限采样的窄区间。

输出语义：

| 状态 | 处理 |
|---|---|
| `REJECT_SINGLE_PHASE_WITHIN_RADIUS_CAP` | 仅拒绝当前规定 TP/Z(P)、采用二元约束且 R≤cap 的单相候选；native 未算、R为空 |
| `NEEDS_NATIVE_DEEP_CONFLICT_UNPROVEN` | 深处有冲突，但不能证明属于实际包层；不得提前淘汰 |
| `NEEDS_NATIVE_NO_SAMPLED_SAFE_CONFLICT` | 没有安全否决证据；仍需真实计算与实际剖面检查 |
| `NATIVE_FAILURE` / `CHECK_FAILURE` | 数值/检查失败，不能当物理排除 |
| `RADIUS_INCOMPATIBLE` | 数值结果与半径区间不相容，不等于整个总成分无解 |
| `POSTCHECK_UNRESOLVED` | 实际样本未形成已知负判，仍有未闭合条件 |

所有预筛 `R_Earth=null`、`numerical_status=NOT_RUN`、`continuous_phase_pass=false`、`physical_equilibrium_certified=false`。域外/He/热未知不作失败。不拒绝同一总预算的其他分布、多相替代或不同 TP，也不声称形成/演化受限。

## 最终回放结果

| 候选 | 预筛 | native 新调用 | 本次后续 |
|---|---|---:|---|
| strong | 条件拒绝 | 0 | 保留证据点，不编造 R |
| mild | 条件拒绝 | 0 | 同上 |
| middle | 保留待求解 | 0 | 精确身份匹配旧档案，实际剖面重新检查；R=2.3719312928 R⊕，仍 UNKNOWN |
| linear_branch | 条件拒绝 | 0 | 全局探索保留，此点仍独立预筛 |
| weak | 单独预筛保留 | 0 | 未进入四步回放、从未真实求解 |

反馈顺序 strong→mild→middle→linear_branch；相冲突促使第三步减小梯度，第四步保留另一函数分支的探索。筛掉的点仍在 `uncomputed_ids`，不假冒已求解。`ARCHIVE_REUSED` 不计 native 调用；它只证明原结果可严格复用。

归档复用先核对 native、TP、EOS表、检查器、相图哈希及候选参数，再核对解压 CSV/元数据哈希、实际元数据与 M/Fe/shape/Zout/Zin/Plo/Phi/precision 一致，最后在实际剖面重跑旧检查器。故另一候选、被改写的历史或表格变化不能静默复用。当前严格回放0新真实native、3预拒绝、1旧结果复核；最终耗时及调用数见 `evidence/acceptance-final.json` 和 `evidence/archive-loop/summary.json`。

本次验收：500个解析球压力下界；16个相预筛安全条件；真实历史成功/失败 schema、两侧半径比较、非有限值及8种元数据参数篡改；MOCK exit7 调度的逐例/总次数均1；改历史但保留原元数据的完整流程必须拒绝。24个已发布冲突证据点独立复算 TP/Z/x/相图，并与旧实际包层核对；旧底压只用于事后回放验证，未用于先验证明。

**这些是低成本筛选和调用核算证据，没有公平的密参考、漏检/边界精度与同任务总时间比较，不能声称提速倍数或整片允许区已收敛。**

## 手动运行

Python3 标准库即可做预筛/回放；真实 solver 仍需 WSL/Linux、g++、GSL。无需 AI 插件、API 或凭据。从仓库根目录执行；所有输出使用新的 D 盘目录。先按 [旧模块命令](../composition-gradient/README.md) 构建一次，设 `build` 为该目录。

```bash
export TMPDIR=/mnt/d/Codex/tmp
python3 -B research/phase-prescreen/tests/test_bound.py research/phase-prescreen/phase_prescreen.py
python3 -B research/phase-prescreen/tests/accept_prescreen.py research/phase-prescreen/phase_prescreen.py research/composition-gradient
python3 -B research/phase-prescreen/tests/accept_wrapper.py research/phase-prescreen research/composition-gradient

build=/mnt/d/Codex/downloads/NEW-gradient-build
python3 -B research/phase-prescreen/prescreen_loop.py \
 --pool research/composition-gradient/inputs/pool.json \
 --out /mnt/d/Codex/downloads/NEW-phase-replay \
 --binary "$build/gradient_planet" --backend "$build/backend" \
 --profile research/composition-gradient/inputs/profile-gradient.csv \
 --checker research/composition-gradient/gradient_check.py \
 --gupta research/allocation-search/gupta_boundary.py \
 --base-controller research/composition-gradient/feedback_loop.py \
 --prescreener research/phase-prescreen/phase_prescreen.py \
 --steps 4 --timeout 420 --radius-cap 2.49 \
 --replay-archive research/composition-gradient
```

完整控制流程回归（不调用真实 native）可在 Linux/WSL 运行：

```bash
python3 -B research/phase-prescreen/tests/integration_replay.py \
 research/phase-prescreen . "$build/gradient_planet" "$build/backend" \
 /mnt/d/Codex/downloads/NEW-phase-integration-acceptance
```

它要求本机 native 的哈希与旧档案严格相同；不同编译器产物须先另做身份核查，测试不会为凑数启动真实 solver。测试自动创建标明 MOCK 的失败进程和故意篡改的历史，旧档案原字节不变。

以上是**归档模式**，不启动真实求解；构建产物、TP或表等身份与档案不一致会立即报错中止；只有身份一致却没有相应候选参数条目，才记为 `NEEDS_NATIVE_ARCHIVE_MISSING`。不能关掉身份检查凑结果。要处理新候选，另用新输出目录并去掉 `--replay-archive`，才会对未拦下的候选调用旧真实控制器。本次验收没有执行新真实候选。

单独预筛支持 `phase_prescreen.py --candidate SINGLE.json --profile ... --checker ... --gupta ... --out NEW.json`，其候选字段与旧pool单项一致。CLI只写新文件。调度前及结束再次核对身份；unexpected接口/相图错误直接报错，不吞作 UNKNOWN。

下一节点应在相同物理、参数域和覆盖误差要求下，用独立参考评估筛选/选点的漏检与真实总成本；尚未授权自动扩成大网格或解决全部热闭合。详细个人记录仍在 D:/Codex/downloads/toi732c-gradient-search-20261218/PERSONAL_RESEARCH_LOG.md；[唯一共享交接](https://www.zotero.org/groups/6595176/items/VDGBVMRW)仅同步大节点。

English: This is a conditional negative prescreen, not an equilibrium solver. A hydrostatic lower bound proves pressure membership only for candidates inside the adopted radius cap at the same reference pressure. Finite sampling can provide a conflict witness, never a full pass. Three archived candidates are conditionally rejected; one archived model is rechecked, one remains uncomputed. No new real planet solves or fair speedup benchmark are claimed. Prescribed thermal structure, helium and full stability remain unresolved.
