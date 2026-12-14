import csv
import json
import math
import os
from collections import Counter

def check(case_dir, mass, fe, water, gas, qW, qG, gupta):
    try:
        out_path = os.path.join(case_dir, "OUT.csv")
        meta_path = os.path.join(case_dir, "OUT.csv.meta.csv")

        # Read meta - key,value per line format
        meta = {}
        with open(meta_path, 'r') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                if ',' not in line:
                    return {'status': 'CHECK_FAILED', 'reason': f'meta line {line_num} missing comma', 'physical_equilibrium_certified': False}
                key, value = line.split(',', 1)
                key = key.strip()
                value = value.strip()
                if key in meta:
                    return {'status': 'CHECK_FAILED', 'reason': f'duplicate meta key {key}', 'physical_equilibrium_certified': False}
                meta[key] = value

        required_meta = ['status', 'table_rejected', 'mixture_thermal_calls', 'R_Earth', 'totalM_Earth',
                        'Fe_mass', 'H2O_mass', 'HHe_mass', 'fit_Ri', 'fit_Ro', 'fit_Pi', 'fit_Po',
                        'fit_Ti', 'fit_To', 'fit_eps_rel', 'density_max_rel', 'tp_max_rel']
        for key in required_meta:
            if key not in meta:
                return {'status': 'CHECK_FAILED', 'reason': f'missing meta key {key}', 'physical_equilibrium_certified': False}

        # Parse meta numerics
        meta_num = {}
        for key in required_meta:
            try:
                val = float(meta[key])
                if not math.isfinite(val):
                    return {'status': 'CHECK_FAILED', 'reason': f'meta {key} not finite', 'physical_equilibrium_certified': False}
                meta_num[key] = val
            except:
                return {'status': 'CHECK_FAILED', 'reason': f'meta {key} not numeric', 'physical_equilibrium_certified': False}

        # Check meta status fields
        if meta_num['R_Earth'] <= 0:
            return {'status': 'CHECK_FAILED', 'reason': 'R_Earth must be positive', 'physical_equilibrium_certified': False}
        if meta_num['totalM_Earth'] <= 0 or meta_num['Fe_mass'] <= 0 or meta_num['H2O_mass'] <= 0 or meta_num['HHe_mass'] <= 0:
            return {'status': 'CHECK_FAILED', 'reason': 'masses must be positive', 'physical_equilibrium_certified': False}
        if meta_num['status'] != 0 or meta_num['table_rejected'] != 0 or meta_num['mixture_thermal_calls'] != 0:
            return {'status': 'CHECK_FAILED', 'reason': 'meta status/table/thermal not all zero', 'physical_equilibrium_certified': False}

        # Check fit values
        if meta_num['fit_Ri'] <= 0 or meta_num['fit_Ro'] <= 0 or meta_num['fit_Pi'] <= 0 or meta_num['fit_Po'] <= 0 or meta_num['fit_Ti'] <= 0 or meta_num['fit_To'] <= 0:
            return {'status': 'CHECK_FAILED', 'reason': 'fit i/o must be positive', 'physical_equilibrium_certified': False}
        if meta_num['fit_eps_rel'] <= 0:
            return {'status': 'CHECK_FAILED', 'reason': 'fit_eps_rel must be positive', 'physical_equilibrium_certified': False}

        # Check fit residuals
        for prefix in ['R', 'P', 'T']:
            i_val = meta_num[f'fit_{prefix}i']
            o_val = meta_num[f'fit_{prefix}o']
            if abs(i_val - o_val) / (i_val + o_val) > meta_num['fit_eps_rel']:
                return {'status': 'CHECK_FAILED', 'reason': f'fit {prefix} residual too large', 'physical_equilibrium_certified': False}

        if meta_num['density_max_rel'] < 0 or meta_num['density_max_rel'] > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'density_max_rel out of range', 'physical_equilibrium_certified': False}
        if meta_num['tp_max_rel'] < 0 or meta_num['tp_max_rel'] > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'tp_max_rel out of range', 'physical_equilibrium_certified': False}

        # Check input mass/species
        total_input = mass
        if abs(meta_num['totalM_Earth'] - total_input) / total_input > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'totalM_Earth mismatch', 'physical_equilibrium_certified': False}
        if abs(meta_num['Fe_mass'] - mass * fe) / (mass * fe) > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'Fe_mass mismatch', 'physical_equilibrium_certified': False}
        if abs(meta_num['H2O_mass'] - mass * water) / (mass * water) > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'H2O_mass mismatch', 'physical_equilibrium_certified': False}
        if abs(meta_num['HHe_mass'] - mass * gas) / (mass * gas) > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'HHe_mass mismatch', 'physical_equilibrium_certified': False}

        # Read CSV with actual column names
        with open(out_path, 'r') as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        if len(rows) == 0:
            return {'status': 'CHECK_FAILED', 'reason': 'no data rows', 'physical_equilibrium_certified': False}

        # Parse rows with actual column names
        parsed_rows = []
        for idx, row in enumerate(rows):
            parsed = {}
            # Map actual column names to internal names
            column_map = {
                'i': 'i',
                'R_earth': 'R',
                'P_GPa': 'P_GPa',
                'M_earth': 'M',
                'rho_gcm3': 'rho',
                'T_K': 'T',
                'material': 'material',
                'phase_id': 'phase_id',
                'rho_recomputed': 'rho_recomputed',
                'T_prescribed': 'T_prescribed'
            }

            for actual_name, internal_name in column_map.items():
                if actual_name not in row:
                    return {'status': 'CHECK_FAILED', 'reason': f'missing column {actual_name} in row {idx}', 'physical_equilibrium_certified': False}
                if internal_name in ['i', 'material', 'phase_id']:
                    parsed[internal_name] = row[actual_name]
                else:
                    try:
                        val = float(row[actual_name])
                        if not math.isfinite(val):
                            return {'status': 'CHECK_FAILED', 'reason': f'non-finite {actual_name} in row {idx}', 'physical_equilibrium_certified': False}
                        parsed[internal_name] = val
                    except:
                        return {'status': 'CHECK_FAILED', 'reason': f'non-numeric {actual_name} in row {idx}', 'physical_equilibrium_certified': False}

            # Keep P_GPa as is (already in GPa)
            parsed['P'] = parsed['P_GPa']

            # Check material/EOS
            mat = parsed['material']
            phase = parsed['phase_id']
            if mat == 'core':
                if phase not in ['Fe_hcp', 'Fe_liquid', 'Fe_liquid2']:
                    return {'status': 'CHECK_FAILED', 'reason': f'invalid core phase {phase}', 'physical_equilibrium_certified': False}
            elif mat == 'water':
                if phase != 'H2O_AQUA':
                    return {'status': 'CHECK_FAILED', 'reason': f'invalid water phase {phase}', 'physical_equilibrium_certified': False}
            elif mat == 'mixture':
                if phase != 'Mix_AVL':
                    return {'status': 'CHECK_FAILED', 'reason': f'invalid mixture phase {phase}', 'physical_equilibrium_certified': False}
            elif mat == 'hhe':
                if phase != 'Gas_hhe':
                    return {'status': 'CHECK_FAILED', 'reason': f'invalid hhe phase {phase}', 'physical_equilibrium_certified': False}
            else:
                return {'status': 'CHECK_FAILED', 'reason': f'invalid material {mat}', 'physical_equilibrium_certified': False}

            # Check positivity
            if parsed['rho'] <= 0 or parsed['T'] <= 0 or parsed['P'] <= 0:
                return {'status': 'CHECK_FAILED', 'reason': f'non-positive rho/T/P in row {idx}', 'physical_equilibrium_certified': False}
            if parsed['R'] < 0 or parsed['M'] < 0:
                return {'status': 'CHECK_FAILED', 'reason': f'negative R/M in row {idx}', 'physical_equilibrium_certified': False}

            # Check rho_recomputed and T_prescribed
            if abs(parsed['rho_recomputed'] - parsed['rho']) / parsed['rho'] > 1e-10:
                return {'status': 'CHECK_FAILED', 'reason': f'rho_recomputed mismatch in row {idx}', 'physical_equilibrium_certified': False}
            if abs(parsed['T_prescribed'] - parsed['T']) / parsed['T'] > 1e-10:
                return {'status': 'CHECK_FAILED', 'reason': f'T_prescribed mismatch in row {idx}', 'physical_equilibrium_certified': False}

            parsed_rows.append(parsed)

        # Check center
        if parsed_rows[0]['R'] != 0 or parsed_rows[0]['M'] != 0:
            return {'status': 'CHECK_FAILED', 'reason': 'center must have R=0, M=0', 'physical_equilibrium_certified': False}
        for i in range(1, len(parsed_rows)):
            if parsed_rows[i]['R'] <= 0:
                return {'status': 'CHECK_FAILED', 'reason': f'non-center row {i} has R<=0', 'physical_equilibrium_certified': False}

        # Check monotonicity (use < only to reject decreases, equality allowed at interfaces)
        for i in range(1, len(parsed_rows)):
            if parsed_rows[i]['R'] < parsed_rows[i-1]['R']:
                return {'status': 'CHECK_FAILED', 'reason': f'R not monotonic at row {i}', 'physical_equilibrium_certified': False}
            if parsed_rows[i]['M'] < parsed_rows[i-1]['M']:
                return {'status': 'CHECK_FAILED', 'reason': f'M not monotonic at row {i}', 'physical_equilibrium_certified': False}
            if parsed_rows[i]['P'] > parsed_rows[i-1]['P']:
                return {'status': 'CHECK_FAILED', 'reason': f'P not non-increasing at row {i}', 'physical_equilibrium_certified': False}

        # Check surface conditions
        surface = parsed_rows[-1]
        if abs(surface['M'] - total_input) / total_input > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'surface mass mismatch', 'physical_equilibrium_certified': False}
        if abs(surface['P'] - 1e-5) / 1e-5 > 1e-10:
            return {'status': 'CHECK_FAILED', 'reason': 'surface pressure mismatch', 'physical_equilibrium_certified': False}
        if abs(surface['T'] - 350) > 1e-8:
            return {'status': 'CHECK_FAILED', 'reason': 'surface temperature mismatch', 'physical_equilibrium_certified': False}
        if abs(surface['R'] - meta_num['R_Earth']) / meta_num['R_Earth'] > 1e-12:
            return {'status': 'CHECK_FAILED', 'reason': 'surface radius mismatch with meta', 'physical_equilibrium_certified': False}

        # Check mass intervals
        boundaries = [
            mass * fe,
            mass * (fe + water * (1 - qW)),
            mass * (fe + water * (1 - qW) + water * qW + gas * qG),
            mass
        ]

        # Determine material for each interval
        interval_materials = ['core', 'water', 'mixture', 'hhe']

        # Check each row's material interval by actual material
        for i, row in enumerate(parsed_rows):
            m_val = row['M']
            actual_mat = row['material']

            # Find which interval this material belongs to
            mat_index = None
            for j in range(4):
                if interval_materials[j] == actual_mat:
                    mat_index = j
                    break

            if mat_index is None:
                return {'status': 'CHECK_FAILED', 'reason': f'row {i} has unknown material {actual_mat}', 'physical_equilibrium_certified': False}

            # Check mass in that interval
            if mat_index == 0:
                lo, hi = 0, boundaries[0]
            elif mat_index == 3:
                lo, hi = boundaries[2], boundaries[3]
            else:
                lo, hi = boundaries[mat_index-1], boundaries[mat_index]

            tol = 1e-10 * mass
            if not (m_val >= lo - tol and m_val <= hi + tol):
                return {'status': 'CHECK_FAILED', 'reason': f'row {i} material {actual_mat} but mass {m_val} outside its interval [{lo}, {hi}]', 'physical_equilibrium_certified': False}

        # Check each positive-mass region exercised (count actual material labels)
        for j in range(4):
            if j == 0:
                lo, hi = 0, boundaries[0]
            elif j == 3:
                lo, hi = boundaries[2], boundaries[3]
            else:
                lo, hi = boundaries[j-1], boundaries[j]
            if hi - lo > 1e-10 * mass:
                # Positive mass region - check for actual material label
                found = False
                for row in parsed_rows:
                    if row['material'] == interval_materials[j]:
                        found = True
                        break
                if not found:
                    return {'status': 'CHECK_FAILED', 'reason': f'positive-mass region {j} ({interval_materials[j]}) not exercised', 'physical_equilibrium_certified': False}

        # Check interfaces
        interfaces = []
        for i in range(1, len(parsed_rows)):
            if parsed_rows[i]['material'] != parsed_rows[i-1]['material']:
                # Interface between different materials
                r1, m1 = parsed_rows[i-1]['R'], parsed_rows[i-1]['M']
                r2, m2 = parsed_rows[i]['R'], parsed_rows[i]['M']
                p1, p2 = parsed_rows[i-1]['P'], parsed_rows[i]['P']
                t1, t2 = parsed_rows[i-1]['T'], parsed_rows[i]['T']

                if abs(r1 - r2) > 1e-9:
                    return {'status': 'CHECK_FAILED', 'reason': f'interface R jump at row {i}', 'physical_equilibrium_certified': False}
                if abs(m1 - m2) > 1e-9:
                    return {'status': 'CHECK_FAILED', 'reason': f'interface M jump at row {i}', 'physical_equilibrium_certified': False}
                if abs(p1 - p2) / max(p1, p2) > 1e-8:
                    return {'status': 'CHECK_FAILED', 'reason': f'interface P jump at row {i}', 'physical_equilibrium_certified': False}
                if abs(t1 - t2) / max(t1, t2) > 5e-5:
                    return {'status': 'CHECK_FAILED', 'reason': f'interface T jump at row {i}', 'physical_equilibrium_certified': False}

                interfaces.append({
                    'index': i,
                    'R': r1,
                    'M': m1,
                    'P': p1,
                    'T': t1,
                    'from_material': parsed_rows[i-1]['material'],
                    'to_material': parsed_rows[i]['material']
                })

        # Compute mixture composition
        if water * qW + gas * qG > 0:
            Z = (water * qW) / (water * qW + gas * qG)
        else:
            Z = 0.0
        xmix = gupta.binary_x_from_Z(Z)

        # Classify mixture rows
        mixture_counts = Counter()
        for row in parsed_rows:
            if row['material'] == 'mixture':
                P_GPa = row['P']  # Already in GPa
                T_K = row['T']
                try:
                    result = gupta.classify(P_GPa, T_K, xmix)
                    status = result['status']
                    mixture_counts[status] += 1
                except:
                    mixture_counts['UNKNOWN'] += 1

        # Check volatile/volatile boundaries
        volatile_materials = ['water', 'mixture', 'hhe']
        volatile_boundaries = []
        for i in range(1, len(parsed_rows)):
            if parsed_rows[i]['material'] in volatile_materials and parsed_rows[i-1]['material'] in volatile_materials:
                if parsed_rows[i]['material'] != parsed_rows[i-1]['material']:
                    # Boundary between volatile materials
                    P_common = parsed_rows[i]['P']  # Already in GPa
                    T_common = parsed_rows[i]['T']

                    # Determine x for inner material
                    inner_mat = parsed_rows[i-1]['material']
                    if inner_mat == 'water':
                        x_inner = 0.0
                    elif inner_mat == 'mixture':
                        x_inner = xmix
                    elif inner_mat == 'hhe':
                        x_inner = 1.0

                    outer_mat = parsed_rows[i]['material']
                    if outer_mat == 'water':
                        x_outer = 0.0
                    elif outer_mat == 'mixture':
                        x_outer = xmix
                    elif outer_mat == 'hhe':
                        x_outer = 1.0

                    x_low = None
                    x_high = None
                    residual_inner = None
                    residual_outer = None
                    try:
                        inner_class = gupta.classify(P_common, T_common, x_inner)
                        outer_class = gupta.classify(P_common, T_common, x_outer)

                        # Check for gap using x_low and x_high
                        if inner_class['x_low'] is not None and inner_class['x_high'] is not None:
                            # Gap detected
                            x_low = inner_class['x_low']
                            x_high = inner_class['x_high']

                            # Check if inner is at low branch and outer at high branch
                            residual_inner = x_inner - x_low
                            residual_outer = x_outer - x_high
                            max_residual = max(abs(residual_inner), abs(residual_outer))

                            if max_residual <= 1e-6:
                                diag = 'BINARY_PAIR_WITHIN_DIAGNOSTIC_TOLERANCE'
                            else:
                                diag = 'NOT_A_COEXISTENCE_PAIR'
                        elif inner_class['status'].startswith('UNKNOWN') or outer_class['status'].startswith('UNKNOWN'):
                            diag = 'UNKNOWN_OUTSIDE_PAPER_DOMAIN'
                        else:
                            # No gap
                            diag = 'NO_BINARY_GAP_FOR_IMPOSED_JUMP'
                    except:
                        diag = 'UNKNOWN'

                    volatile_boundaries.append({
                        'index': i,
                        'P_GPa': P_common,
                        'T_K': T_common,
                        'inner_material': inner_mat,
                        'outer_material': outer_mat,
                        'x_inner': x_inner,
                        'x_outer': x_outer,
                        'x_low': x_low,
                        'x_high': x_high,
                        'residual_inner': residual_inner,
                        'residual_outer': residual_outer,
                        'diagnostic': diag
                    })

        # Check R residual
        R_residual = surface['R'] - 2.39
        in_obs_box = 2.28 <= surface['R'] <= 2.49

        return {
            'status': 'NUMERICAL_PASS',
            'R_Earth': meta_num['R_Earth'],
            'totalM_Earth': meta_num['totalM_Earth'],
            'Fe_mass': meta_num['Fe_mass'],
            'H2O_mass': meta_num['H2O_mass'],
            'HHe_mass': meta_num['HHe_mass'],
            'mixed_phase_counts': dict(mixture_counts),
            'interfaces': interfaces,
            'volatile_boundaries': volatile_boundaries,
            'rows': len(parsed_rows),
            'R_residual_signed': R_residual,
            'in_obs_box': in_obs_box,
            'physical_equilibrium_certified': False,
            'helium': 'UNKNOWN',
            'thermal': 'UNRESOLVED',
            'TEST_CONDITIONAL': True
        }

    except Exception as e:
        return {
            'status': 'CHECK_FAILED',
            'reason': str(e),
            'physical_equilibrium_certified': False,
            'helium': 'UNKNOWN',
            'thermal': 'UNRESOLVED',
            'TEST_CONDITIONAL': True
        }
