# Allocation search: separated and mixed water/HHe layers

2026-12-14. Development branch `research/allocation-search`, starting from scientific/literature baseline `047443e`.

This is the first implementation milestone of the user's personal interior-structure research. **All results use prescribed engineering T(P), not an entropy-consistent mixed adiabat or a coupled atmosphere solution. No helium equilibrium is certified.** Detailed working notes remain in the user's personal D-drive research log; shared handoff updates occur only at major milestones.

## What changed and why

Rather than sample equal water/gas allocation fractions (which heavily oversample almost-pure-water mixtures for this budget), choose local mixed-layer water mass fraction Z and size eta. For global water W and HHe G:

```
max_mixed = min(W/Z, G/(1-Z))
mixed = eta * max_mixed
pure_water = W - Z*mixed
pure_HHe = G - (1-Z)*mixed
q_water = Z*mixed/W
q_HHe = (1-Z)*mixed/G
```

The Fe budget is unchanged. eta=0 is one separated end member and is deduplicated. eta=1 exhausts at least one pure layer; it is fully mixed only if Z=W/(W+G). Input and species conservation are checked before execution.

`allocation_search.py` plans unique cases and runs isolated native processes. It preserves terminal failures, validates input/table/source identities on resume and rejects stale/interfered outputs. `check_case.py` validates actual CSV and metadata, fit residuals, species budgets, interfaces and every stored volatile state. It applies the previously verified Gupta binary diagnostic throughout the mixture and to volatile interfaces, retaining unknowns and composition residuals. Numerical success, observation agreement and phase diagnostics are different outputs.

Observed radius is compared only after forward integration. It never initializes or constrains the native structure solver. The current comparison interval is R=2.28–2.49 Earth radii, centre2.39, at fixed M8.04; this pilot is not mass uncertainty propagation or a posterior.

## Zero separate-HHe endpoint

The old TP entry rejected any zero slot3 mass, although its integrator already skips zero outer layers. The included source snapshot changes only two guards to permit zero slot3 when slot2 has >=1g, both inner volatile TP opt-ins are enabled and Fe exceeds0.20001 of total mass (keeping the fitting geometry inside Fe). It preserves all four physical slots, all actual masses, EOSs, TP rules and numerical tolerances. It does not add epsilon gas or certify the general native TP interface. Original failed attempts remain evidence.

## Reproduce manually (no AI tools)

Requirements: WSL/Linux, g++, GSL development headers and Python3 standard library. Run from repository root; use a NEW D-drive build directory.

```bash
bash research/allocation-search/build.sh /mnt/d/Codex/downloads/allocation-manual-build
python3 -B research/allocation-search/allocation_search.py plan   --out /mnt/d/Codex/downloads/allocation-manual-build/campaign   --mass 8.04 --fe .2991 --water .6979 --gas .003   --z .1,.5,.8,.95,.9957197888429162 --eta 0,.25,.5,.75,1
python3 -B research/allocation-search/allocation_search.py run   --campaign /mnt/d/Codex/downloads/allocation-manual-build/campaign   --binary /mnt/d/Codex/downloads/allocation-manual-build/four_layer   --profile /mnt/d/Codex/downloads/allocation-manual-build/profile.csv   --backend /mnt/d/Codex/downloads/allocation-manual-build/backend   --gupta research/allocation-search/gupta_boundary.py   --workers 2 --limit 3 --timeout 300
```

Remove `--limit 3` to execute remaining cases, or repeat with a different pending-case limit. Completed failures are not silently rerun. Read `summary.json/csv` and each case's `check.json`/`attempt.json`: batch exit0 means execution completed, not that every case succeeded or is physical. Do not change sources, precision, TP, tables or binary when resuming a campaign. A deliberate new configuration needs a new output directory. Outputs contain `TEST_CONDITIONAL` and unknown physical status.

Standard-library bookkeeping acceptance (no planets):

```bash
python3 -B research/allocation-search/tests/accept_allocation.py research/allocation-search/allocation_search.py
```

## Interpretation and limits

A binodal gap favors two-phase equilibrium for an interior composition; a prescribed boundary must also match the two coexisting compositions. Two individually single-phase-permitted states do not justify an arbitrary sharp jump. A conflicting uniform structure does not exclude its global composition. Domain-outside and helium effects are UNKNOWN. Integer water phase identities are not inferred from the word water, and no water layer is certified liquid here.

Gupta's binary free-energy fit and the separate additive-volume density rule are approximations not derived from a common ternary thermodynamic potential. Thermal closure, buoyancy/transport stability, phase-diagram parameter uncertainty and evolutionary accessibility remain unresolved. This grid samples allocations at one global composition under one T(P); it does not establish a complete composition region. Do not interpolate across failed/unresolved boundaries or turn a finite grid tolerance into physical uncertainty.

## Evidence and authorship

DeepSeek authored production Python modules and the constrained C++ guard patch, using the shared daily API guard. Codex specified contracts, exposed failures with real archived replay and corrupt-data/mock tests, executed models and independently recomputed density/TP from source tables. An uninvolved Codex reviewer checked interfaces and numerical evidence. Raw provider prompts/responses and credentials are not included.

The TP-knot binary-search experiment is retained as a negative performance result in `evidence/knot-benchmark-final.json`: three full profile/meta/phase outputs were byte-identical, but measured times were slightly slower. It is **not adopted as the default**, and no speed advantage over ATHENAIA is claimed.

Final pilot/endpoint findings and fixed file identities are in the adjacent evidence files and result explanation after validation.

References: [Rigby & Madhusudhan](https://arxiv.org/html/2511.16722v1), [ATHENAIA](https://arxiv.org/html/2512.01805v3), [Gupta2025](https://doi.org/10.3847/2041-8213/adb631), [CanoAmoros2024](https://doi.org/10.1051/0004-6361/202452148).

## First milestone result

21 allocation recipes now compute;8 radii match the comparisoninterval.20 imposed-interface structures have known binaryinterface conflicts. Fullmix remains domain/He/thermalunknown. No physical equilibrium certified. See[evidence/RESULTS.md](evidence/RESULTS.md),[pilotfigure](allocation-pilot.png) andfrozenper-caseprovenance.

Adaptive advisory (no planets):
```bash
python3 -B research/allocation-search/suggest_next.py --data research/allocation-search/evidence/combined-results.json --out /mnt/d/Codex/downloads/NEW-next-points.json --limit 4
```
The4 stored recommendations are uncomputed; actual acceleration and physical-area completeness remain unproven.

## Handoff and personal records

The [shared handoff](https://www.zotero.org/groups/6595176/items/VDGBVMRW) receives major milestones and collaboration interfaces only. Detailed personal progress is recorded in `D:/Codex/downloads/toi732c-allocation-search-20261214/PERSONAL_RESEARCH_LOG.md`. Read the latest milestone and personal log when resuming; do not automatically rerun archived campaigns.
