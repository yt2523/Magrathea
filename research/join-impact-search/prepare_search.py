#!/usr/bin/env python3
"""Prepare search grid and prescreen thermal profiles for binary phase conflict."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import study_runner as runner

# Existing immutable scientific modules (import only)
REPO = Path('D:/Codex/downloads/subneptune-research-workflow')
ALLOC_SEARCH = REPO / 'research' / 'allocation-search'
PHASE_PRESCREEN = REPO / 'research' / 'phase-prescreen'
if str(ALLOC_SEARCH) not in sys.path:
    sys.path.insert(0, str(ALLOC_SEARCH))
if str(PHASE_PRESCREEN) not in sys.path:
    sys.path.insert(0, str(PHASE_PRESCREEN))

import gupta_boundary as g  # type: ignore
from phase_prescreen import guaranteed_envelope_pressure, robust_conflict  # type: ignore


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_json(path: Path) -> Dict[str, Any]:
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)


def _atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
    tmp = path.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.flush()
    tmp.replace(path)


def _verify_config(node: Dict[str, Any], manifest: Dict[str, Any]) -> Dict[str, Any]:
    cfg_path = Path(node['config_file'])
    if not cfg_path.is_file():
        raise FileNotFoundError(f"Config missing: {cfg_path}")
    actual = _sha256_file(cfg_path)
    if actual != node['config_sha256']:
        raise ValueError(f"Config SHA mismatch for {node['id']}: {actual} != {node['config_sha256']}")
    cfg = _load_json(cfg_path)
    if cfg.get('id') != node['id']:
        raise ValueError(f"Config id mismatch: {cfg.get('id')} != {node['id']}")
    return cfg


def _receipt_hashes(receipt: Dict[str, Any]) -> Tuple[str, str, str, str]:
    """Return (config, native_exe, thermal_exe, potential, outer_tp) hashes from receipt."""
    hashes = receipt.get('hashes', {})
    return (
        hashes['config'],
        hashes['native_exe'],
        hashes['thermal_exe'],
        hashes['potential'],
        hashes['outer_tp'],
    )


def _verify_prepared_reuse(node: Dict[str, Any], cfg: Dict[str, Any]) -> bool:
    """Verify existing prepared receipt matches config semantics and output hashes."""
    receipt_path = ROOT / 'prepared' / node['id'] / 'receipt.json'
    if not receipt_path.is_file():
        return False
    receipt = _load_json(receipt_path)
    if receipt.get('status') != 'PREPARED':
        return False
    # Config semantic hash: stable JSON of ENTIRE config
    semantic_bytes = json.dumps(cfg, sort_keys=True).encode('utf-8')
    semantic_hash = _sha256_bytes(semantic_bytes)
    r_cfg, r_native, r_thermal, r_potential, r_outer = _receipt_hashes(receipt)
    if r_cfg != semantic_hash:
        return False
    # Verify actual output files
    prep_dir = ROOT / 'prepared' / node['id']
    for fname, expected in [('thermal.csv', receipt.get('thermal_csv_sha256')),
                            ('profile.csv', receipt.get('profile_csv_sha256')),
                            ('thermal.csv.thermo.csv', receipt.get('thermo_csv_sha256'))]:
        fp = prep_dir / fname
        if not fp.is_file():
            return False
        if not expected or _sha256_file(fp) != expected:
            return False
    # Verify case.json semantics
    case_path = prep_dir / 'case.json'
    if not case_path.is_file():
        return False
    case_data = _load_json(case_path)
    case_bytes = json.dumps(case_data, sort_keys=True).encode('utf-8')
    if _sha256_bytes(case_bytes) != receipt.get('hashes', {}).get('config'):
        return False
    return True


def _verify_warmstart(node_id: str, warm: Dict[str, Any]) -> bool:
    """Verify archived warmstart raw CSV hash and thermal hash."""
    archive = Path(warm['archive_case'])
    raw_csv = archive / 'OUT.csv'
    if not raw_csv.is_file():
        return False
    if _sha256_file(raw_csv) != warm['raw_csv_sha256']:
        return False
    # Verify thermal.csv in ROOT/prepared/node_id/ matches expected hash exactly
    thermal = ROOT / 'prepared' / node_id / 'thermal.csv'
    if not thermal.is_file():
        return False
    if _sha256_file(thermal) != warm['expected_thermal_sha256']:
        return False
    return True


def _prescreen_thermal(node_id: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Run finite-node phase conflict prescreen on prepared thermal profile."""
    thermal_path = ROOT / 'prepared' / node_id / 'thermal.csv'
    if not thermal_path.is_file():
        return {'screen': 'THERMAL_UNKNOWN', 'safe_witness': None, 'counts': {},
                'guaranteed_GPa': None}

    candidate = {
        'M': cfg['M'],
        'Fe': cfg['Fe'],
        'zout': cfg['Zout'],
        'zin': cfg['Zin'],
        'plo_bar': cfg.get('Plo_bar', 1e5),
        'phi_bar': cfg.get('Phi_bar', 1e6),
        'shape': cfg.get('shape', 'smooth'),
    }
    bound = guaranteed_envelope_pressure(candidate, 2.49)
    limit = bound['P_lower_GPa']

    counts = {'total': 0, 'binary_two_phase': 0, 'robust_conflict': 0, 'within_limit': 0}
    safe_witness = None

    with thermal_path.open('r', encoding='utf-8') as f:
        header = f.readline().strip().split(',')
        # Expected columns: P_bar, T, Z (order may vary)
        p_idx = header.index('P_bar')
        t_idx = header.index('T_K')
        z_idx = header.index('Z')
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split(',')
            P_bar = float(parts[p_idx])
            T = float(parts[t_idx])
            Z = float(parts[z_idx])
            P_GPa = P_bar * 1e-4
            counts['total'] += 1
            if P_GPa > limit:
                continue
            counts['within_limit'] += 1
            x = g.binary_x_from_Z(Z)
            ph = g.classify(P_GPa, T, x)
            if ph.get('status') == 'BINARY_TWO_PHASE_FAVORED':
                counts['binary_two_phase'] += 1
                if robust_conflict(ph, x):
                    counts['robust_conflict'] += 1
                    if safe_witness is None:
                        safe_witness = {
                            'P_GPa': P_GPa,
                            'T_K': T,
                            'Z': Z,
                            'x': x,
                            'phase': ph,
                        }

    screen = 'CONFLICT' if safe_witness is not None else 'NO_WITNESS'
    return {'screen': screen, 'safe_witness': safe_witness, 'counts': counts,
            'guaranteed_GPa': limit}


def _prepare_node(node: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Prepare a single node, reusing verified existing receipt if possible."""
    node_id = node['id']
    if _verify_prepared_reuse(node, cfg):
        receipt = _load_json(ROOT / 'prepared' / node_id / 'receipt.json')
        return {'id': node_id, 'prepare_status': 'PREPARED',
                'prepare_wall_seconds': receipt.get('wall_time_seconds', 0.0),
                'reused': True}

    receipt_path = ROOT / 'prepared' / node_id / 'receipt.json'
    if receipt_path.is_file():
        receipt = _load_json(receipt_path)
        if receipt.get('status') == 'PREPARED':
            # Hash mismatch - do not silently reuse
            raise ValueError(f"Prepared receipt hash mismatch for {node_id}")
        # Failed prior prep remains UNKNOWN
        return {'id': node_id, 'prepare_status': 'UNKNOWN', 'prepare_wall_seconds': 0.0,
                'reused': False}

    t0 = time.time()
    receipt = runner.prepare(ROOT, cfg)
    wall = time.time() - t0
    status = receipt.get('status', 'UNKNOWN')
    if status == 'PREPARED':
        # Verify outputs exist
        prep_dir = ROOT / 'prepared' / node_id
        for fname in ['receipt.json', 'thermal.csv', 'profile.csv', 'thermal.csv.thermo.csv', 'case.json']:
            if not (prep_dir / fname).is_file():
                status = 'UNKNOWN'
                break
    return {'id': node_id, 'prepare_status': status, 'prepare_wall_seconds': wall,
            'reused': False}


def main() -> None:
    # Validate ROOT directory and config IDs
    if not ROOT.is_dir():
        raise ValueError(f'ROOT directory does not exist: {ROOT}')
    manifest_path = ROOT / 'search' / 'manifest.json'
    manifest = _load_json(manifest_path)
    manifest_sha = _sha256_file(manifest_path)
    protocol_path = ROOT / 'search' / 'PROTOCOL.md'
    protocol_sha = _sha256_file(protocol_path)
    
    # Validate config IDs match runner.validate_id
    for node in manifest['nodes']:
        if not runner.validate_id(node['id']):
            raise ValueError(f"Invalid node ID: {node['id']}")
        # Resolve config paths inside ROOT
        cfg_path = Path(node['config_file'])
        if not cfg_path.is_absolute():
            node['config_file'] = str(ROOT / cfg_path)

    # Verify manifest/protocol hash if present in manifest
    if manifest.get('protocol_sha256') and manifest['protocol_sha256'] != protocol_sha:
        raise ValueError('Protocol SHA mismatch')

    # Verify warmstarts (moved after prepare jobs)

    nodes = manifest['nodes']
    results: Dict[str, Dict[str, Any]] = {}
    t_start = time.time()

    # Prepare nodes with max 2 threads
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {}
        for node in nodes:
            cfg = _verify_config(node, manifest)
            futures[executor.submit(_prepare_node, node, cfg)] = node['id']

        for future in as_completed(futures):
            node_id = futures[future]
            try:
                prep_result = future.result()
            except Exception as e:
                prep_result = {'id': node_id, 'prepare_status': 'UNKNOWN',
                               'prepare_wall_seconds': 0.0, 'reused': False,
                               'error': str(e)}
            results[node_id] = prep_result
            print(f"Prepared {node_id}: {prep_result['prepare_status']}", flush=True)

    # Verify warmstarts after all prepare jobs
    for warm_id, warm in manifest.get('warmstarts', {}).items():
        if not _verify_warmstart(warm_id, warm):
            raise ValueError(f'Warmstart verification failed: {warm_id}')

    # Prescreen all prepared nodes
    for node in nodes:
        node_id = node['id']
        prep = results.get(node_id, {})
        if prep.get('prepare_status') == 'PREPARED':
            cfg = _verify_config(node, manifest)
            screen_result = _prescreen_thermal(node_id, cfg)
            prep.update(screen_result)
            # Add curve hash
            thermal_path = ROOT / 'prepared' / node_id / 'thermal.csv'
            prep['curve_sha256'] = _sha256_file(thermal_path)
        else:
            prep['screen'] = 'THERMAL_UNKNOWN'
            prep['safe_witness'] = None
            prep['counts'] = {}
            prep['guaranteed_GPa'] = None
            prep['curve_sha256'] = None
        print(f"Prescreen {node_id}: {prep.get('screen')}", flush=True)

    wall = time.time() - t_start
    report = {
        'manifest_sha256': manifest_sha,
        'protocol_sha256': protocol_sha,
        'source_code_sha256': _sha256_file(Path(__file__)),
        'wall_seconds': wall,
        'nodes': results,
    }

    out_path = ROOT / 'search' / 'prepared-grid.json'
    if out_path.is_file():
        existing = _load_json(out_path)
        if existing.get('manifest_sha256') == manifest_sha:
            print('prepared-grid.json already completed for this manifest; no duplicate prep.', flush=True)
            return
    _atomic_write_json(out_path, report)
    print(f'Saved prepared-grid.json with {len(nodes)} nodes', flush=True)


if __name__ == '__main__':
    main()
