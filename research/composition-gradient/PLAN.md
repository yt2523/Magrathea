# Static composition gradient: design and execution plan
2026-12-18. Baseline86bcfec. DeepSeek writes production; Codex defines tests, diagnoses and independently accepts. Explicit user delegation authorizes routine choices and execution; no approval pause needed. Detail stays personalMD; sharedZotero milestones only.

Goal: actually evaluate depth-dependent composition candidates and close a bounded real-run/physics-feedback/next-point loop. Not evolutionary modelling. No claim first mixing/gradient method or speedup over ATHENAIA.

Model choices: (A) mass-coordinate piecewise-linear (good exact budgets, needs new mass-aware callback); (B) log-pressure piecewise-linear; (C) log-pressure cubic smoothstep. ChooseB/C for existingEOS(P,T) API. This is coordinator's engineering parameterization informed by literature, not a published equilibrium formula. Zout<=Zin,0<=Z<=1,Plo<Phi enforce bounded inward enrichment; endplateaus can vanish from realized pressure domain. Zout=Zin gives uniform endpoint. Zero widths rejected. UnderlyingEOS and suppliedTP remain unchanged.

Prescribe totalM andFe fraction; onevolatileenvelope mixed slot2, zeroslots1,3. Integrated water/HHe are OUTPUT budgets, not oldfixedW/G. AnalyticZ(P) at everyEOS call includingODE trials; no staleglobalmass state. Only density computed fromAVL; thermalclosureUNKNOWN underengineeringTP. Never label water liquid withoutphaseevidence. LocalGuptaH2-H2O withHeproxy every savedvolatilepoint; need interiorinterval resolutionchecks; interfacecoexistence only for actualcompositionjumps, not coordinateknots. Boundaryfit checks unchanged. Statedunknowns: heattransport, inconsistentwaterentropy,nativeadiabat,He/ternaryphase,phasefituncertainty. StaticLedoux not formationrequired; monotoneZalone doesn'tproveLedoux.

Tasks/acceptance:
- [x] Verifyliterature andsourcecontracts; readsharedhandoff; independentdesignaudit.
- [x] RED: invalid/Zendpoint/linearsmooth/cumulativebudgetcontract tests. DeepSeek implementsgradientheader+nativeCLI, sourcecopyonly. Reuseexistingfittingmethod andEOS. CSVaddsZ; post-checker derives water/HHe mass integrals withmetadata; noobservedR input. Buildfresh.
- [x] GREEN: unit tests, zerogradientradius/metadata matches archivedfullmix within unchanged1e-4; arbitraryEOS endpointsZ0/1 atvalidtablepoints; nofallback/clamp/outofdomainextrapolation.
- [x] Fewrealrepresentatives aftercodeaudit: uniform,strong,mild,middle,linear/smoothcontrast (weak stays uncomputed); onegradienttight. Conservation via independentintegral anddomain/phase/TP checks; retainfailures andpreciseattemptcounts.
- [x] DeepSeekfeedbackdriver usesnumericandphysicsoutcomes fornextselection, neverUNKNOWNasfail, reserveexploration, nofailurepointwholeareaprune. Atmost2 initial+2 adaptive newcalls initially; countalreadyverifiedcasesifidenticalinputs. Noexpansiontobiggrid. Evidence includesrealruns,reasonselected,actualtimingincludingfailuresandchecks. Canstopprovisionallyifphysicsunresolved andstatepreciseblock.
- [x] Independentread-onlyfinalreview; staticresultsfigure,READMEsource/outputidentities; scopedyt2523branchpushremoteSHA; personalMDfull, sharedhandoffmajoronly.

No benchmark advantage until samephysics/domain/errorandcoverage dense-reference comparison. This task minimumloop proof is not a speedbenchmark. No formation/evolution precondition. Followshared100/dayguard; no tasktotalcap. Do not rerun21oldgrid.

Execution 2026-12-18: first conditional-gradient milestone completed (6scientific fits, 5unique, 4actualfeedback steps). Full physical certification and acceleration remain unresolved, not checked-off research claims. Finalread-onlyreviewpassed; publicationremoteSHA recorded inpersonalMDafterpush; detailedhistoryinpersonalMD.

Ruling: derive species budgets in the post-checker and independent mass-coordinate quadrature, not an added ODE state/cumulative CSV field. This keeps the original integrator unchanged and explicitly tests quadrature/refinement. Weak was retained uncomputed after the required4-step loop; this does not exclude it.
