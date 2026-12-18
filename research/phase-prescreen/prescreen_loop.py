import math
#!/usr/bin/env python3
"""Prescreen loop wrapper around existing base controller."""

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def load_module(name, path):
    """Load Python module from file path."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256_file(path):
    """Compute SHA256 of file bytes."""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def atomic_write_json(path, data):
    """Write JSON atomically via temp file."""
    tmp = path.with_suffix('.tmp')
    with open(tmp, 'w') as f:
        json.dump(data, f, indent=2, sort_keys=True)
    os.replace(tmp, path)


def validate_paths(args):
    """Validate all required paths exist."""
    required = [
        args.pool, args.binary, args.profile, args.backend,
        args.checker, args.gupta, args.base_controller, args.prescreener
    ]
    for p in required:
        if not Path(p).exists():
            raise FileNotFoundError(f"Required path does not exist: {p}")
    if args.replay_archive and not Path(args.replay_archive).exists():
        raise FileNotFoundError(f"Replay archive does not exist: {args.replay_archive}")
    if Path(args.out).exists():
        raise FileExistsError(f"Output directory already exists: {args.out}")


def validate_numeric_args(args):
    """Validate numeric arguments for wrapper controller.
    
    Args:
        args: Object with steps, timeout, radius_cap attributes
    
    Raises:
        ValueError: If validation fails
    """
    # Validate steps is positive integer
    if not isinstance(args.steps, int) or isinstance(args.steps, bool) or args.steps <= 0:
        raise ValueError(f"steps must be a positive integer, got {args.steps}")
    
    # Validate timeout is finite positive
    if not isinstance(args.timeout, (int, float)) or isinstance(args.timeout, bool):
        raise ValueError(f"timeout must be a number, got {args.timeout}")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError(f"timeout must be finite and positive, got {args.timeout}")
    
    # Validate radius_cap is None or finite >= 2.49
    if args.radius_cap is not None:
        if not isinstance(args.radius_cap, (int, float)) or isinstance(args.radius_cap, bool):
            raise ValueError(f"radius_cap must be None or a number, got {args.radius_cap}")
        if not math.isfinite(args.radius_cap):
            raise ValueError(f"radius_cap must be finite, got {args.radius_cap}")
        if args.radius_cap < 2.49:
            raise ValueError(f"radius_cap must be >= 2.49, got {args.radius_cap}")
    
    return True


def compute_identity_hashes(args):
    """Compute hashes of all relevant files."""
    hashes = {}
    files = {
        'pool': args.pool,
        'binary': args.binary,
        'profile': args.profile,
        'checker': args.checker,
        'gupta': args.gupta,
        'base_controller': args.base_controller,
        'prescreener': args.prescreener,
        'self': __file__,
        'backend_tabulated_ChabrierHHe0275': Path(args.backend) / 'tabulated' / 'ChabrierHHe0275.txt',
        'backend_tabulated_AQUA': Path(args.backend) / 'tabulated' / 'AQUA.txt'
    }
    for key, path in files.items():
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Hash target missing: {path}")
        hashes[key] = sha256_file(p)
    return hashes


def verify_hashes(hashes):
    """Verify current file hashes match recorded."""
    for key, expected in hashes.items():
        path_map = {
            'pool': args.pool,
            'binary': args.binary,
            'profile': args.profile,
            'checker': args.checker,
            'gupta': args.gupta,
            'base_controller': args.base_controller,
            'prescreener': args.prescreener,
            'self': __file__,
            'backend_tabulated_ChabrierHHe0275': Path(args.backend) / 'tabulated' / 'ChabrierHHe0275.txt',
            'backend_tabulated_AQUA': Path(args.backend) / 'tabulated' / 'AQUA.txt'
        }
        current = sha256_file(path_map[key])
        if current != expected:
            raise RuntimeError(f"Hash mismatch for {key}")


def choose_next(history, pool, base):
    candidates_by_id = {c["id"]: c for c in pool["candidates"]}
    
    # First return the first unvisited initial ID in initial list order
    for initial_id in pool["initial"]:
        if not any(h["id"] == initial_id for h in history):
            return {**candidates_by_id[initial_id], "selection_reason": "INITIAL_UNVISITED"}
    
    adaptive_index = len(history) - len(pool["initial"])
    
    # Only on even index, apply physics feedback
    if adaptive_index % 2 == 0:
        # Find most recent record matching criteria
        for record in reversed(history):
            check = record.get("check")
            prescreen_status = record.get("prescreen_status")
            
            is_conflict = False
            if check is not None:
                numerical_status = check.get("numerical_status")
                binary_status = check.get("binary_status")
                if numerical_status == "PASS" and binary_status == "CONFLICT":
                    is_conflict = True
            
            if prescreen_status == "REJECT_SINGLE_PHASE_WITHIN_RADIUS_CAP":
                is_conflict = True
            
            if is_conflict:
                parent = candidates_by_id.get(record["id"])
                if parent is None:
                    continue
                
                parent_zin = parent["zin"]
                parent_zout = parent["zout"]
                parent_features = base._features(parent)
                
                eligible = []
                for candidate in pool["candidates"]:
                    if any(h["id"] == candidate["id"] for h in history):
                        continue
                    if candidate["zin"] == parent_zin and (candidate["zin"] - candidate["zout"]) < (parent_zin - parent_zout):
                        eligible.append(candidate)
                
                if eligible:
                    # Choose nearest eligible by distance
                    nearest = min(eligible, key=lambda c: base._dist(base._features(c), parent_features))
                    return {**nearest, "selection_reason": "PHYSICS_FEEDBACK_REDUCE_GRADIENT"}
                break
    
    # Fall back to base selection
    return base.select_next(history, pool)


def find_archive_match(archive_dir, candidate, identity_hashes):
    """
    Find matching archive entry based on physics parameters and identity hashes.
    
    Args:
        archive_dir: Path to archive directory
        candidate: Dictionary with physics parameters to match
        identity_hashes: Dictionary with identity hashes to verify
    
    Returns:
        Matching entry dictionary or None if no match found
    
    Raises:
        ValueError: If identity hashes don't match or archive is malformed
    """
    from pathlib import Path
    import json
    
    # Read and verify identity hashes
    identity_path = Path(archive_dir) / "evidence" / "final-identity.json"
    try:
        with open(identity_path, 'r') as f:
            identity_data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        raise ValueError(f"Malformed archive: cannot read identity file: {e}")
    
    # Check required hash fields
    required_hash_keys = [
        "binary", "profile", "checker", "gupta", 
        "backend_tabulated_ChabrierHHe0275", "backend_tabulated_AQUA"
    ]
    
    input_hashes = identity_data.get("input_hashes", {})
    for key in required_hash_keys:
        if key not in input_hashes:
            raise ValueError(f"Missing identity hash for key: {key}")
        if key not in identity_hashes:
            raise ValueError(f"Missing current identity hash for key: {key}")
        if input_hashes[key] != identity_hashes[key]:
            raise ValueError(f"Identity hash mismatch for key: {key}")
    
    # Read loop summary
    loop_summary_path = Path(archive_dir) / "evidence" / "loop-summary.json"
    try:
        with open(loop_summary_path, 'r') as f:
            loop_summary = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        raise ValueError(f"Malformed archive: cannot read loop summary: {e}")
    
    history = loop_summary.get("history", [])
    if not isinstance(history, list):
        raise ValueError("Malformed archive: history is not a list")
    
    # Fields to match exactly
    match_fields = ["M", "Fe", "shape", "zout", "zin", "plo_bar", "phi_bar", "precision"]
    
    # Search for matching entry
    for entry in history:
        if not isinstance(entry, dict):
            raise ValueError("Malformed archive: history entry is not a dictionary")
        
        # Check entry structure
        if "parameters" not in entry:
            raise ValueError("Malformed archive: entry missing parameters")
        
        parameters = entry["parameters"]
        if not isinstance(parameters, dict):
            raise ValueError("Malformed archive: parameters is not a dictionary")
        
        # Check if all match fields are present and match
        match = True
        for field in match_fields:
            if field not in parameters:
                raise ValueError(f"Malformed archive: parameters missing field {field}")
            if field not in candidate:
                raise ValueError(f"Candidate missing field {field}")
            if parameters[field] != candidate[field]:
                match = False
                break
        
        if not match:
            continue
        
        # Check status fields
        if entry.get("native_status") != "NATIVE_OK":
            continue
        if entry.get("check_status") != "CHECK_OK":
            continue
        
        check = entry.get("check")
        if not isinstance(check, dict):
            raise ValueError("Malformed archive: check is not a dictionary")
        if check.get("numerical_status") != "PASS":
            continue
        
        # All conditions met, return this entry
        return entry
    
    # No matching entry found
    return None


def verify_archive_case(archive_dir, old_id, case_dir, identity_hashes):
    """Verify and copy archive case files.
    
    Args:
        archive_dir: Path to archive directory
        old_id: Old case ID
        case_dir: New case directory
        identity_hashes: Dict of current identity hashes
    
    Returns:
        Dict with csv_path, meta_path, check_wrapper, source_case, old_id
    
    Raises:
        ValueError: On any error
    """
    import json
    import gzip
    import shutil
    
    source_case = Path(archive_dir) / 'evidence' / 'cases' / old_id
    
    # Check required files exist
    csv_gz_path = source_case / 'OUT.csv.gz'
    meta_path_source = source_case / 'OUT.csv.meta.csv'
    check_path = source_case / 'check.json'
    
    if not csv_gz_path.exists():
        raise ValueError(f"Missing OUT.csv.gz in archive case {old_id}")
    if not meta_path_source.exists():
        raise ValueError(f"Missing OUT.csv.meta.csv in archive case {old_id}")
    if not check_path.exists():
        raise ValueError(f"Missing check.json in archive case {old_id}")
    
    # Read check.json
    try:
        with open(check_path, 'r') as f:
            check_wrapper = json.load(f)
    except Exception as e:
        raise ValueError(f"Failed to read check.json: {e}")
    
    # Verify wrapper status
    if check_wrapper.get('status') != 'CHECK_OK':
        raise ValueError(f"Archive case {old_id} check status is not CHECK_OK")
    
    # Verify result and file hashes
    result = check_wrapper.get('result')
    if result is None:
        raise ValueError(f"Archive case {old_id} missing result")
    
    file_hashes = result.get('file_hashes')
    if file_hashes is None:
        raise ValueError(f"Archive case {old_id} missing file_hashes")
    
    # Check tp and gupta hashes
    if 'tp' not in file_hashes or 'gupta' not in file_hashes:
        raise ValueError(f"Archive case {old_id} missing tp/gupta hashes")
    
    if file_hashes['tp'] != identity_hashes.get("profile"):
        raise ValueError(f"tp hash mismatch for archive case {old_id}")
    if file_hashes['gupta'] != identity_hashes.get('gupta'):
        raise ValueError(f"gupta hash mismatch for archive case {old_id}")
    
    # Create archived directory
    archived_dir = Path(case_dir) / 'archived'
    archived_dir.mkdir(parents=True, exist_ok=True)
    
    # Decompress OUT.csv.gz to archived/OUT.csv
    csv_dest = archived_dir / 'OUT.csv'
    try:
        with gzip.open(csv_gz_path, 'rb') as f_in:
            with open(csv_dest, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
    except Exception as e:
        raise ValueError(f"Failed to decompress OUT.csv.gz: {e}")
    
    # Copy metadata file
    meta_dest = archived_dir / 'OUT.csv.meta.csv'
    try:
        shutil.copy2(meta_path_source, meta_dest)
    except Exception as e:
        raise ValueError(f"Failed to copy metadata: {e}")
    
    # Verify hashes
    csv_hash = sha256_file(csv_dest)
    meta_hash = sha256_file(meta_dest)
    
    if 'csv' not in file_hashes or file_hashes['csv'] != csv_hash:
        raise ValueError(f"CSV hash mismatch for archive case {old_id}")
    if 'meta' not in file_hashes or file_hashes['meta'] != meta_hash:
        raise ValueError(f"Metadata hash mismatch for archive case {old_id}")
    
    return {
        'csv_path': str(csv_dest),
        'meta_path': str(meta_dest),
        'check_wrapper': check_wrapper,
        'source_case': str(source_case),
        'old_id': old_id
    }


def run_base_controller(args, single_pool_path, case_dir):
    native_dir = Path(case_dir) / "native"
    cmd = [
        sys.executable,
        args.base_controller,
        "--pool", str(single_pool_path),
        "--out", str(native_dir),
        "--binary", args.binary,
        "--profile", args.profile,
        "--backend", args.backend,
        "--checker", args.checker,
        "--gupta", args.gupta,
        "--steps", "1",
        "--timeout", str(args.timeout)
    ]
    result = subprocess.run(cmd, capture_output=True, shell=False)
    
    stdout_path = Path(case_dir) / "dispatch.stdout.raw"
    stderr_path = Path(case_dir) / "dispatch.stderr.raw"
    
    with open(stdout_path, "xb") as f:
        f.write(result.stdout)
    with open(stderr_path, "xb") as f:
        f.write(result.stderr)
    
    native_attempt_count = len(list(native_dir.glob("cases/*/STARTED_attempt.json")))
    
    return {
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "native_dir": native_dir,
        "native_attempt_count": native_attempt_count
    }


def classify_native_record(native_record):
    import math
    actual_native_status = native_record.get('native_status')
    actual_check = native_record.get('check')
    if actual_native_status != 'NATIVE_OK':
        return {
            'native_status': actual_native_status,
            'check': actual_check,
            'R_Earth': None,
            'outcome': 'NATIVE_FAILURE'
        }
    if actual_check is None or not isinstance(actual_check, dict):
        return {
            'native_status': actual_native_status,
            'check': actual_check,
            'R_Earth': None,
            'outcome': 'CHECK_FAILURE'
        }
    check_status = native_record.get("check_status")
    numerical_status = actual_check.get('numerical_status')
    if check_status != 'CHECK_OK' or numerical_status != 'PASS':
        return {
            'native_status': actual_native_status,
            'check': actual_check,
            'R_Earth': None,
            'outcome': 'CHECK_FAILURE'
        }
    r_earth = actual_check.get('R_Earth')
    if isinstance(r_earth, bool) or not isinstance(r_earth, (int, float)):
        raise ValueError('R_Earth must be a finite positive number')
    if not math.isfinite(r_earth):
        raise ValueError('R_Earth must be finite')
    if r_earth <= 0:
        raise ValueError('R_Earth must be strictly positive')
    radius_inside_interval = actual_check.get('radius_inside_interval')
    if radius_inside_interval is False:
        outcome = 'RADIUS_INCOMPATIBLE'
    else:
        binary_status = actual_check.get('binary_status')
        if binary_status == 'CONFLICT':
            outcome = 'POST_PHASE_CONFLICT'
        else:
            outcome = 'POSTCHECK_UNRESOLVED'
    return {
        'native_status': actual_native_status,
        'check': actual_check,
        'R_Earth': r_earth,
        'outcome': outcome
    }

def _archive_parameters_match(meta, candidate):
    import math
    
    # Check precision field
    if 'precision' not in candidate:
        raise ValueError('Missing precision field')
    precision = candidate['precision']
    if precision not in ('normal', 'tight'):
        raise ValueError(f'Unsupported precision: {precision}')
    
    expected_tight = 1 if precision == 'tight' else 0
    if meta.get('tight') != expected_tight:
        return False
    
    # Check shape string equality
    if 'shape' not in candidate or meta.get('shape') != candidate['shape']:
        return False
    
    # Define field pairs: (meta_key, candidate_key, transform)
    field_pairs = [
        ('totalM_Earth', 'M', lambda c: c['M']),
        ('Fe_mass', 'Fe', lambda c: c['M'] * c['Fe']),
        ('Zout', 'zout', lambda c: c['zout']),
        ('Zin', 'zin', lambda c: c['zin']),
        ('Plo_bar', 'plo_bar', lambda c: c['plo_bar']),
        ('Phi_bar', 'phi_bar', lambda c: c['phi_bar'])
    ]
    
    for meta_key, cand_key, transform in field_pairs:
        if meta_key not in meta:
            return False
        if cand_key not in candidate:
            return False
        
        expected = meta[meta_key]
        actual = transform(candidate)
        
        # Check finiteness
        if not (math.isfinite(expected) and math.isfinite(actual)):
            return False
        
        # Check tolerance
        tolerance = 1e-12 * max(1.0, abs(expected))
        if abs(expected - actual) > tolerance:
            return False
    
    return True


def verify_archive_parameters(meta,candidate):
    if not _archive_parameters_match(meta,candidate):
        raise ValueError("archive metadata mismatch")
    return True

def main():
    parser = argparse.ArgumentParser(description='Prescreen loop wrapper')
    parser.add_argument('--pool', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--binary', required=True)
    parser.add_argument('--profile', required=True)
    parser.add_argument('--backend', required=True)
    parser.add_argument('--checker', required=True)
    parser.add_argument('--gupta', required=True)
    parser.add_argument('--base-controller', required=True)
    parser.add_argument('--prescreener', required=True)
    parser.add_argument('--steps', type=int, required=True)
    parser.add_argument('--timeout', type=float, default=420)
    parser.add_argument('--radius-cap', type=float, default=2.49)
    parser.add_argument('--no-radius-cap', action='store_true')
    parser.add_argument('--replay-archive', default=None)
    
    global args
    args = parser.parse_args()
    
    if args.no_radius_cap:
        args.radius_cap = None
    
    validate_paths(args)
    validate_numeric_args(args)
    
    # Load modules
    base = load_module('base_controller', args.base_controller)
    prescreener = load_module('prescreener', args.prescreener)
    checker = load_module('checker', args.checker)
    
    # Load pool
    with open(args.pool) as f:
        pool = json.load(f)
    
    # Validate pool
    base.validate_pool(pool)
    base.validate_profile_nodes(pool, args.profile, checker, args.steps)
    
    # Create output directory
    out_dir = Path(args.out)
    out_dir.mkdir(parents=False, exist_ok=False)
    
    # Compute initial hashes
    identity_hashes = compute_identity_hashes(args)
    
    # Save provenance
    provenance = {
        'identity_hashes': identity_hashes,
        'args': vars(args),
        'timestamp': time.time()
    }
    atomic_write_json(out_dir / 'provenance.json', provenance)
    
    # Initialize state
    history = []
    unexplored_ids = set(c['id'] for c in pool['candidates'])
    uncomputed_ids = set(c['id'] for c in pool['candidates'])
    native_launches = 0
    archive_reuses = 0
    prescreen_rejects = 0
    prescreen_seconds = 0.0
    total_wall_seconds = 0.0
    start_time = time.time()
    
    # Main loop
    for step in range(args.steps):
        verify_hashes(identity_hashes)
        
        candidate = choose_next(history, pool, base)
        if candidate is None:
            break
        
        candidate_id = candidate['id']
        unexplored_ids.discard(candidate_id)
        
        # Create case directory
        case_dir = out_dir / 'cases' / candidate_id
        case_dir.mkdir(parents=True, exist_ok=False)
        
        # Run prescreener
        prescreen_start = time.time()
        prescreen_result = prescreener.screen(
            candidate, args.profile, args.checker, args.gupta,
            radius_cap=args.radius_cap
        )
        prescreen_elapsed = time.time() - prescreen_start
        prescreen_seconds += prescreen_elapsed
        
        # Save prescreen result
        prescreen_data = {
            'candidate': candidate,
            'result': prescreen_result,
            'elapsed_seconds': prescreen_elapsed
        }
        atomic_write_json(case_dir / 'prescreen.json', prescreen_data)
        
        record = {
            'id': candidate_id,
            'parameters': {k: candidate[k] for k in ['M', 'Fe', 'shape', 'zout', 'zin', 'plo_bar', 'phi_bar', 'precision']},
            'selection_reason': candidate.get('selection_reason', 'UNKNOWN'),
            'prescreen_status': prescreen_result.get('status'),
            'prescreen_elapsed': prescreen_elapsed,
            'native_status': None,
            'check': None,
            'R_Earth': None,
            'outcome': None,
            'native_launches': 0,
            'archive_reuses': 0
        }
        
        if prescreen_result.get('status') == 'REJECT_SINGLE_PHASE_WITHIN_RADIUS_CAP':
            record['native_status'] = 'NOT_RUN_PRESCREEN'
            record['outcome'] = 'PRESCREEN_REJECT'
            record['prescreen_reject'] = True
            prescreen_rejects += 1
            record['R_Earth'] = None
            record['check'] = None
        else:
            # Try archive reuse if requested
            archive_reused = False
            if args.replay_archive:
                archive_match = find_archive_match(args.replay_archive, candidate, identity_hashes)
                if archive_match:
                    old_id = archive_match.get('id')
                    archive_data = verify_archive_case(
                        args.replay_archive, old_id, case_dir, identity_hashes
                    )
                    if archive_data:
                        verify_archive_parameters(checker._read_meta(archive_data["meta_path"]), candidate)

                        # Re-run checker
                        check_result = checker.check(
                            archive_data['csv_path'],
                            args.profile,
                            args.gupta
                        )
                        
                        check_json = {
                            'status': 'CHECK_OK',
                            'result': check_result
                        }
                        atomic_write_json(case_dir / 'check.json', check_json)
                        
                        archive_reuse_data = {
                            'source_archive': args.replay_archive,
                            'source_case': archive_data['source_case'],
                            'old_id': old_id,
                            'old_parameters': archive_match.get('parameters'),
                            'file_hashes': archive_data['check_wrapper']['result']['file_hashes']
                        }
                        atomic_write_json(case_dir / 'archive-reuse.json', archive_reuse_data)
                        
                        record['native_status'] = 'ARCHIVE_REUSED'
                        record['check'] = check_result
                        record['R_Earth'] = check_result.get('R_Earth')
                        record['archive_reuses'] = 1
                        record['outcome'] = 'ARCHIVE_REUSED'
                        archive_reuses += 1
                        archive_reused = True
                        uncomputed_ids.discard(candidate_id)
                
                if not archive_reused:
                    record['native_status'] = 'NOT_RUN'
                    record['outcome'] = 'NEEDS_NATIVE_ARCHIVE_MISSING'
            
            if not archive_reused and not args.replay_archive:
                # Run native controller
                single_pool = {
                    'candidates': [candidate],
                    'initial': [candidate_id]
                }
                single_pool_path = case_dir / 'single-pool.json'
                atomic_write_json(single_pool_path, single_pool)
                
                dispatch_result = run_base_controller(args, single_pool_path, case_dir)
                
                # Save dispatch logs
                dispatch_log = {
                    'returncode': dispatch_result['returncode'],
                    'stdout': dispatch_result['stdout'].decode('utf-8', errors='replace'),
                    'stderr': dispatch_result['stderr'].decode('utf-8', errors='replace')
                }
                atomic_write_json(case_dir / 'dispatch.json', dispatch_log)
                
                native_launches += dispatch_result["native_attempt_count"]
                record["native_launches"] = dispatch_result["native_attempt_count"]
                
                # Read native summary
                summary_path = dispatch_result['native_dir'] / 'summary.json'
                if summary_path.exists() and dispatch_result['returncode'] == 0:
                    with open(summary_path) as f:
                        native_summary = json.load(f)
                    
                    native_history = native_summary.get('history', [])
                    if native_history:
                        native_record = native_history[0]
                        record.update(classify_native_record(native_record))
                        if isinstance(record.get('check'), dict) and record['check'].get('numerical_status') == 'PASS':
                            uncomputed_ids.discard(candidate_id)
                    else:
                        record['native_status'] = 'FAILED'
                        record['outcome'] = 'NUMERICAL_OR_CONTROL_FAILURE'
                else:
                    record['native_status'] = 'FAILED'
                    record['outcome'] = 'NUMERICAL_OR_CONTROL_FAILURE'
        
        history.append(record)
        
        # Save intermediate results
        results = {
            'history': history,
            'unexplored_ids': sorted(unexplored_ids),
            'uncomputed_ids': sorted(uncomputed_ids),
            'native_launches': native_launches,
            'archive_reuses': archive_reuses,
            'prescreen_rejects': prescreen_rejects,
            'prescreen_seconds': prescreen_seconds,
            'total_wall_seconds': time.time() - start_time,
            'physical_equilibrium_certified': False,
            'timing_only_not_speedup_proof': True
        }
        atomic_write_json(out_dir / 'results.json', results)
    
    # Final verification
    verify_hashes(identity_hashes)
    
    # Final results
    final_results = {
        'history': history,
        'unexplored_ids': sorted(unexplored_ids),
        'uncomputed_ids': sorted(uncomputed_ids),
        'native_launches': native_launches,
        'archive_reuses': archive_reuses,
        'prescreen_rejects': prescreen_rejects,
        'prescreen_seconds': prescreen_seconds,
        'total_wall_seconds': time.time() - start_time,
        'physical_equilibrium_certified': False,
        'timing_only_not_speedup_proof': True
    }
    atomic_write_json(out_dir / 'results.json', final_results)
    atomic_write_json(out_dir / 'summary.json', final_results)


if __name__ == '__main__':
    main()