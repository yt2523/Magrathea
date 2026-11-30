# Four-layer water / mixture / HHe experiment

2026-11-30 (Europe/London). Branch `research/water-mix-atmosphere`, baseline `b0ce6906ca4f51edd0323fbbd713c5d81f23371b`.

**One composition, two precision settings, then stopped. Conditional numerics PASS; physical four-layer equilibrium NOT CERTIFIED.** DeepSeek authored the production interfaces, mass bookkeeping, recipe and Gupta formula module (4 guarded attempts today); Codex specified and ran acceptance, analysed and plotted. An uninvolved Codex reviewer independently checked both outputs. No new grid, thermal scenarios, fitting to observations, or CID manual-release changes.

Current shared progress / partner dialogue remains only [TOI-732 c 输入与 TP 交付核查](https://www.zotero.org/groups/6595176/items/VDGBVMRW). This README is a frozen experiment description, not another live handoff.

## What was built and why

We reuse MAGRATHEA's forward hydrostatic integration and existing Fe, AQUA and tabulated H/He density EOS. Four native component slots now mean **Fe / pure water / mixed water-HHe / HHe atmosphere**, not Fe/silicate/water/gas. No silicate is introduced. A new explicit opt-in extends prescribed TP to slot 1; existing defaults are unchanged, Fe slot 0 is never forced onto TP.

Input mass is M=8.04 M⊕; global fractions Fe/H2O/HHe=.2991/.6979/.003. `water_to_mix` and `hhe_to_mix` specify what fraction of each global species enters the mixture. With qW=qG=.5:

- m0/M=.2991, m1/M=.34895, m2/M=.35045, m3/M=.0015.
- Zmix=W*qW/(W*qW+HHe*qG)=.9957197888429162. This is a local water **mass** fraction, not the global water fraction or paper's mole fraction.
- Both reconstructed species budgets exactly return the input totals. Zero split endpoints are tested; an absent mixture returns placeholder Z=0 with zero mixed mass.

Computation order: validate mass/budgets → allocate layer masses → look up T(P) in all volatile slots → query native densities at the same P,T → in the mixed slot use 1/rho=(1−Z)/rho_HHe+Z/rho_water → integrate dr/dm=1/(4πr²rho), dP/dm=−Gm/(4πr⁴) → fit the two integration branches internally → save R → compare with observations → screen phase equilibrium. The observed radius never enters the solver or its radius initialization. `average_rhos` only seeds radius trials; it does not prescribe the final radius.

The density-only mixture constructor deliberately does not load entropy tables. For 0<Z<1, requests for gradient/entropy diagnostics throw; the recipe's unavailable mixture gradient callback also fails explicitly. Pure Z=0/1 retain exact native gradient endpoints. Actual runs made **zero** mixture or pure volatile adiabatic calls.

## Thermal and numerical scope

All three volatile slots use the same previously archived **engineering TP**, not a new atmosphere solution or a strictly entropy-consistent mixture adiabat. The original 400-node prefix is retained; the earlier continuation reaches 1e7 bar. P_surface=.1 bar, T_surface=350 K; the prescribed 100-bar thermal break is not a derived/observed RCB. Interpolation is T versus lnP with no extrapolation/clamping. Fe retains its original thermal treatment. Old entropy-gradient inconsistency is **NOT RESOLVED** by this model.

Use the genuine common-temperature-axis AQUA subset `input/toi732c-test/aqua-commonaxis.txt.gz`; do not substitute the unchecked full native AQUA file. Other native tables are reused. No EOS formula was changed.

This restricted entry requires Fe>.20001 so the native fitting mass remains inside Fe. Failure of this guard is an **implementation limitation**, not a physical exclusion. General mixed-layer thermal closure, variable phase selectors and other fitting geometries are not certified here. Allowed zero fractions in bookkeeping do not imply every degenerate solver geometry was tested.

## Results / Data_explanation

| Precision | R/R⊕ | Saved rows | Native status | Rejected EOS queries |
|---|---:|---:|---:|---:|
| normal | 2.4850265865091026 | 83288 | 0 | 0 |
| tight | 2.4850265467374600 | 83626 | 0 | 0 |

Same TP at both precisions; only ODE/root tolerances tightened. Relative radius change 1.60045e−8. 166914 stored states independently checked: species/layer masses, center/surface anchors, ordering, actual EOS identities, all three duplicate interface anchors, raw internal R/P/T fit residuals and independent bilinear EOS/AVL and T–lnP recomputation. Tight max independent rho/TP relative error 8.88e−16, maximum raw fit residual 7.40e−9. This is conditional numerical evidence, not error propagation or physical equilibrium.

Comparison interval R=2.28–2.49 R⊕ uses Bonfanti et al. (2024), R=2.39(+.10/−.11), [doi:10.1051/0004-6361/202348180](https://doi.org/10.1051/0004-6361/202348180). This single fixed-M result lies in that interval. We have not propagated mass uncertainty, inferred a posterior, or found a composition area/line.

At tight precision:

| Boundary (inner→outer) | P/GPa | T/K |
|---|---:|---:|
| Fe → pure water | 630.9452063 | 4423.78979 |
| pure water → mixed | 155.5002105 | 2869.02089 |
| mixed → HHe | .3877114563 | 1007.24842 |

The two invalid initial radius trials in each stderr log hit the TP domain limit. Existing finite bracketing retained their causes and found valid trials. No TP was extrapolated or clipped. Final TP states are within its domain. A trial failure is not a failed final composition.

Acceptance logs: 46 new interface/budget/density assertions; 117 Gupta formula/domain checks; 38 original TP assertions; 22 original mixture thermodynamic regression checks; 4 entry negative tests rejected **before** native fitting. `evidence/independent-review.md` records the independent read-only verdict.

## Gupta physical screen — useful, but not a pass

[Gupta, Stixrude & Schlichting (2025), ApJL 982 L35](https://doi.org/10.3847/2041-8213/adb631), Appendix A A2–A9/Table1, is binary H2–H2O thermodynamics. Author preprint [arXiv2407.04685v1](https://arxiv.org/html/2407.04685v1), p11–12, was downloaded and visually checked; the published web text confirms matching formulas/medians. The downloaded PDF is **not the published PDF** and is kept in Zotero, not Git.

Gmix=RT[y ln y+(1−y)ln(1−y)]+Wy(1−y); y=x/[x+lambda(1−x)]; W=WH−TWS+P_GPa*WV(T); WV=−26.12+981.78/(T/1000K)²; lambda=2.62−.68/(T/1000K). WH=−599.08, WS=−16.08. If W/(RT)>2, solve positive u/tanh(u/2)=W/(RT) by finite bisection and recover both binodal compositions. Avoid accepting the trivial root. Pc(2000K)=7.737059GPa is an independently checked arithmetic reference.

**Original table-unit ambiguity:** Table1 labels WV2 with K², while its equation uses the dimensionless T/T0. We implement the numerical coefficient of normalized inverse temperature squared as printed and disclose this conflict, rather than silently dividing by dimensional T². Model parameter uncertainties are not propagated here.

Domain: 750–6000K and .25–2000GPa inclusive. Outside means UNKNOWN. Helium removed proxy x_H2=[(1−Z)(1−.275)/2.01588]/{(1−Z)(1−.275)/2.01588+Z/18.01528}=.02709643757. This is not a three-species He phase diagram. All ternary verdicts remain UNKNOWN.

Every saved mixed-layer point was screened. Tight counts: 40285 single-phase-permitted binary proxy, 15328 binary no-gap, zero inside coexistence gap, zero outside the paper rectangle. These are **sample counts**, not probabilities or mass/volume fractions. They do not prove a continuous trajectory between samples, global mixing, convective stability, finite-time equilibration or helium miscibility.

Both adjoining compositions are tested at each interface's common P,T:

- Water/mix: imposed x=(0,.02709644), paper coexisting x=(.28139997,.93548914); they are not a coexistence pair. Signed differences −.28139997 and −.90839270 are stored. Both prescribed compositions being water rich does not make their discontinuity an equilibrium boundary.
- Mix/HHe: binary model has no miscibility gap at this P,T. It cannot justify a sharp equilibrium composition jump there.
- Pure-water layer: all 15127 tight samples have matching raw AQUA corner phase ID5, **supercritical OR superionic**, not certified liquid. Integer phase IDs were not averaged across phases.

Thus the trial fits the radius but does not establish the requested equilibrium liquid/mix/atmosphere configuration. AVL density is an approximation, not the density derived from Gupta's fitted Gibbs function. We have not solved coupled chemical equilibrium, helium effects or entropy-consistent thermal closure. A cheap filter is useful, but these checks must precede a large scan; fitting R alone is insufficient.

## Graph_explanation

`four-layer-test.pdf/png`: A shows layer mass allocation; B compares this radius with the previous layered and fully mixed **archived** values (reused, not rerun); C shows fixed T(P) and boundaries; D shows binary binodal branches along that prescribed TP and both sides of each imposed boundary. Crosses are imposed compositions, not failures. The shaded binodal is not an observed composition uncertainty region. Previous radii and their source identities are in `../water-hhe-mixing/README.md` (6f6d0dc scientific milestone).

## Reproduce without any AI tool

WSL/Ubuntu dependencies: g++, libgsl-dev and Python3 standard library for build setup. The binary uses no DeepSeek, workflow credentials or private paths. Build only, into a new D-drive directory:

```bash
bash research/water-mix-atmosphere/build.sh /mnt/d/Codex/downloads/four-layer-manual-build
```

Then explicitly run **one** precision (output must not exist):

```bash
cd /mnt/d/Codex/downloads/four-layer-manual-build/backend
../four_layer ../profile.csv ../results/normal.csv normal 8.04 .2991 .6979 .003 .5 .5
```

Arguments: profile, output, normal|tight, M/M⊕, global Fe, water, HHe fractions, water_to_mix, hhe_to_mix. CSV P is GPa, T K, rho g/cm³, R/M Earth units. JSON receipt commands retain original audit paths, not installation requirements. `source-used.tar.gz` snapshots the exact compiled source; build creates a clean AQUA backend instead of modifying native tables. No automatic scan or plot production occurs in this command.

Read-only recheck of archived results (Python3 + numpy; no native runs):

```bash
python -B research/water-mix-atmosphere/check_outputs.py
python -B research/water-mix-atmosphere/test_binodal.py
```

`screen_physics.py tight /path/to/aqua_eos_pt_v1_0.dat` additionally needs the original public AQUA P–T table (19 header lines), [official source](https://github.com/mnijh/AQUA). It prints the physical diagnostic; saved evidence already includes it. Plotting needs matplotlib. C++ tests are in `tests/`; every role is explained here rather than made a manual runtime dependency.

Next scientific decision is whether to allow water-rich/H-rich coexisting layers with compositions tied to local equilibrium, or describe prescribed gradients/metastable layering with an explicit timescale/transport assumption. Neither was silently implemented. This task stopped after the requested single-case demonstration and validation.
