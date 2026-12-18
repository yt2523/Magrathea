# Independent read-only release review

2026-12-18. Verdict: PASS for publication as a prescribed-test-TP static composition-gradient and minimal real physics-feedback milestone. No new material blocker found. This is not full physical-equilibrium or speedup certification.

The uninvolved reviewer independently decompressed all6 published CSV.gz profiles and verified CSV/meta identities, rowcounts and radii against their actual checks:535113 mixture rows. AllPASS records retain physical_equilibrium_certified=False. The source archive retains all31 baseline native source files byte-identical and adds only gradient_law.h, tests/test_gradient.cpp and tests/test_gradient_law.cpp. Published checker, loop and full candidate pool match final identity hashes.

Replaying the actual history yields middle/PHYSICS_FEEDBACK_REDUCE_GRADIENT then linear_branch/GLOBAL_EXPLORATION. A counterfactual changing both initial phase flags to UNRESOLVED instead yields global exploration, confirming that actual feedback changes the ordering and that unknown is not treated as a conflict. No candidate region was removed from one failed or conflicting point.

Earlier blocking findings were fixed and covered by red/green evidence: CLI array indices; metadata/CSV units and schemas; inaccessible extra checks; T_prescribed/T-1; text shape and plateau handling; stable adjacent-pressure interpolation. Correct real archives pass and deliberate coreZ/material/T_prescribed mutations are rejected. ActualZ0/1 callback checks pass without planet fits. The packaged build was run fresh and produces a binary byte-identical to the scientific executable.

Scientific limits remain: derived global water/HHe budgets, Fe>.20001 engineering domain, prescribed thermal profile, unresolved mixture thermal closure/helium/fullLedoux stability, finite local phase samples and domain unknowns. No dense reference, boundary miss assessment, or fair same-task speed comparison exists. Formation/evolution is not required by this static target.
