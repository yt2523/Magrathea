from pathlib import Path
import importlib.util,json,sys,math,tempfile,os
fixture_dir=tempfile.TemporaryDirectory(prefix="MOCK-phase-tests-",dir=os.environ.get("TMPDIR") or os.environ.get("TEMP"));r=Path(fixture_dir.name);b=Path(sys.argv[2])
sp=importlib.util.spec_from_file_location("pre",sys.argv[1]);pre=importlib.util.module_from_spec(sp);sp.loader.exec_module(pre)
checker=b/"gradient_check.py";real=b.parent/"allocation-search/gupta_boundary.py";tp=b/"inputs/profile-gradient.csv"
pool=json.loads((b/"inputs/pool.json").read_text());c=pool["candidates"][0];out=[]
def req(ok,label):
    assert ok,label
    out.append(label)
def mock(name,lo=9.9,hi=10.1,mode="gap"):
    p=r/("MOCK_"+name+".py")
    header=f"MOCK_ONLY=True\nLOW={lo!r}\nHIGH={hi!r}\nMODE={mode!r}\n"
    body='''def binary_x_from_Z(Z,Y=.275):return .5
def classify(P,T,x):
    if MODE=="error":raise RuntimeError("MOCK_ERROR")
    if MODE=="unknown" or P<.25 or P>2000 or T<750 or T>6000:
        return {"status":"UNKNOWN_OUTSIDE_PAPER_DOMAIN","x_low":None,"x_high":None}
    if LOW<=P<=HIGH:
        if MODE=="badbounds":return {"status":"BINARY_TWO_PHASE_FAVORED","x_low":None,"x_high":None}
        return {"status":"BINARY_TWO_PHASE_FAVORED","x_low":(.5-1e-9 if MODE=="near" else .1),"x_high":.9}
    return {"status":"BINARY_NO_GAP","x_low":None,"x_high":None}
'''
    p.write_text(header+body,encoding="utf-8");return p
def run(mod,**kw):
    return pre.screen(c,str(tp),str(checker),str(mod),**kw)
a=run(mock("inside"));req(a["status"].startswith("REJECT"),"inside-guaranteed-range-rejects")
req(a["R_Earth"] is None and a["numerical_status"]=="NOT_RUN","no-fake-native-radius")
a=run(mock("deep",790,810));req(a["status"]=="NEEDS_NATIVE_DEEP_CONFLICT_UNPROVEN","deep-conflict-defers")
req(all(x["range_membership"]=="NOT_PROVEN_IN_ENVELOPE" for x in a["witnesses"]["deep_unproven"]),"deep-witness-labelled")
a=run(mock("nocap"),radius_cap=None);req(a["native_required"] and not a["proof"]["proof_available"],"no-radius-cap-no-rejection")
a=run(mock("reference"),reference_pressure_bar=1);req(a["native_required"],"reference-mismatch-no-rejection")
a=run(mock("near",mode="near"));req(a["native_required"] and a["counts"]["ambiguous"]>0,"binodal-numeric-margin")
a=run(mock("unknown",mode="unknown"));req(a["native_required"] and not a["continuous_phase_pass"],"unknown-never-pass-or-reject")
for name,mode in [("broken","error"),("malformed","badbounds")]:
    try:run(mock(name,mode=mode))
    except (ValueError,RuntimeError,KeyError):out.append("unexpected-"+mode+"-propagates")
    else:raise AssertionError("swallowed classifier error")
for z in [0.,1.]:
    a=pre.screen(dict(c,zout=z,zin=z),str(tp),str(checker),str(real));req(a["native_required"],"pure-endpoint-"+str(z))
ck=pre._load_module_from_path(str(checker),"testchecker");pts=ck._read_tp(str(tp))
meta={"shape":c["shape"],"Zout":c["zout"],"Zin":c["zin"],"Plo_bar":c["plo_bar"],"Phi_bar":c["phi_bar"]}
grid=pre._build_sampling_pressures(pts,ck,meta,64);v=[x for x in grid if 9<x<11]
j=max(range(len(v)-1),key=lambda i:v[i+1]-v[i]);mid=(v[j]+v[j+1])/2;gap=(v[j+1]-v[j])/20
a=run(mock("missed_narrow",mid-gap,mid+gap));req(a["native_required"] and not a["continuous_phase_pass"],"unsampled-narrow-gap-does-not-certify-pass")
a=run(mock("sampled_narrow",10-1e-10,10+1e-10));req(a["status"].startswith("REJECT"),"sampled-narrow-gap-rejects")
wide=pre.guaranteed_envelope_pressure(c,2.49)["P_lower_GPa"]
small=pre.guaranteed_envelope_pressure(dict(c,M=c["M"]/2),2.49)["P_lower_GPa"];req(small<30<wide,"each-mass-has-own-bound")
a=pre.screen(dict(c,M=c["M"]/2),str(tp),str(checker),str(mock("differentmass",29,31)));req(a["native_required"],"other-candidate-bound-not-reused")
report={"scope":"SYNTHETIC_UNIT_FIXTURES_NOT_PLANET_RESULTS","tests":out,"count":len(out)}
print(json.dumps(report));fixture_dir.cleanup()
