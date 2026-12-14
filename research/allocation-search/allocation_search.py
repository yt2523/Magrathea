import json
import hashlib
import os
import sys
import csv
import shutil
import time
import subprocess
import threading
import argparse
import importlib.util
import math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Tuple, Optional

try:
    import check_case
except ImportError:
    check_case = None

def allocation(fe: float, water: float, gas: float, z: float, eta: float) -> Dict[str, Any]:
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in [fe, water, gas, z, eta]):
        raise ValueError("All inputs must be real numbers")
    if not all(float('-inf') < x < float('inf') for x in [fe, water, gas, z, eta]):
        raise ValueError("All inputs must be finite")
    if fe <= 0.20001:
        raise ValueError("fe must be > 0.20001")
    if water <= 0 or gas <= 0:
        raise ValueError("water and gas must be > 0")
    if abs(fe + water + gas - 1.0) > 1e-12:
        raise ValueError("fe+water+gas must sum to 1 within 1e-12")
    if not 0.0 < z < 1.0:
        raise ValueError("z must be in (0,1)")
    if not 0.0 <= eta <= 1.0:
        raise ValueError("eta must be in [0,1]")

    maxmix = min(water / z, gas / (1.0 - z))
    mix = eta * maxmix

    pure_water = water - mix * z
    pure_gas = gas - mix * (1.0 - z)
    mixed = mix

    if abs(pure_water) < 1e-14:
        pure_water = 0.0
    if abs(pure_gas) < 1e-14:
        pure_gas = 0.0
    if abs(mixed) < 1e-14:
        mixed = 0.0

    total = fe + pure_water + mixed + pure_gas
    if abs(total - 1.0) > 1e-14:
        raise ValueError(f"Mass budget violation: {total}")

    # Fixed: qWater must be z*mix/water, qGas=(1-z)*mix/gas
    if mix > 0:
        qWater = z * mix / water
        qGas = (1.0 - z) * mix / gas
    else:
        qWater = 0.0
        qGas = 0.0

    if abs(qWater) < 1e-14:
        qWater = 0.0
    if abs(qWater - 1.0) < 1e-14:
        qWater = 1.0
    if abs(qGas) < 1e-14:
        qGas = 0.0
    if abs(qGas - 1.0) < 1e-14:
        qGas = 1.0

    Zmix = z

    return {
        "layer_fractions": {
            "Fe": fe,
            "pure_water": pure_water,
            "mixed": mixed,
            "pure_gas": pure_gas
        },
        "qWater": qWater,
        "qGas": qGas,
        "Zmix": Zmix
    }

def _canonical_key(mass: float, fe: float, water: float, gas: float, qW: float, qG: float, eta: float) -> str:
    # Fixed: honor eta allocation in canonical key
    payload = {
        "mass": mass,
        "fe": fe,
        "water": water,
        "gas": gas,
        "qW": qW,
        "qG": qG,
        "eta": eta
    }
    s = json.dumps(payload, sort_keys=True, allow_nan=False, separators=(',', ':'))
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def _hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

def _hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def _load_module_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def _validate_manifest(manifest_path: Path, base_dir: Path) -> Dict[str, Any]:
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = json.load(f)
    if not isinstance(manifest, dict) or "gridcells" not in manifest:
        raise ValueError("Manifest must be a dict with 'gridcells'")
    cells = manifest["gridcells"]
    if not isinstance(cells, list) or not cells:
        raise ValueError("gridcells must be non-empty list")
    seen_keys = set()
    for cell in cells:
        if not isinstance(cell, dict):
            raise ValueError("Each gridcell must be dict")
        required = ["key", "mass", "fe", "water", "gas", "z", "eta", "qW", "qG"]
        for r in required:
            if r not in cell:
                raise ValueError(f"Missing field {r} in gridcell")
        key = cell["key"]
        if not isinstance(key, str) or not all(c in '0123456789abcdef' for c in key) or len(key) != 64:
            raise ValueError("key must be 64 lowercase hex chars")
        if key in seen_keys:
            raise ValueError(f"Duplicate key {key}")
        seen_keys.add(key)
        mass = float(cell["mass"])
        fe = float(cell["fe"])
        water = float(cell["water"])
        gas = float(cell["gas"])
        z = float(cell["z"])
        eta = float(cell["eta"])
        qW = float(cell["qW"])
        qG = float(cell["qG"])
        if not all(float('-inf') < x < float('inf') for x in [mass, fe, water, gas, z, eta, qW, qG]):
            raise ValueError(f"Non-finite value in gridcell {key}")
        if mass <= 0:
            raise ValueError(f"mass must be positive for {key}")
        alloc = allocation(fe, water, gas, z, eta)
        if abs(alloc["qWater"] - qW) > 1e-12 or abs(alloc["qGas"] - qG) > 1e-12:
            raise ValueError(f"qW/qG mismatch for key {key}")
        expected_key = _canonical_key(mass, fe, water, gas, qW, qG, eta)
        if key != expected_key:
            raise ValueError(f"Key mismatch for {key}: expected {expected_key}")
        case_dir = base_dir / "cases" / key
        if not case_dir.exists():
            raise ValueError(f"Case dir missing for {key}")
    return manifest

def _acquire_lock(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    f = open(lock_path, 'w')
    try:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        import msvcrt
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    return f

def _release_lock(f):
    try:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_UN)
    except ImportError:
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    f.close()

def _write_json(path: Path, data: Any):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, allow_nan=False, sort_keys=True)

def _read_json(path: Path) -> Any:
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def _safe_resolve(base: Path, rel: str) -> Path:
    p = (base / rel).resolve()
    if not str(p).startswith(str(base.resolve())):
        raise ValueError(f"Path {rel} escapes base directory")
    return p

def _run_native(binary: Path, profile: Path, out_csv: Path, precision: str,
                mass: float, fe: float, water: float, gas: float, qW: float, qG: float,
                cwd: Path, stdout_path: Path, stderr_path: Path, timeout: float) -> subprocess.CompletedProcess:
    cmd = [str(binary), str(profile), str(out_csv), precision,
           str(mass), str(fe), str(water), str(gas), str(qW), str(qG)]
    with open(stdout_path, 'w') as out_f, open(stderr_path, 'w') as err_f:
        return subprocess.run(cmd, cwd=str(cwd), stdout=out_f, stderr=err_f,
                              timeout=timeout, check=False)

def _process_case(cell: Dict[str, Any], campaign_dir: Path, binary: Path, profile: Path,
                  backend_dir: Path, gupta_path: Path, precision: str, timeout: float,
                  check_mod) -> Dict[str, Any]:
    key = cell["key"]
    case_dir = campaign_dir / "cases" / key
    attempt_path = case_dir / "attempt.json"

    # Refuse stale STARTED, orphan files, external path
    if attempt_path.exists():
        attempt = _read_json(attempt_path)
        status = attempt.get("status", "")
        if status in ("DONE", "TIMEOUT", "LAUNCH_ERROR", "NATIVE_FAILED", "CHECKER_FAILED"):
            return attempt
        else:
            raise RuntimeError(f"Case {key} has non-terminal attempt status {status}")

    started_path = case_dir / "STARTED"
    if started_path.exists():
        raise RuntimeError(f"Case {key} has STARTED marker without attempt")

    if case_dir.is_symlink():
        raise RuntimeError(f"Case dir {key} is a symlink")

    case_files = list(case_dir.iterdir())
    if case_files:
        for f in case_files:
            if f.is_symlink():
                raise RuntimeError(f"Case {key} has symlink file {f.name}")
        raise RuntimeError(f"Case {key} has files but no attempt: {[f.name for f in case_files]}")

    started_path.write_text("", encoding='utf-8')

    out_csv = case_dir / "OUT.csv"
    stdout_path = case_dir / "stdout.log"
    stderr_path = case_dir / "stderr.log"
    check_json_path = case_dir / "check.json"

    attempt = {
        "key": key,
        "status": "STARTED",
        "started_at": time.time(),
        "mass": cell["mass"],
        "fe": cell["fe"],
        "water": cell["water"],
        "gas": cell["gas"],
        "qW": cell["qW"],
        "qG": cell["qG"],
        "z": cell["z"],
        "eta": cell["eta"],
        "precision": precision,
        "timeout": timeout
    }
    _write_json(attempt_path, attempt)

    try:
        proc = _run_native(binary, profile, out_csv, precision,
                           cell["mass"], cell["fe"], cell["water"], cell["gas"],
                           cell["qW"], cell["qG"], backend_dir, stdout_path, stderr_path, timeout)
        if proc.returncode == 0:
            try:
                # Fixed: correct checker invocation
                gupta_mod = _load_module_from_path('gupta_runtime', gupta_path)
                result = check_mod.check(case_dir, cell["mass"], cell["fe"], cell["water"],
                                       cell["gas"], cell["qW"], cell["qG"], gupta_mod)
                check_data = result
                _write_json(check_json_path, check_data)
                attempt["status"] = "DONE"
                attempt["returncode"] = 0
                attempt["seconds"] = time.time() - attempt["started_at"]
                attempt["outcome"] = check_data.get("status", "NUMERICAL_PASS")
                attempt["reason"] = check_data.get("reason", "")
                attempt["R_Earth"] = check_data.get("R_Earth")
                attempt["residual_RE"] = check_data.get("R_residual_signed")
                attempt["in_observed_box"] = check_data.get("in_obs_box")
                attempt["phase_counts"] = check_data.get("mixed_phase_counts", {})
                attempt["interface_flags"] = check_data.get("volatile_boundaries", [])
                artifacts = {}
                for p in [out_csv, stdout_path, stderr_path, check_json_path]:
                    if p.exists() and p.name != "STARTED" and p.name != "attempt.json":
                        artifacts[p.name] = _hash_file(p)
                attempt["artifact_hashes"] = artifacts
            except Exception as e:
                attempt["status"] = "CHECKER_FAILED"
                attempt["returncode"] = 0
                attempt["seconds"] = time.time() - attempt["started_at"]
                attempt["outcome"] = "CHECKER_FAILED"
                attempt["reason"] = str(e)
                artifacts = {}
                for p in [out_csv, stdout_path, stderr_path]:
                    if p.exists():
                        artifacts[p.name] = _hash_file(p)
                attempt["artifact_hashes"] = artifacts
        else:
            attempt["status"] = "NATIVE_FAILED"
            attempt["returncode"] = proc.returncode
            attempt["seconds"] = time.time() - attempt["started_at"]
            attempt["outcome"] = "NATIVE_FAILED"
            attempt["reason"] = f"returncode {proc.returncode}"
            artifacts = {}
            for p in [out_csv, stdout_path, stderr_path]:
                if p.exists() and p.name != "STARTED" and p.name != "attempt.json":
                    artifacts[p.name] = _hash_file(p)
            attempt["artifact_hashes"] = artifacts
    except subprocess.TimeoutExpired:
        attempt["status"] = "TIMEOUT"
        attempt["returncode"] = None
        attempt["seconds"] = time.time() - attempt["started_at"]
        attempt["outcome"] = "TIMEOUT"
        attempt["reason"] = f"timeout after {timeout}s"
        artifacts = {}
        for p in [out_csv, stdout_path, stderr_path]:
            if p.exists() and p.name != "STARTED" and p.name != "attempt.json":
                artifacts[p.name] = _hash_file(p)
        attempt["artifact_hashes"] = artifacts
    except Exception as e:
        attempt["status"] = "LAUNCH_ERROR"
        attempt["returncode"] = None
        attempt["seconds"] = time.time() - attempt["started_at"]
        attempt["outcome"] = "LAUNCH_ERROR"
        attempt["reason"] = str(e)
        artifacts = {}
        for p in [out_csv, stdout_path, stderr_path]:
            if p.exists() and p.name != "STARTED" and p.name != "attempt.json":
                artifacts[p.name] = _hash_file(p)
        attempt["artifact_hashes"] = artifacts

    # Final artifact snapshot: hash all case files except attempt.json and STARTED
    artifacts = {}
    for p in case_dir.iterdir():
        if p.name in ("attempt.json", "STARTED"):
            continue
        if p.is_symlink():
            continue
        if p.is_file():
            artifacts[p.name] = _hash_file(p)
    attempt["artifact_hashes"] = artifacts

    # Fixed: Terminal record status DONE for ALL outcomes
    attempt["status"] = "DONE"
    _write_json(attempt_path, attempt)
    if started_path.exists():
        started_path.unlink()
    return attempt

def _verify_existing_cases(campaign_dir: Path, manifest: Dict[str, Any]) -> None:
    for cell in manifest["gridcells"]:
        key = cell["key"]
        case_dir = campaign_dir / "cases" / key
        if case_dir.is_symlink():
            raise RuntimeError(f"Case directory {key} is a symlink")
        attempt_path = case_dir / "attempt.json"
        if not attempt_path.exists():
            if any(case_dir.iterdir()):
                raise RuntimeError(f"Case {key} has files but no attempt.json")
            continue
        if (case_dir / "STARTED").exists():
            raise RuntimeError(f"Case {key} has STARTED marker despite DONE receipt")
        attempt = _read_json(attempt_path)
        status = attempt.get("status", "")
        if status != "DONE":
            raise RuntimeError(f"Case {key} has non-terminal status {status}")
        # Verify all required fields are present
        required_fields = ["mass", "fe", "water", "gas", "qW", "qG", "z", "eta", "precision", "outcome", "artifact_hashes"]
        for field in required_fields:
            if field not in attempt:
                raise RuntimeError(f"Missing required field {field} for {key}")
        # Verify numeric fields are finite and match manifest
        for field in ["mass", "fe", "water", "gas", "qW", "qG", "z", "eta"]:
            if field not in cell:
                raise RuntimeError(f"Missing manifest field {field} for {key}")
            cell_val = float(cell[field])
            attempt_val = float(attempt[field])
            if not (math.isfinite(cell_val) and math.isfinite(attempt_val)):
                raise RuntimeError(f"Non-finite value for field {field} in {key}")
            if abs(cell_val - attempt_val) > 1e-12:
                raise RuntimeError(f"Field {field} mismatch for {key}")
        # Verify precision
        if attempt["precision"] not in ("normal", "tight"):
            raise RuntimeError(f"Invalid precision {attempt['precision']} for {key}")
        # Verify artifacts
        artifacts = attempt.get("artifact_hashes", {})
        if not isinstance(artifacts, dict) or not artifacts:
            raise RuntimeError(f"Empty or invalid artifact_hashes for {key}")
        actual_files = set()
        for f in case_dir.iterdir():
            if f.name != "attempt.json" and f.name != "STARTED":
                if f.is_symlink():
                    raise RuntimeError(f"Symlink file {f.name} in {key}")
                if not f.is_file():
                    raise RuntimeError(f"Non-regular file {f.name} in {key}")
                actual_files.add(f.name)
        if actual_files != set(artifacts.keys()):
            raise RuntimeError(f"Artifact file mismatch for {key}: expected {set(artifacts.keys())}, got {actual_files}")
        for fname, expected_hash in artifacts.items():
            fpath = case_dir / fname
            if not fpath.exists():
                raise RuntimeError(f"Missing artifact {fname} for {key}")
            if fpath.is_symlink():
                raise RuntimeError(f"Symlink artifact {fname} for {key}")
            if not fname or '/' in fname or '\\' in fname or fname.startswith('..'):
                raise RuntimeError(f"Invalid artifact filename {fname} for {key}")
            if _hash_file(fpath) != expected_hash:
                raise RuntimeError(f"Hash mismatch for {fname} in {key}")

def _write_summary(campaign_dir: Path, manifest: Dict[str, Any]) -> None:
    rows = []
    for cell in manifest["gridcells"]:
        key = cell["key"]
        case_dir = campaign_dir / "cases" / key
        attempt_path = case_dir / "attempt.json"
        row = {
            "key": key,
            "z": cell["z"],
            "eta": cell["eta"],
            "status": "PENDING",
            "check_result": "",
            "R_Earth": "",
            "residual_RE": "",
            "in_observed_box": "",
            "seconds": "",
            "reason": "",
            "phase_counts": "",
            "interface_flags": ""
        }
        if attempt_path.exists():
            attempt = _read_json(attempt_path)
            row["status"] = attempt.get("status", "PENDING")
            row["check_result"] = attempt.get("outcome", "")
            row["R_Earth"] = attempt.get("R_Earth", "")
            row["residual_RE"] = attempt.get("residual_RE", "")
            row["in_observed_box"] = attempt.get("in_observed_box", "")
            row["seconds"] = attempt.get("seconds", "")
            row["reason"] = attempt.get("reason", "")
            pc = attempt.get("phase_counts", {})
            if pc:
                row["phase_counts"] = json.dumps(pc, sort_keys=True)
            ifl = attempt.get("interface_flags", [])
            if ifl:
                row["interface_flags"] = json.dumps(ifl)
        rows.append(row)

    summary_path = campaign_dir / "summary.json"
    _write_json(summary_path, {"gridcells": rows})

    csv_path = campaign_dir / "summary.csv"
    fieldnames = ["key", "z", "eta", "status", "check_result", "R_Earth", "residual_RE",
                  "in_observed_box", "seconds", "reason", "phase_counts", "interface_flags"]
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

def cmd_plan(args):
    out_dir = Path(args.out)
    if out_dir.exists():
        if any(out_dir.iterdir()):
            raise ValueError(f"Output directory {out_dir} is not empty")
    else:
        out_dir.mkdir(parents=True)
    cases_dir = out_dir / "cases"
    if not cases_dir.exists():
        cases_dir.mkdir(parents=True)

    mass = float(args.mass)
    fe = float(args.fe)
    water = float(args.water)
    gas = float(args.gas)
    z_list = [float(x) for x in args.z.split(',')]
    eta_list = [float(x) for x in args.eta.split(',')]

    if not z_list or not eta_list:
        raise ValueError("z and eta lists must be non-empty")

    gridcells = []
    seen = set()
    for z in z_list:
        for eta in eta_list:
            alloc = allocation(fe, water, gas, z, eta)
            qW = alloc["qWater"]
            qG = alloc["qGas"]
            key = _canonical_key(mass, fe, water, gas, qW, qG, eta)
            if key in seen:
                continue
            seen.add(key)
            cell = {
                "key": key,
                "mass": mass,
                "fe": fe,
                "water": water,
                "gas": gas,
                "z": z,
                "eta": eta,
                "qW": qW,
                "qG": qG
            }
            gridcells.append(cell)
            case_dir = out_dir / "cases" / key
            case_dir.mkdir(parents=True, exist_ok=False)

    manifest = {
        "gridcells": gridcells,
        "TEST_CONDITIONAL": True,
        "physical": False,
        "He": "UNKNOWN"
    }
    _write_json(out_dir / "manifest.json", manifest)
    print(f"Created campaign with {len(gridcells)} cases in {out_dir}")

def cmd_run(args):
    campaign_dir = Path(args.campaign)
    if not campaign_dir.exists():
        raise ValueError(f"Campaign directory {campaign_dir} does not exist")
    manifest_path = campaign_dir / "manifest.json"
    if not manifest_path.exists():
        raise ValueError("manifest.json not found")
    manifest = _validate_manifest(manifest_path, campaign_dir)

    binary = Path(args.binary).resolve()
    profile = Path(args.profile).resolve()
    backend_dir = Path(args.backend).resolve()
    gupta_path = Path(args.gupta).resolve()
    if not binary.exists() or not profile.exists() or not backend_dir.exists() or not gupta_path.exists():
        raise ValueError("All input paths must exist")

    workers = int(args.workers)
    if workers < 1 or workers > 4:
        raise ValueError("workers must be 1..4")
    timeout = float(args.timeout)
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be positive finite")
    precision = args.precision
    if precision not in ("normal", "tight"):
        raise ValueError("precision must be normal or tight")

    limit = None
    if args.limit is not None:
        limit = int(args.limit)
        if limit <= 0:
            raise ValueError("limit must be positive")

    lock_path = campaign_dir / ".lock"
    lock_f = _acquire_lock(lock_path)
    try:
        _verify_existing_cases(campaign_dir, manifest)

        script_path = Path(__file__).resolve()
        # Fixed: import check_case MODULE; don't use check function.__file__
        check_case_path = Path(check_case.__file__).resolve() if check_case else None
        if check_case_path is None:
            raise RuntimeError("check_case module not found")

        provenance = {
            "manifest": _hash_file(manifest_path),
            "script": _hash_file(script_path),
            "check_case": _hash_file(check_case_path),
            "gupta": _hash_file(gupta_path),
            "binary": _hash_file(binary),
            "profile": _hash_file(profile),
            "backend_tabulated_AQUA": _hash_file(backend_dir / "tabulated" / "AQUA.txt"),
            "backend_tabulated_ChabrierHHe0275": _hash_file(backend_dir / "tabulated" / "ChabrierHHe0275.txt"),
            "precision": precision
        }
        prov_path = campaign_dir / "provenance.json"
        if prov_path.exists():
            existing_prov = _read_json(prov_path)
            if existing_prov != provenance:
                raise RuntimeError("Provenance mismatch")
        else:
            _write_json(prov_path, provenance)

        check_mod = _load_module_from_path("check_case_mod", check_case_path)

        pending = []
        for cell in manifest["gridcells"]:
            key = cell["key"]
            attempt_path = campaign_dir / "cases" / key / "attempt.json"
            if not attempt_path.exists():
                pending.append(cell)
            else:
                attempt = _read_json(attempt_path)
                if attempt.get("status") != "DONE":
                    raise RuntimeError(f"Non-terminal status for {key}")

        if limit is not None:
            pending = pending[:limit]

        if pending:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = {}
                for cell in pending:
                    fut = executor.submit(_process_case, cell, campaign_dir, binary, profile,
                                          backend_dir, gupta_path, precision, timeout, check_mod)
                    futures[fut] = cell["key"]
                for fut in as_completed(futures):
                    key = futures[fut]
                    try:
                        result = fut.result()
                        print(f"Completed {key}: {result.get('status')}", flush=True)
                    except Exception as e:
                        print(f"Error {key}: {e}", flush=True)
                        raise

        _write_summary(campaign_dir, manifest)
        print(f"Campaign run complete. Summary written to {campaign_dir / 'summary.json'}", flush=True)
    finally:
        _release_lock(lock_f)

def main():
    parser = argparse.ArgumentParser(description="Allocation search campaign tool")
    sub = parser.add_subparsers(dest="command", required=True)

    plan_parser = sub.add_parser("plan", help="Create campaign")
    plan_parser.add_argument("--out", required=True)
    plan_parser.add_argument("--mass", required=True)
    plan_parser.add_argument("--fe", required=True)
    plan_parser.add_argument("--water", required=True)
    plan_parser.add_argument("--gas", required=True)
    plan_parser.add_argument("--z", required=True)
    plan_parser.add_argument("--eta", required=True)
    plan_parser.set_defaults(func=cmd_plan)

    run_parser = sub.add_parser("run", help="Run campaign")
    run_parser.add_argument("--campaign", required=True)
    run_parser.add_argument("--binary", required=True)
    run_parser.add_argument("--profile", required=True)
    run_parser.add_argument("--backend", required=True)
    run_parser.add_argument("--gupta", required=True)
    run_parser.add_argument("--workers", type=int, default=1)
    run_parser.add_argument("--limit", type=int, default=None)
    run_parser.add_argument("--timeout", type=float, default=300.0)
    run_parser.add_argument("--precision", default="normal")
    run_parser.set_defaults(func=cmd_run)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
