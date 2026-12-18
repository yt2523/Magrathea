import hashlib
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ID_RE = re.compile(r"^[a-zA-Z0-9_-]+$")


def _atomic_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, allow_nan=False, indent=2)
    os.replace(tmp, path)


def _hash_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_pool(pool):
    if not isinstance(pool, dict):
        raise ValueError("pool must be dict")
    candidates = pool.get("candidates")
    initial = pool.get("initial")
    if not isinstance(candidates, list) or not isinstance(initial, list):
        raise ValueError("candidates/initial must be lists")
    ids = set()
    for c in candidates:
        if not isinstance(c, dict):
            raise ValueError("candidate must be dict")
        cid = c.get("id")
        if not isinstance(cid, str) or not ID_RE.match(cid) or ".." in cid:
            raise ValueError(f"bad id {cid!r}")
        if cid in ids:
            raise ValueError(f"duplicate id {cid}")
        ids.add(cid)
        M = c.get("M")
        Fe = c.get("Fe")
        shape = c.get("shape")
        zout = c.get("zout")
        zin = c.get("zin")
        plo = c.get("plo_bar")
        phi = c.get("phi_bar")
        precision = c.get("precision")
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in [M, Fe, zout, zin, plo, phi]):
            raise ValueError(f"non-finite numeric in {cid}")
        if M <= 0 or not (0.20001 < Fe < 1) or not (0 <= zout <= zin <= 1):
            raise ValueError(f"domain violation in {cid}")
        if not (0 < plo < phi):
            raise ValueError(f"pressure domain violation in {cid}")
        if shape not in ("linear", "smooth") or precision not in ("normal", "tight"):
            raise ValueError(f"bad shape/precision in {cid}")
    for iid in initial:
        if iid not in ids:
            raise ValueError(f"initial id {iid} not in candidates")
    return None


def _features(c):
    return [
        c["zout"],
        c["zin"],
        math.log10(c["plo_bar"]) / 12.0,
        math.log10(c["phi_bar"]) / 12.0,
        1.0 if c["shape"] == "linear" else 0.0,
    ]


def _dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def select_next(history, pool):
    """Select next candidate from pool based on history.
    
    Parameters
    ----------
    history : list of dict
        Each record has 'id' (str) and 'check' (dict or None).
    pool : dict
        Dictionary with keys 'candidates' (list of dict) and 'initial' (list of IDs).
    
    Returns
    -------
    dict or None
        Copy of selected candidate with extra key 'selection_reason', or None if all visited.
    """
    import math
    
    candidates = pool['candidates']
    initial_ids = pool['initial']
    
    # Build visited set from history
    visited = set()
    for record in history:
        visited.add(record['id'])
    
    # Map candidate ID to candidate dict
    candidate_by_id = {cand['id']: cand for cand in candidates}
    
    # Helper: Euclidean distance between feature vectors
    def euclidean_distance(feat1, feat2):
        return math.sqrt(sum((a - b) ** 2 for a, b in zip(feat1, feat2)))
    
    # Helper: extract features from candidate
    def get_features(cand):
        zout = cand['zout']
        zin = cand['zin']
        plo_bar = cand['plo_bar']
        phi_bar = cand['phi_bar']
        shape = cand.get('shape', 'linear')
        return [
            zout,
            zin,
            math.log10(plo_bar) / 12.0,
            math.log10(phi_bar) / 12.0,
            1 if shape == 'linear' else 0
        ]
    
    # 1. Return unvisited initial IDs in order
    for init_id in initial_ids:
        if init_id not in visited:
            if init_id in candidate_by_id:
                selected = dict(candidate_by_id[init_id])
                selected['selection_reason'] = 'INITIAL_UNVISITED'
                return selected
    
    # 2. Adaptive index
    adaptive_index = len(history) - len(initial_ids)
    
    # Collect unvisited candidates
    unvisited = [cand for cand in candidates if cand['id'] not in visited]
    if not unvisited:
        return None
    
    # Helper: find most recent PASS/CONFLICT record
    def find_most_recent_pass_conflict():
        for record in reversed(history):
            check = record.get('check')
            if check is not None:
                numerical = check.get('numerical_status')
                binary = check.get('binary_status')
                if numerical == "PASS" and binary == "CONFLICT":
                    return record
        return None
    
    # Odd index -> global exploration
    if adaptive_index % 2 == 1:
        # Global exploration: maximize distance to nearest visited candidate
        visited_candidates = [cand for cand in candidates if cand['id'] in visited]
        if not visited_candidates:
            # No visited candidates yet, pick first unvisited
            selected = dict(unvisited[0])
            selected['selection_reason'] = 'GLOBAL_EXPLORATION'
            return selected
        
        visited_features = [get_features(cand) for cand in visited_candidates]
        best_candidate = None
        best_min_distance = -1.0
        for cand in unvisited:
            feat = get_features(cand)
            min_dist = min(euclidean_distance(feat, vf) for vf in visited_features)
            if min_dist > best_min_distance:
                best_min_distance = min_dist
                best_candidate = cand
        
        selected = dict(best_candidate)
        selected['selection_reason'] = 'GLOBAL_EXPLORATION'
        return selected
    
    # Even index -> may use physics guidance
    recent_record = find_most_recent_pass_conflict()
    if recent_record is not None:
        recent_id = recent_record['id']
        recent_cand = candidate_by_id.get(recent_id)
        if recent_cand is not None:
            recent_zin = recent_cand['zin']
            recent_zout = recent_cand['zout']
            recent_amplitude = recent_zin - recent_zout
            
            # Among unvisited with same zin, require smaller amplitude
            same_zin = [cand for cand in unvisited if cand['zin'] == recent_zin]
            smaller_amplitude = [
                cand for cand in same_zin
                if (cand['zin'] - cand['zout']) < recent_amplitude
            ]
            
            if smaller_amplitude:
                # Choose closest by Euclidean parameter features
                recent_features = get_features(recent_cand)
                best_candidate = min(
                    smaller_amplitude,
                    key=lambda cand: euclidean_distance(get_features(cand), recent_features)
                )
                selected = dict(best_candidate)
                selected['selection_reason'] = 'PHYSICS_FEEDBACK_REDUCE_GRADIENT'
                return selected
    
    # Fallback to global exploration
    visited_candidates = [cand for cand in candidates if cand['id'] in visited]
    if not visited_candidates:
        selected = dict(unvisited[0])
        selected['selection_reason'] = 'GLOBAL_EXPLORATION'
        return selected
    
    visited_features = [get_features(cand) for cand in visited_candidates]
    best_candidate = None
    best_min_distance = -1.0
    for cand in unvisited:
        feat = get_features(cand)
        min_dist = min(euclidean_distance(feat, vf) for vf in visited_features)
        if min_dist > best_min_distance:
            best_min_distance = min_dist
            best_candidate = cand
    
    selected = dict(best_candidate)
    selected['selection_reason'] = 'GLOBAL_EXPLORATION'
    return selected



def validate_profile_nodes(pool, profile_path, checker_mod, steps):
    """Validate that candidate plo_bar and phi_bar match pressure nodes in profile.
    
    Parameters
    ----------
    pool : dict
        Dictionary with keys 'candidates' (list of dict) and 'initial' (list of IDs).
    profile_path : str
        Path to profile file readable by checker_mod._read_tp.
    checker_mod : module
        Module with _read_tp method returning list of (P_bar, T_K) tuples.
    steps : int
        Number of candidates to validate (1 <= steps <= len(candidates)).
    
    Raises
    ------
    ValueError
        If constraints are violated.
    """
    candidates = pool['candidates']
    initial_ids = pool['initial']
    
    # Check steps range
    if not (1 <= steps <= len(candidates)):
        raise ValueError(f"steps={steps} must be between 1 and {len(candidates)}")
    
    # Check unique initial IDs
    if len(set(initial_ids)) != len(initial_ids):
        raise ValueError("pool['initial'] contains duplicate IDs")
    
    # Read profile pressures
    tp_list = checker_mod._read_tp(str(profile_path))
    if not tp_list:
        raise ValueError("Profile contains no nodes")
    
    pressures = [p for p, _ in tp_list]
    first_p = pressures[0]
    last_p = pressures[-1]
    
    # Validate each candidate up to steps
    for cand in candidates:
        plo_bar = cand['plo_bar']
        phi_bar = cand['phi_bar']
        
        # Check inside pressure range
        if not (first_p <= plo_bar <= last_p):
            raise ValueError(
                f"Candidate {cand['id']}: plo_bar={plo_bar} outside [{first_p}, {last_p}]"
            )
        if not (first_p <= phi_bar <= last_p):
            raise ValueError(
                f"Candidate {cand['id']}: phi_bar={phi_bar} outside [{first_p}, {last_p}]"
            )
        
        # Check match to existing pressure node within relative tolerance
        def matches_pressure(value):
            for p in pressures:
                if abs(p - value) <= 1e-12 * max(1.0, abs(p)):
                    return True
            return False
        
        if not matches_pressure(plo_bar):
            raise ValueError(
                f"Candidate {cand['id']}: plo_bar={plo_bar} does not match any pressure node"
            )
        if not matches_pressure(phi_bar):
            raise ValueError(
                f"Candidate {cand['id']}: phi_bar={phi_bar} does not match any pressure node"
            )


def main():
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--pool", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--binary", required=True)
    p.add_argument("--profile", required=True)
    p.add_argument("--backend", required=True)
    p.add_argument("--checker", required=True)
    p.add_argument("--gupta", required=True)
    p.add_argument("--steps", type=int, required=True)
    p.add_argument("--timeout", type=float, required=True)
    args = p.parse_args()

    if args.steps <= 0:
        raise ValueError("steps must be positive")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError("timeout must be finite positive")

    pool_path = Path(args.pool)
    out_path = Path(args.out)
    binary_path = Path(args.binary)
    profile_path = Path(args.profile)
    backend_path = Path(args.backend)
    checker_path = Path(args.checker)
    gupta_path = Path(args.gupta)

    if out_path.exists():
        raise FileExistsError(f"output dir exists: {out_path}")

    # Validate required files exist
    for f in [pool_path, binary_path, profile_path, backend_path, checker_path, gupta_path]:
        if not f.exists():
            raise FileNotFoundError(f"missing required file: {f}")
    tabulated1 = backend_path / "tabulated" / "ChabrierHHe0275.txt"
    tabulated2 = backend_path / "tabulated" / "AQUA.txt"
    if not tabulated1.exists() or not tabulated2.exists():
        raise FileNotFoundError("backend tabulated files missing")

    with open(pool_path, "r", encoding="utf-8") as f:
        pool = json.load(f)
    validate_pool(pool)

    # Load checker module
    spec = importlib.util.spec_from_file_location("checker_mod", checker_path)
    checker_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker_mod)
    check_fn = checker_mod.check

    # Hash all inputs
    hashes = {
        "binary": _hash_file(binary_path),
        "profile": _hash_file(profile_path),
        "checker": _hash_file(checker_path),
        "gupta": _hash_file(gupta_path),
        "self_module": _hash_file(Path(__file__)),
        "backend_tabulated_ChabrierHHe0275": _hash_file(tabulated1),
        "backend_tabulated_AQUA": _hash_file(tabulated2),
    }

    validate_profile_nodes(pool, profile_path, checker_mod, args.steps)

    out_path.mkdir(parents=True)
    cases_dir = out_path / "cases"
    cases_dir.mkdir()

    history = []
    unexplored = [c["id"] for c in pool["candidates"]]

    for step in range(args.steps):
        # Re-verify hashes before each step
        current_hashes = {
            "binary": _hash_file(binary_path),
            "profile": _hash_file(profile_path),
            "checker": _hash_file(checker_path),
            "gupta": _hash_file(gupta_path),
            "self_module": _hash_file(Path(__file__)),
            "backend_tabulated_ChabrierHHe0275": _hash_file(tabulated1),
            "backend_tabulated_AQUA": _hash_file(tabulated2),
        }
        if current_hashes != hashes:
            raise RuntimeError("input file changed during campaign")

        selected = select_next(history, pool)
        if selected is None:
            break
        cid = selected["id"]
        case_dir = cases_dir / cid
        case_dir.mkdir()
        attempt_path = case_dir / "STARTED_attempt.json"
        receipt_path = case_dir / "receipt.json"
        check_path = case_dir / "check.json"

        attempt = {
            "id": cid,
            "parameters": selected,
            "reason": selected['selection_reason'],
            "step": step,
            "status": "STARTED",
            "timestamp": time.time(),
        }
        _atomic_json(attempt_path, attempt)

        out_csv = case_dir / "OUT.csv"
        cmd = [
            str(binary_path),
            str(profile_path),
            str(out_csv),
            selected["precision"],
            str(selected["M"]),
            str(selected["Fe"]),
            selected["shape"],
            str(selected["zout"]),
            str(selected["zin"]),
            str(selected["plo_bar"]),
            str(selected["phi_bar"]),
        ]
        attempt['command'] = cmd
        _atomic_json(attempt_path, attempt)
        t0 = time.time()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(backend_path),
                shell=False,
                capture_output=True,
                timeout=args.timeout,
            )
            elapsed = time.time() - t0
            native_status = "NATIVE_OK" if proc.returncode == 0 else "NATIVE_FAILED"
            stdout_bytes = proc.stdout
            stderr_bytes = proc.stderr
            returncode = proc.returncode
        except subprocess.TimeoutExpired as e:
            elapsed = time.time() - t0
            native_status = "NATIVE_TIMEOUT"
            stdout_bytes = e.stdout if e.stdout else b""
            stderr_bytes = e.stderr if e.stderr else b""
            returncode = None

        with open(case_dir / 'stdout.raw', 'xb') as f:
            f.write(stdout_bytes)
        with open(case_dir / 'stderr.raw', 'xb') as f:
            f.write(stderr_bytes)
        if native_status == 'NATIVE_TIMEOUT':
            attempt['status'] = 'TIMEOUT'
        else:
            attempt['status'] = 'EXITED'
        attempt['returncode'] = returncode
        attempt['elapsed'] = elapsed
        _atomic_json(attempt_path, attempt)

        receipt = {
            "id": cid,
            "parameters": selected,
            "step": step,
            "native_status": native_status,
            "native_returncode": returncode,
            "native_elapsed": elapsed,
            "stdout_bytes": len(stdout_bytes),
            "stderr_bytes": len(stderr_bytes),
            "stdout_preview": stdout_bytes[:200].decode("utf-8", errors="replace"),
            "stderr_preview": stderr_bytes[:200].decode("utf-8", errors="replace"),
            "timestamp": time.time(),
        }
        _atomic_json(receipt_path, receipt)

        check_result = None
        if native_status == "NATIVE_OK" and out_csv.exists():
            t1 = time.time()
            try:
                check_result = check_fn(str(out_csv), str(profile_path), str(gupta_path))
                check_status = "CHECK_OK"
                check_reason = None
            except Exception as e:
                check_result = {"error": str(e)}
                check_status = "CHECK_FAILED"
                check_reason = str(e)
            check_elapsed = time.time() - t1
            check_record = {
                "id": cid,
                "status": check_status,
                "reason": check_reason,
                "elapsed": check_elapsed,
                "result": check_result,
                "timestamp": time.time(),
            }
            _atomic_json(check_path, check_record)
        else:
            check_record = {
                "id": cid,
                "status": "NOT_CHECKED",
                "reason": "native failed or CSV missing",
                "elapsed": 0,
                "result": None,
                "timestamp": time.time(),
            }
            _atomic_json(check_path, check_record)

        history_entry = {
            "id": cid,
            "parameters": selected,
            "step": step,
            "native_status": native_status,
            "native_elapsed": elapsed,
            "check": check_record.get("result") if check_record.get("status") == "CHECK_OK" else None,
            "check_status": check_record.get("status"),
            "total_walltime": elapsed + check_record.get('elapsed', 0),
            "reason": selected['selection_reason'],
            "timestamp": time.time(),
        }
        history.append(history_entry)
        if cid in unexplored:
            unexplored.remove(cid)

        summary = {
            "history": history,
            "unexplored_ids": unexplored,
            "TEST_CONDITIONAL": True,
            "physical_equilibrium_certified": False,
            "timing_only_not_speedup_proof": True,
            "stated_no_area_or_speed_certification": True,
            "provenance_hashes": hashes,
            "timestamp": time.time(),
        }
        _atomic_json(out_path / "summary.json", summary)

    # Final summary
    summary = {
        "history": history,
        "unexplored_ids": unexplored,
        "TEST_CONDITIONAL": True,
        "physical_equilibrium_certified": False,
        "timing_only_not_speedup_proof": True,
        "stated_no_area_or_speed_certification": True,
        "provenance_hashes": hashes,
        "timestamp": time.time(),
    }
    _atomic_json(out_path / "summary.json", summary)


if __name__ == "__main__":
    main()