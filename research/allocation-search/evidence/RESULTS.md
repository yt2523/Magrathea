# Frozen result explanation — allocation pilot

2026-12-14. This is a fixed-engineering-T(P) numerical and software milestone, not a physical-equilibrium determination.

## Actual computation and validation

- Original21 distinct allocations:16 numerical passes,5 native failures. All5 failures were exact zero separate-HHe endpoints rejected by the old TP entry, not excluded planetary compositions.
- New narrowly guarded entry recovered all5 in separate directories. Original failures remain unchanged. One positive-HHe regression had byte-identical CSV, native metadata and phase diagnostics before/after the guard repair.
- Combined table:21 numerical passes,8 inside the adopted radius interval2.28–2.49 Earth radii. Mixed provenance is explicit:15 records fromoriginalpilot,3 endpointvalidation,3 endpointcompletion (the latter includes a normal regression).
- Independent native-table/TP recomputation covers21 composition recipes and1,737,172 volatile states: maximum relative density error8.88e-16, TP9.99e-16. Fullmix audit uses the tighter run; source selection is explicit.
- Fullmix normalR2.2838274091085453, tightR2.283826351784702; relativechange4.629615741880144e-7, below unchanged1e-4 comparison limit. These digits do not represent physical accuracy.
- Totalnewnative launches31: originalpilot21, lookupbenchmark3, endpointvalidation3, endpointcompletion3, fullmixtight1.5 original failures retained; no native launched byMOCK tests or adaptive proposal generation.

## Physical diagnosis

20 structures with imposed volatile composition discontinuities each have at least one known binary-interface conflict. Across35 volatile interfaces,22 have no binary gap to support the imposed jump,8 do not match the coexistence pair, and5 are outside the paper domain and remainUNKNOWN. Do not merge UNKNOWN with a conflict or a pass.

The one fully mixed allocation has no imposed volatile interface; it still has low-pressure/temperature states outside the Gupta fit domain, helium uncertainty and unresolved thermal closure. **Zero models are certified in full physical equilibrium.** A water-rich label is not a liquid-water certification. This experiment says nothing about formation/evolution timescales.

Thus matching radius alone would accept8 allocations while ignoring structural problems. The phase/interface diagnostic is an improvement in what the program checks, not proof that the current candidate family is sufficient. It would be wasteful to blindly refine an equilibrium-inconsistent family. A next physical milestone should use explicitly phase-constrained water-rich/H-rich zones or justify a nonequilibrium distribution/transport model; this choice and the thermal closure remain unresolved.

## Efficiency

25 requestedgridcells collapse to21 unique material allocations because eta=0 is one shared separated model. The new parameter coordinates cover localZ far more evenly than equalsteps inqwater/qgas. This does not prove a runtime speedup over another solver.

Binary knot search preserves allthree complete outputs byte-for-byte but yielded no measured speed benefit in this small comparison (roughly123–144s baseline versus126–150s candidate, includingchecking). The candidate is not default. These are limited sequential experimental timings with2process scheduling, not a controlled hardware-normalized benchmark.

`suggest_next.py` prioritizes cells using observation-bracketing, phase-signature changes and globaldiscovery. Its synthetic regression includes successful-status handling, cross-interval corners, missingcorners and nonfinite inputs. `next-point-suggestions.json` contains4 PLANNED_NOT_RUN points and no fabricated radii. No actual adaptive-search speedup or complete-area recovery has been established; do not treat the advice as validated physical refinement.

## Figure explanation

Left: calculatedradius at sampled allocations. Middle: blue indicates radiusinterval agreement only. Right: red indicates an imposedvolatile-interface conflict; pale is fullmix without such aninterface, stillnot physicallycertified. The eta0 row repeats onephysicalresult forlayout; columns are nonuniformZsamples and tiles are not an interpolatedallowedarea. Allsource data and units are incombined-results.json/csv.

## Evidence provenance

`runs/` freezes per-model attempt/check/native metadata/logs and campaign input manifests/provenance. Two full profiles are included compressed; all raw profiles are retained in the immutable D-drive task directory `D:/Codex/downloads/toi732c-allocation-search-20261214`. No provider prompts/responses, Zotero internal receipts or credentials are published.

See README for manual build/run. Pythonstandardlibrary is sufficient for execution; plotting/recheckingtables optionally usesNumPy/Matplotlib. Detailed personal development history is stored separately inPERSONAL_RESEARCH_LOG.md, not repeated into the shared handoff.
