import json
import math
import time
import hashlib
import importlib
import argparse
import sys
from pathlib import Path

# Constants (cgs)
G = 6.67384e-8
ME = 5.9722e27
RE = 6.3781e8
PI_UPPER = 22.0 / 7.0
SURFACE_PRESSURE_BAR = 0.1
SURFACE_PRESSURE_GPA = 1e-5
HELIUM_Y = 0.275

def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def _validate_candidate(candidate):
    if not isinstance(candidate, dict):
        raise ValueError('candidate must be a dict')
    required = ['M', 'Fe', 'zout', 'zin', 'plo_bar', 'phi_bar', 'shape']
    for key in required:
        if key not in candidate:
            raise ValueError(f'missing key: {key}')
    M = candidate['M']
    Fe = candidate['Fe']
    zout = candidate['zout']
    zin = candidate['zin']
    plo = candidate['plo_bar']
    phi = candidate['phi_bar']
    shape = candidate['shape']
    numeric = [M, Fe, zout, zin, plo, phi]
    for val in numeric:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError('numeric fields must be finite non-bool numbers')
        if not math.isfinite(val):
            raise ValueError('numeric fields must be finite')
    if not (M > 0):
        raise ValueError('M must be > 0')
    if not (0.20001 < Fe < 1):
        raise ValueError('Fe must be in (0.20001, 1)')
    if not (0 <= zout <= zin <= 1):
        raise ValueError('require 0 <= zout <= zin <= 1')
    if not (0 < plo < phi):
        raise ValueError('require 0 < plo_bar < phi_bar')
    if not isinstance(shape, str) or shape not in ('linear', 'smooth'):
        raise ValueError("shape must be 'linear' or 'smooth'")
    return M, Fe, zout, zin, plo, phi, shape

def validate_radius_cap(value):
    import math
    if value is None:
        return value
    if isinstance(value, bool):
        raise ValueError('radius_cap must be a finite positive number, not bool')
    if not isinstance(value, (int, float)):
        raise ValueError('radius_cap must be a finite positive number')
    if not math.isfinite(value):
        raise ValueError('radius_cap must be finite')
    if value <= 0:
        raise ValueError('radius_cap must be strictly positive')
    return value

def guaranteed_envelope_pressure(candidate, radius_cap, reference_pressure_bar=0.1, 
                                model_kind="core_plus_continuous_envelope"):
    """Compute conservative lower bound on envelope pressure at radius_cap."""
    validate_radius_cap(radius_cap)
    if reference_pressure_bar != 0.1 or model_kind != "core_plus_continuous_envelope":
        return {
            'proof_available': False,
            'P_lower_GPa': None,
            'reason': 'DEFER: no safe prior proof for non-default reference pressure or model kind'
        }
    
    if radius_cap is None:
        return {
            'proof_available': False,
            'P_lower_GPa': None,
            'reason': 'missing radius_cap'
        }
    
    try:
        M, Fe, _, _, _, _, _ = _validate_candidate(candidate)
    except ValueError as e:
        return {
            'proof_available': False,
            'P_lower_GPa': None,
            'reason': f'invalid candidate: {e}'
        }
    
    # Domain check
    if not (0.1 <= M <= 1000):
        return {
            'proof_available': False,
            'P_lower_GPa': None,
            'reason': f'M={M} outside ordinary domain [0.1, 1000]'
        }
    if not (0.1 <= radius_cap <= 100):
        return {
            'proof_available': False,
            'P_lower_GPa': None,
            'reason': f'radius_cap={radius_cap} outside ordinary domain [0.1, 100]'
        }
    if 1 - Fe < 1e-6:
        return {
            'proof_available': False,
            'P_lower_GPa': None,
            'reason': '1-Fe < 1e-6, envelope mass fraction too small'
        }
    
    # Compute bound: Pb >= Ps + G*M^2*(1-Fe)*(1+Fe)/(8*pi*Rcap^4)
    # Use PI_UPPER to weaken bound (larger denominator -> smaller increment)
    try:
        R_cgs = radius_cap * RE
        M_cgs = M * ME
        increment = G * M_cgs**2 * (1 - Fe) * (1 + Fe) / (8 * PI_UPPER * R_cgs**4)
        # Convert to GPa (1 dyn/cm^2 = 1e-10 GPa)
        increment_GPa = increment * 1e-10
        # Apply numerical guard
        increment_GPa *= (1 - 1e-10)
        
        P_lower_GPa = SURFACE_PRESSURE_GPA + increment_GPa
        
        if not math.isfinite(P_lower_GPa):
            return {
                'proof_available': False,
                'P_lower_GPa': None,
                'reason': 'non-finite computed bound'
            }
        
        return {
            'proof_available': True,
            'P_lower_GPa': P_lower_GPa,
            'reason': 'computed',
            'assumptions': {
                'positive_density_hydrostatic': True,
                'core_plus_continuous_envelope': True,
                'R_le_Rcap': True,
                'surface_pressure_bar': 0.1,
                'PI_UPPER': PI_UPPER,
                'numerical_guard': 1 - 1e-10,
                'G_cgs': G,
                'ME_g': ME,
                'RE_cm': RE
            }
        }
    except (OverflowError, ZeroDivisionError):
        return {
            'proof_available': False,
            'P_lower_GPa': None,
            'reason': 'overflow/underflow in bound computation'
        }

def _hash_dict(d):
    s = json.dumps(d, sort_keys=True, allow_nan=False, separators=(',', ':'))
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def _hash_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()

def _load_module_from_path(path, module_name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def _read_tp_safe(checker, path):
    data = checker._read_tp(path)
    if not isinstance(data, list) or len(data) == 0:
        raise ValueError('_read_tp must return a non-empty list')
    for item in data:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError('each item must be a pair (P_bar, T_K)')
        P_bar, T_K = item
        if not isinstance(P_bar, (int, float)) or isinstance(P_bar, bool):
            raise ValueError('P_bar must be a number')
        if not isinstance(T_K, (int, float)) or isinstance(T_K, bool):
            raise ValueError('T_K must be a number')
    first_pressure = data[0][0]
    last_pressure = data[-1][0]
    if not (first_pressure <= 0.1 <= last_pressure):
        raise ValueError('pressure range must include 0.1 bar')
    return data

def _evaluate_tp_safe(checker, pts, P_bar):
    return checker._evaluate_tp(pts, P_bar)

def _law_safe(checker, meta, P_GPa):
    return checker._law(meta, P_GPa)

def _binary_x_from_Z(gupta, Z, Y=HELIUM_Y):
    return gupta.binary_x_from_Z(Z, Y)

def _classify_safe(gupta, P_GPa, T_K, x):
    return gupta.classify(P_GPa, T_K, x)

def _build_sampling_pressures(tp_points, checker, meta, points_per_decade):
    """Build sorted list of sampling pressures in GPa."""
    if not (8 <= points_per_decade <= 512):
        raise ValueError("points_per_decade must be in [8, 512]")
    
    # Extract TP pressures
    tp_pressures_bar = [p for p, _ in tp_points]
    tp_pressures_gpa = [p * 1e-4 for p in tp_pressures_bar]  # bar to GPa
    
    # Surface pressure
    surface_gpa = SURFACE_PRESSURE_GPA
    
    # TP max
    tp_max_gpa = max(tp_pressures_gpa) if tp_pressures_gpa else surface_gpa
    
    if tp_max_gpa < surface_gpa:
        raise ValueError("TP does not cover surface pressure 0.1 bar")
    
    # Filter to >= surface
    tp_pressures_gpa = [p for p in tp_pressures_gpa if p >= surface_gpa]
    
    # Log grid
    log_surface = math.log10(surface_gpa)
    log_max = math.log10(tp_max_gpa)
    n_decades = log_max - log_surface
    n_points = max(2, int(math.ceil(n_decades * points_per_decade)))
    
    log_grid = []
    for i in range(n_points + 1):
        log_p = log_surface + (log_max - log_surface) * i / n_points
        log_grid.append(10**log_p)
    
    # Z(P) break pressures
    z_breaks = []
    if meta['shape'] in ('linear', 'smooth'):
        plo_gpa = meta['Plo_bar'] * 1e-4
        phi_gpa = meta['Phi_bar'] * 1e-4
        if surface_gpa <= plo_gpa <= tp_max_gpa:
            z_breaks.append(plo_gpa)
        if surface_gpa <= phi_gpa <= tp_max_gpa:
            z_breaks.append(phi_gpa)
    
    # Gupta boundaries
    gupta_boundaries = [0.25, 2000.0]  # GPa
    for b in gupta_boundaries:
        if surface_gpa <= b <= tp_max_gpa:
            z_breaks.append(b)
    
    # Combine all
    all_pressures = set(tp_pressures_gpa)
    all_pressures.update(log_grid)
    all_pressures.update(z_breaks)
    all_pressures.add(surface_gpa)
    all_pressures.add(tp_max_gpa)
    
    # Add T=750/6000K crossings
    for i in range(len(tp_points) - 1):
        p1, t1 = tp_points[i]
        p2, t2 = tp_points[i + 1]
        p1_gpa = p1 * 1e-4
        p2_gpa = p2 * 1e-4
        
        if p1_gpa < surface_gpa or p2_gpa > tp_max_gpa:
            continue
        
        # Linear interpolation in logP vs T
        if t1 == t2:
            continue
        
        for target_T in [750.0, 6000.0]:
            if (t1 - target_T) * (t2 - target_T) < 0:
                # Crossing exists
                log_p1 = math.log10(max(p1_gpa, 1e-10))
                log_p2 = math.log10(max(p2_gpa, 1e-10))
                frac = (target_T - t1) / (t2 - t1)
                log_p_cross = log_p1 + frac * (log_p2 - log_p1)
                p_cross = 10**log_p_cross
                if surface_gpa <= p_cross <= tp_max_gpa:
                    all_pressures.add(p_cross)
    
    # Sort
    sorted_pressures = sorted(all_pressures)
    
    # Add geometric midpoints
    final_pressures = []
    for i in range(len(sorted_pressures) - 1):
        final_pressures.append(sorted_pressures[i])
        mid = math.sqrt(sorted_pressures[i] * sorted_pressures[i + 1])
        final_pressures.append(mid)
    final_pressures.append(sorted_pressures[-1])
    
    return sorted(final_pressures)

def robust_conflict(result, x):
    import math
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x):
        raise ValueError('x must be a finite non-boolean number')
    if not isinstance(result, dict):
        raise ValueError('result must be a dict')
    if 'x_low' not in result or 'x_high' not in result:
        raise ValueError('result must contain x_low and x_high')
    x_low = result['x_low']
    x_high = result['x_high']
    if not isinstance(x_low, (int, float)) or isinstance(x_low, bool) or not math.isfinite(x_low):
        raise ValueError('x_low must be a finite non-boolean number')
    if not isinstance(x_high, (int, float)) or isinstance(x_high, bool) or not math.isfinite(x_high):
        raise ValueError('x_high must be a finite non-boolean number')
    if not (0 <= x_low < x_high <= 1):
        raise ValueError('bounds must satisfy 0 <= x_low < x_high <= 1')
    if not (0 <= x <= 1):
        raise ValueError('x must be between 0 and 1 inclusive')
    return (x_low, x_high, x_low + 1e-8 < x < x_high - 1e-8)

def screen(candidate, profile_path, checker_path, gupta_path, radius_cap=2.49,
           points_per_decade=64, reference_pressure_bar=0.1,
           model_kind="core_plus_continuous_envelope"):
    """Run prescreen and return JSON-safe report."""
    start_time = time.time()
    
    # Validate candidate
    try:
        M, Fe, zout, zin, plo, phi, shape = _validate_candidate(candidate)
    except ValueError as e:
        raise ValueError(f"Invalid candidate: {e}")
    
    # Compute proof
    proof = guaranteed_envelope_pressure(candidate, radius_cap, reference_pressure_bar, model_kind)
    
    # Load modules
    try:
        checker = _load_module_from_path(checker_path, 'checker_module')
        gupta = _load_module_from_path(gupta_path, 'gupta_module')
    except Exception as e:
        raise RuntimeError(f"Failed to load modules: {e}")
    
    # Read TP
    try:
        tp_points = _read_tp_safe(checker, profile_path)
    except Exception as e:
        raise RuntimeError(f"Failed to read TP: {e}")
    
    # Build meta
    meta = {
        'shape': shape,
        'Zout': zout,
        'Zin': zin,
        'Plo_bar': plo,
        'Phi_bar': phi
    }
    
    # Build sampling pressures
    try:
        sampling_pressures = _build_sampling_pressures(tp_points, checker, meta, points_per_decade)
    except Exception as e:
        raise RuntimeError(f"Failed to build sampling: {e}")
    
    # Compute max logP spacing
    max_log_spacing = 0.0
    for i in range(len(sampling_pressures) - 1):
        if sampling_pressures[i] > 0 and sampling_pressures[i + 1] > 0:
            spacing = math.log10(sampling_pressures[i + 1]) - math.log10(sampling_pressures[i])
            max_log_spacing = max(max_log_spacing, spacing)
    
    # Sample and classify
    counts = {
        'BINARY_NO_GAP': 0,
        'BINARY_SINGLE_PHASE_PERMITTED': 0,
        'BINARY_TWO_PHASE_FAVORED': 0,
        'UNKNOWN_OUTSIDE_PAPER_DOMAIN': 0,
        'ambiguous': 0,
        'errors': 0
    }
    
    safe_witnesses = []
    deep_witnesses = []
    sampled_conflicts = []
    
    tp_max_gpa = max([p * 1e-4 for p, _ in tp_points])
    
    for P_GPa in sampling_pressures:
        try:
            # Evaluate T
            T_K = _evaluate_tp_safe(checker, tp_points, P_GPa * 1e4)  # GPa to bar
            
            # Evaluate Z
            Z, dZ = _law_safe(checker, meta, P_GPa)
            
            # Convert to binary mole fraction
            x = _binary_x_from_Z(gupta, Z, HELIUM_Y)
            
            # Classify
            result = _classify_safe(gupta, P_GPa, T_K, x)
            status = result['status']
            
            if result['status'] not in ('BINARY_NO_GAP', 'BINARY_SINGLE_PHASE_PERMITTED', 'BINARY_TWO_PHASE_FAVORED', 'UNKNOWN_OUTSIDE_PAPER_DOMAIN'):
                raise RuntimeError(f"Unexpected status: {status}")
            
            counts[status] += 1
            
            # Check for robust conflict
            if status == 'BINARY_TWO_PHASE_FAVORED':
                x_low, x_high, is_robust = robust_conflict(result, x)
                if is_robust:
                    # Robust conflict
                    witness = {
                        'P_GPa': P_GPa,
                        'T_K': T_K,
                        'Z': Z,
                        'x': x,
                        'x_low': x_low,
                        'x_high': x_high,
                        'phase_status': status,
                        'range_membership': 'robust',
                        'reason': 'robust_two_phase'
                    }
                    
                    sampled_conflicts.append(witness)
                    
                    # Check if safe (within proven envelope)
                    if proof['proof_available'] and P_GPa <= proof['P_lower_GPa'] * (1 - 1e-10) and P_GPa >= SURFACE_PRESSURE_GPA:
                        if len(safe_witnesses) < 8:
                            witness['range_membership'] = 'GUARANTEED_FOR_RADIUS_CAP'
                            safe_witnesses.append(witness)
                    else:
                        if len(deep_witnesses) < 8:
                            witness_copy = witness.copy()
                            witness_copy['reason'] = 'deep_unproven'
                            witness_copy['range_membership'] = 'NOT_PROVEN_IN_ENVELOPE'
                            deep_witnesses.append(witness_copy)
                else:
                    counts['ambiguous'] += 1
        except Exception as e:
            raise
    
    # Determine status
    if len(safe_witnesses) > 0:
        status = 'REJECT_SINGLE_PHASE_WITHIN_RADIUS_CAP'
        native_required = False
    elif len(deep_witnesses) > 0:
        status = 'NEEDS_NATIVE_DEEP_CONFLICT_UNPROVEN'
        native_required = True
    else:
        status = 'NEEDS_NATIVE_NO_SAMPLED_SAFE_CONFLICT'
        native_required = True
    
    # Check if bound exceeds TP max
    required_prior_range_not_covered = False
    if proof['proof_available'] and proof['P_lower_GPa'] > tp_max_gpa:
        required_prior_range_not_covered = True
    
    # Compute hashes
    candidate_physics = {k: candidate[k] for k in ['M', 'Fe', 'zout', 'zin', 'plo_bar', 'phi_bar', 'shape']}
    
    report = {
        'status': status,
        'native_required': native_required,
        'R_Earth': None,
        'numerical_status': 'NOT_RUN',
        'physical_equilibrium_certified': False,
        'continuous_phase_pass': False,
        'helium_status': 'UNKNOWN_HELIUM',
        'thermal_status': 'UNKNOWN_MIXED_THERMAL_CLOSURE',
        'proof': proof,
        'radius_cap': radius_cap,
        'radius_reference_bar': 0.1,
        'rejection_scope': 'Only excludes specified single-phase Z(P)/TP candidate satisfying R<=Rcap; not bulk composition, multi-phase alternatives, or intrinsic validity without Rcap',
        'counts': counts,
        'witnesses': {
            'safe': safe_witnesses,
            'deep_unproven': deep_witnesses
        },
        'sampling': {
            'sample_count': len(sampling_pressures),
            'max_logP_spacing': max_log_spacing,
            'points_per_decade': points_per_decade,
            'method': 'TP nodes + log grid + Z breaks + Gupta boundaries + T crossings + midpoints',
            'limitations': 'Finite sampling can find conflict but never prove no conflict'
        },
        'input_hashes': {
            'candidate_physics': _hash_dict(candidate_physics),
            'profile': _hash_file(profile_path),
            'checker': _hash_file(checker_path),
            'gupta': _hash_file(gupta_path),
            'self_module': _hash_file(__file__) if __file__ else None
        },
        'elapsed_seconds': time.time() - start_time,
        'source_pressure_domain': {
            'surface_GPa': SURFACE_PRESSURE_GPA,
            'TP_max_GPa': tp_max_gpa
        },
        'required_prior_range_not_covered': required_prior_range_not_covered
    }
    
    # Add sampled conflict range
    if sampled_conflicts:
        report['sampled_conflict_range'] = {
            'min_P_GPa': min(w['P_GPa'] for w in sampled_conflicts),
            'max_P_GPa': max(w['P_GPa'] for w in sampled_conflicts)
        }
    
    return report

def main():
    parser = argparse.ArgumentParser(description='Phase prescreen')
    parser.add_argument('--candidate', required=True, help='JSON file with candidate')
    parser.add_argument('--profile', required=True, help='TP profile path')
    parser.add_argument('--checker', required=True, help='Checker module path')
    parser.add_argument('--gupta', required=True, help='Gupta module path')
    parser.add_argument('--out', required=True, help='Output JSON path')
    parser.add_argument('--radius-cap', type=float, default=2.49)
    parser.add_argument('--no-radius-cap', action='store_true')
    parser.add_argument('--points-per-decade', type=int, default=64)
    
    args = parser.parse_args()
    
    # Load candidate
    with open(args.candidate, 'r') as f:
        candidate = json.load(f)
    
    radius_cap = None if args.no_radius_cap else args.radius_cap
    
    # Run screen
    report = screen(candidate, args.profile, args.checker, args.gupta,
                    radius_cap=radius_cap, points_per_decade=args.points_per_decade)
    
    # Write output
    with open(args.out, 'x') as f:
        json.dump(report, f, allow_nan=False, indent=2)
    
    return 0

if __name__ == '__main__':
    sys.exit(main())