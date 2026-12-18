#!/usr/bin/env python3
"""Gradient check module for planetary structure profiles."""
import csv
import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from pathlib import Path


def _load_module_from_path(path):
    spec = importlib.util.spec_from_file_location("gupta_module", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_meta(path):
    import csv
    import math
    meta = {}
    with open(path, 'r', newline='') as f:
        reader = csv.reader(f)
        for row in reader:
            if not row:
                continue
            if len(row) != 2:
                raise ValueError('meta file must have exactly 2 columns')
            key, val = row[0].strip(), row[1].strip()
            if key in meta:
                raise ValueError(f'duplicate meta key: {key}')
            if key == 'shape':
                if val not in ('linear', 'smooth'):
                    raise ValueError('shape must be linear or smooth')
                meta[key] = val
            else:
                try:
                    meta[key] = float(val)
                except ValueError:
                    raise ValueError(f'meta value for {key} is not a float')
                if not math.isfinite(meta[key]):
                    raise ValueError(f'meta value for {key} is not finite')
    required = ['totalM_Earth','Fe_mass','shape','Zout','Zin','Plo_bar','Phi_bar','rows','status','TEST_CONDITIONAL','tight','thermal_calls','R_Earth','fit_Ri','fit_Ro','fit_Pi','fit_Po','fit_Ti','fit_To','fit_mass','fit_eps_rel','ode_eps_rel0','ode_eps_rel1','ode_eps_rel2','R_eps_rel','density_max_rel','tp_max_rel','interface_T_max_rel']
    for k in required:
        if k not in meta:
            raise ValueError(f'missing required meta key: {k}')
    return meta


def _law(meta, P_GPa):
    import math
    
    # Extract and validate metastring shape
    shape = meta.get('shape')
    if shape not in ('linear', 'smooth'):
        raise ValueError("shape must be 'linear' or 'smooth'")
    
    # Extract and validate floats
    Zout = meta.get('Zout')
    Zin = meta.get('Zin')
    Plo_bar = meta.get('Plo_bar')
    Phi_bar = meta.get('Phi_bar')
    
    # Validate finite values
    for val, name in [(Zout, 'Zout'), (Zin, 'Zin'), (Plo_bar, 'Plo_bar'), (Phi_bar, 'Phi_bar')]:
        if not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValueError(f"{name} must be a finite number")
    
    # Validate ranges
    if not (0 <= Zout <= Zin <= 1):
        raise ValueError("Must have 0 <= Zout <= Zin <= 1")
    if not (0 < Plo_bar < Phi_bar):
        raise ValueError("Must have 0 < Plo_bar < Phi_bar")
    
    # Validate P_GPa
    if not isinstance(P_GPa, (int, float)) or not math.isfinite(P_GPa) or P_GPa <= 0:
        raise ValueError("P_GPa must be a finite positive number")
    
    # Convert pressure
    Pbar = P_GPa * 1e4
    
    # Early returns for outside range
    if Pbar <= Plo_bar:
        return (Zout, 0.0)
    if Pbar >= Phi_bar:
        return (Zin, 0.0)
    
    # Interior calculation
    u = (math.log(Pbar) - math.log(Plo_bar)) / (math.log(Phi_bar) - math.log(Plo_bar))
    
    if shape == 'linear':
        f = u
        df = 1.0
    else:  # smooth
        f = 3 * u**2 - 2 * u**3
        df = 6 * u * (1 - u)
    
    Z = Zout + (Zin - Zout) * f
    dZ_dlogP = (Zin - Zout) * df / (math.log(Phi_bar) - math.log(Plo_bar))
    
    return (Z, dZ_dlogP)


def _read_csv(path):
    import csv
    import math
    expected = ['i','R_earth','P_GPa','M_earth','rho_gcm3','T_K','material','phase_id','rho_recomputed','T_prescribed','Z','dZ_dlnP']
    rows = []
    with open(path, 'r', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError('CSV has no header')
        if list(reader.fieldnames) != expected:
            raise ValueError(f'CSV header mismatch: expected {expected}, got {list(reader.fieldnames)}')
        for line_num, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f'row {line_num} has missing fields')
            if len(row) != len(expected):
                raise ValueError(f'row {line_num} has extra fields')
            for k in ['i']:
                try:
                    row[k] = int(row[k])
                except ValueError:
                    raise ValueError(f'row {line_num}: {k} must be integer')
            for k in ['R_earth','P_GPa','M_earth','rho_gcm3','T_K','rho_recomputed','T_prescribed','Z','dZ_dlnP']:
                try:
                    row[k] = float(row[k])
                except ValueError:
                    raise ValueError(f'row {line_num}: {k} must be float')
                if not math.isfinite(row[k]):
                    raise ValueError(f'row {line_num}: {k} must be finite')
            for k in ['material','phase_id']:
                if not isinstance(row[k], str):
                    raise ValueError(f'row {line_num}: {k} must be string')
            rows.append(row)
    return rows


def _read_tp(path):
    import csv
    import math
    pts = []
    with open(path, newline='') as f:
        reader = csv.reader(f)
        header = next(reader)
        if header != ['P_bar', 'T_K']:
            raise ValueError('Invalid header')
        prev_p = None
        for row in reader:
            if len(row) != 2:
                raise ValueError('Malformed row')
            try:
                p = float(row[0])
                t = float(row[1])
            except (ValueError, TypeError):
                raise ValueError('Malformed row')
            if not (math.isfinite(p) and math.isfinite(t)):
                raise ValueError('Non-finite value')
            if p <= 0 or t <= 0:
                raise ValueError('Non-positive value')
            if prev_p is not None and p <= prev_p:
                raise ValueError('Pressures not strictly increasing')
            pts.append((p, t))
            prev_p = p
    if len(pts) < 2:
        raise ValueError('Need at least 2 points')
    return pts


def _evaluate_tp(pts, Pbar):
    import math
    if not math.isfinite(Pbar) or Pbar <= 0:
        raise ValueError('Query pressure must be finite and positive')
    if Pbar < pts[0][0] or Pbar > pts[-1][0]:
        raise ValueError('Query pressure outside domain')
    if Pbar == pts[-1][0]:
        return pts[-1][1]
    lo, hi = 0, len(pts) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if pts[mid][0] < Pbar:
            lo = mid + 1
        else:
            hi = mid
    if pts[lo][0] == Pbar:
        return pts[lo][1]
    p0, t0 = pts[lo - 1]
    p1, t1 = pts[lo]
    def logratio(a, b):
        if abs((a - b) / b) < 1e-4:
            return math.log1p((a - b) / b)
        return math.log(a) - math.log(b)
    frac = logratio(Pbar, p0) / logratio(p1, p0)
    return t0 + frac * (t1 - t0)


def _check_meta_contract(meta):
    tight = meta["tight"]
    if tight not in (0, 1):
        raise ValueError("tight must be 0 or 1")
    if meta["status"] != 0:
        raise ValueError("status must be 0")
    if meta["TEST_CONDITIONAL"] != 1:
        raise ValueError("TEST_CONDITIONAL must be 1")
    if meta["thermal_calls"] != 0:
        raise ValueError("thermal_calls must be 0")
    if tight == 0:
        expected = {
            "ode_eps_rel0": 1e-7, "ode_eps_rel1": 1e-10,
            "ode_eps_rel2": 1e-10, "R_eps_rel": 2e-5,
            "fit_eps_rel": 1e-5
        }
    else:
        expected = {
            "ode_eps_rel0": 1e-8, "ode_eps_rel1": 1e-11,
            "ode_eps_rel2": 1e-11, "R_eps_rel": 2e-6,
            "fit_eps_rel": 1e-7
        }
    for k, v in expected.items():
        if abs(meta[k] - v) / v > 1e-12:
            raise ValueError(f"Meta {k}={meta[k]} expected {v}")
    if not (0 < meta["Fe_mass"] < meta["totalM_Earth"]):
        raise ValueError("Require 0 < Fe_mass < totalM_Earth")
    if meta["fit_mass"] <= 0:
        raise ValueError("fit_mass must be positive")
    if not (0 < meta["fit_mass"] / 5.9722e27 < meta["Fe_mass"]):
        raise ValueError("fit_mass must be between 0 and Fe_mass in Earth masses")
    if meta["fit_mass"] / 5.9722e27 == meta["Fe_mass"]:
        raise ValueError("fit_mass cannot equal core boundary mass")
    for k in ["fit_Ri", "fit_Ro", "fit_Pi", "fit_Po", "fit_Ti", "fit_To"]:
        if meta[k] <= 0:
            raise ValueError(f"{k} must be positive")
    for k in ["density_max_rel", "tp_max_rel", "interface_T_max_rel"]:
        if not math.isfinite(meta[k]):
            raise ValueError(f"{k} must be finite")


def _check_fit_metadata(meta):
    eps = meta["fit_eps_rel"]
    pairs = [("fit_Ri", "fit_Ro"), ("fit_Pi", "fit_Po"), ("fit_Ti", "fit_To")]
    for inner_k, outer_k in pairs:
        inner = meta[inner_k]
        outer = meta[outer_k]
        if inner <= 0 or outer <= 0:
            raise ValueError(f"{inner_k} and {outer_k} must be positive")
        rel = abs(inner - outer) / (inner + outer)
        if rel > eps:
            raise ValueError(f"Fit metadata {inner_k}/{outer_k} rel diff {rel} > {eps}")


def _extra_checks(meta, core_rows, mix_rows):
    """Validate core/mixture row constraints and metadata tolerances.
    
    Parameters
    ----------
    meta : dict
        Metadata dictionary with keys density_max_rel, tp_max_rel,
        interface_T_max_rel, table_rejected.
    core_rows : list of dict
        Rows representing core material states.
    mix_rows : list of dict
        Rows representing mixture material states.
    
    Raises
    ------
    ValueError
        If any constraint is violated.
    """
    import math
    
    # Validate core rows
    for row in core_rows:
        if row.get('material') != 'core':
            raise ValueError(f"Core row has material={row.get('material')!r}, expected 'core'")
        if row.get('phase_id') not in ('Fe_hcp', 'Fe_liquid', 'Fe_liquid2'):
            raise ValueError(f"Core row has invalid phase_id={row.get('phase_id')!r}")
        if abs(row.get('Z', float('inf'))) > 1e-12:
            raise ValueError(f"Core row Z={row.get('Z')!r} exceeds tolerance")
        if abs(row.get('dZ_dlnP', float('inf'))) > 1e-12:
            raise ValueError(f"Core row dZ_dlnP={row.get('dZ_dlnP')!r} exceeds tolerance")
    
    # Validate mixture rows
    for row in mix_rows:
        if row.get('material') != 'mixture':
            raise ValueError(f"Mixture row has material={row.get('material')!r}, expected 'mixture'")
        if row.get('phase_id') != 'Mix_AVL':
            raise ValueError(f"Mixture row has invalid phase_id={row.get('phase_id')!r}")
        z = row.get('Z')
        if z is None or not (0.0 <= z <= 1.0):
            raise ValueError(f"Mixture row Z={z!r} outside [0, 1]")
        t_prescribed = row.get('T_prescribed')
        t_k = row.get('T_K')
        if t_prescribed is None or t_k is None:
            raise ValueError("Mixture row missing T_prescribed or T_K")
        if abs(t_prescribed / t_k - 1.0) > 5e-5:
            raise ValueError(f"Temperature mismatch: T_prescribed/T_K - 1 = {t_prescribed/t_k - 1.0:.6e}")
    
    # Check adjacent mixture Z values (outward non-increase)
    for i in range(len(mix_rows) - 1):
        z_current = mix_rows[i]['Z']
        z_next = mix_rows[i + 1]['Z']
        if z_next - z_current > 1e-10:
            raise ValueError(f"Mixture Z increases outward: {z_current} -> {z_next}")
    
    # Validate metadata tolerances
    density_max_rel = meta.get('density_max_rel')
    if density_max_rel is None or not (0.0 <= density_max_rel <= 1e-7):
        raise ValueError(f"density_max_rel={density_max_rel!r} outside [0, 1e-7]")
    
    for key in ('tp_max_rel', 'interface_T_max_rel'):
        val = meta.get(key)
        if val is None or not (0.0 <= val <= 5e-5):
            raise ValueError(f"{key}={val!r} outside [0, 5e-5]")
    
    # table_rejected must be finite and nonnegative
    table_rejected = meta.get('table_rejected')
    if table_rejected is None or not math.isfinite(table_rejected) or table_rejected < 0:
        raise ValueError(f"table_rejected={table_rejected!r} must be finite and nonnegative")


def check(csv_path, profile_path, gupta_path):
    start = time.time()
    meta_path = str(csv_path) + ".meta.csv"
    if not os.path.exists(csv_path):
        raise ValueError(f"CSV not found: {csv_path}")
    if not os.path.exists(meta_path):
        raise ValueError(f"Meta not found: {meta_path}")
    if not os.path.exists(profile_path):
        raise ValueError(f"TP profile not found: {profile_path}")
    if not os.path.exists(gupta_path):
        raise ValueError(f"Gupta module not found: {gupta_path}")

    meta = _read_meta(meta_path)
    _check_meta_contract(meta)
    _check_fit_metadata(meta)
    rows = _read_csv(csv_path)
    tp_pts = _read_tp(profile_path)
    gupta = _load_module_from_path(gupta_path)

    if len(rows) != int(meta["rows"]):
        raise ValueError(f"meta.rows={int(meta['rows'])} but CSV has {len(rows)} rows")
    if len(rows) < 10:
        raise ValueError("Need at least 10 rows")

    for idx, row in enumerate(rows):
        if row["i"] != idx:
            raise ValueError(f"Row {idx}: i={row['i']} expected {idx}")

    # Identify core and mixture sections
    core_rows = []
    mix_rows = []
    in_core = True
    for row in rows:
        if in_core:
            if row["phase_id"] in ("Fe_hcp", "Fe_liquid", "Fe_liquid2"):
                core_rows.append(row)
            elif row["phase_id"] == "Mix_AVL":
                in_core = False
                mix_rows.append(row)
            else:
                raise ValueError(f"Unexpected phase_id in core: {row['phase_id']}")
        else:
            if row["phase_id"] != "Mix_AVL":
                raise ValueError(f"Unexpected phase_id after core: {row['phase_id']}")
            mix_rows.append(row)
    if not core_rows:
        raise ValueError("No core rows found")
    if not mix_rows:
        raise ValueError("No mixture rows found")

    # Check core properties
    for row in core_rows:
        if row["R_earth"] < 0 or row["M_earth"] < 0:
            raise ValueError("Core R/M must be nonnegative")
        if row["P_GPa"] <= 0 or row["T_K"] <= 0 or row["rho_gcm3"] <= 0:
            raise ValueError("Core P/T/rho must be positive")
        if row["rho_recomputed"] <= 0:
            raise ValueError("Core rho_recomputed must be positive")
        if abs(row["rho_gcm3"] / row["rho_recomputed"] - 1) > 1e-7:
            raise ValueError(f"Core row {row['i']}: rho mismatch")
    if abs(core_rows[0]["R_earth"]) > 1e-12 or abs(core_rows[0]["M_earth"]) > 1e-12:
        raise ValueError("Center R/M must be 0 within 1e-12")

    # Check mixture rows
    for row in mix_rows:
        if row["R_earth"] < 0 or row["M_earth"] < 0:
            raise ValueError("Mixture R/M must be nonnegative")
        if row["P_GPa"] <= 0 or row["T_K"] <= 0 or row["rho_gcm3"] <= 0:
            raise ValueError("Mixture P/T/rho must be positive")
        if row["rho_recomputed"] <= 0:
            raise ValueError("Mixture rho_recomputed must be positive")
        if abs(row["rho_gcm3"] / row["rho_recomputed"] - 1) > 1e-7:
            raise ValueError(f"Mixture row {row['i']}: rho mismatch")
        P_bar = row["P_GPa"] * 1e4
        try:
            t_eval = _evaluate_tp(tp_pts, P_bar)
        except ValueError as e:
            raise ValueError(f"Mixture row {row['i']}: {e}")
        if abs(row["T_K"] / t_eval - 1) > 5e-5:
            raise ValueError(f"Mixture row {row['i']}: T mismatch")
        Z_law, dZ_law = _law(meta, row["P_GPa"])
        if abs(row["Z"] - Z_law) > 1e-10:
            raise ValueError(f"Mixture row {row['i']}: Z mismatch")
        if abs(row["dZ_dlnP"] - dZ_law) > 1e-10:
            raise ValueError(f"Mixture row {row['i']}: dZ_dlnP mismatch")

    # Monotonicity checks (outward = increasing index)
    for i in range(1, len(rows)):
        if rows[i]["R_earth"] < rows[i-1]["R_earth"] - 1e-12:
            raise ValueError(f"R not nondecreasing at row {i}")
        if rows[i]["M_earth"] < rows[i-1]["M_earth"] - 1e-12:
            raise ValueError(f"M not nondecreasing at row {i}")
        if rows[i]["P_GPa"] > rows[i-1]["P_GPa"] * (1 + 1e-10):
            raise ValueError(f"P not nonincreasing at row {i}")

    # Core/mixture boundary checks
    core_last = core_rows[-1]
    mix_first = mix_rows[0]
    if abs(core_last["M_earth"] - meta["Fe_mass"]) > 1e-8:
        raise ValueError("Core last M != Fe_mass")
    if abs(mix_first["M_earth"] - meta["Fe_mass"]) > 1e-8:
        raise ValueError("First mixture M != Fe_mass")
    for field in ["R_earth", "P_GPa", "T_K"]:
        rel = abs(core_last[field] - mix_first[field]) / max(abs(core_last[field]), abs(mix_first[field]))
        if rel > 1e-7:
            raise ValueError(f"Core/mix {field} mismatch rel {rel}")

    # Last row checks
    last = rows[-1]
    if abs(last["M_earth"] - meta["totalM_Earth"]) > 1e-8:
        raise ValueError("Last M != totalM_Earth")
    if abs(last["R_earth"] - meta["R_Earth"]) > 1e-9:
        raise ValueError("Last R != meta R_Earth")
    if abs(last["P_GPa"] - 1e-5) / 1e-5 > 1e-8:
        raise ValueError("Surface P != 1e-5 GPa")
    if abs(last["T_K"] - 350) > 1e-7:
        raise ValueError("Surface T != 350 K")

    # Max adjacent deltaZ in mixture
    max_deltaZ = 0.0
    for i in range(1, len(mix_rows)):
        dz = abs(mix_rows[i]["Z"] - mix_rows[i-1]["Z"])
        if dz > max_deltaZ:
            max_deltaZ = dz
    if max_deltaZ > 0.01:
        raise ValueError(f"max adjacent deltaZ {max_deltaZ} > 0.01")

    _extra_checks(meta, core_rows, mix_rows)

    # Water quadrature
    Fe_mass = meta["Fe_mass"]
    totalM = meta["totalM_Earth"]
    trap = 0.0
    simp = 0.0
    for i in range(1, len(mix_rows)):
        dm = mix_rows[i]["M_earth"] - mix_rows[i-1]["M_earth"]
        Zi = mix_rows[i-1]["Z"]
        Zj = mix_rows[i]["Z"]
        trap += dm * (Zi + Zj) / 2
        Pi = mix_rows[i-1]["P_GPa"]
        Pj = mix_rows[i]["P_GPa"]
        Pmid = math.sqrt(Pi * Pj)
        Zmid, _ = _law(meta, Pmid)
        simp += dm * (Zi + 4 * Zmid + Zj) / 6
    water = simp
    gas = totalM - Fe_mass - water
    if gas < -1e-10:
        raise ValueError(f"Gas negative: {gas}")
    if abs(Fe_mass + water + gas - totalM) > 1e-10:
        raise ValueError("Mass budget not closed")
    if abs(trap - simp) > 2e-6:
        raise ValueError(f"Quadrature delta {abs(trap-simp)} > 2e-6")
    # Constant Z check
    if max_deltaZ < 1e-12:
        const_Z = mix_rows[0]["Z"]
        expected_water = (totalM - Fe_mass) * const_Z
        if abs(trap - expected_water) > 1e-8 or abs(simp - expected_water) > 1e-8:
            raise ValueError("Constant Z quadrature mismatch")

    # Gupta classification
    row_counts = {"total": 0, "conflict": 0, "unknown": 0}
    midpoint_counts = {"total": 0, "conflict": 0, "unknown": 0}
    examples = []
    conflict_pmin = None
    conflict_pmax = None
    binary_status = "PERMITTED_SAMPLES_ONLY"

    for row in mix_rows:
        row_counts["total"] += 1
        try:
            x = gupta.binary_x_from_Z(row["Z"], 0.275)
            result = gupta.classify(row["P_GPa"], row["T_K"], x)
            status = result["status"]
            if status == "BINARY_TWO_PHASE_FAVORED":
                row_counts["conflict"] += 1
                binary_status = "CONFLICT"
                if conflict_pmin is None or row["P_GPa"] < conflict_pmin:
                    conflict_pmin = row["P_GPa"]
                if conflict_pmax is None or row["P_GPa"] > conflict_pmax:
                    conflict_pmax = row["P_GPa"]
            elif status == "UNKNOWN_OUTSIDE_PAPER_DOMAIN":
                row_counts["unknown"] += 1
            if len(examples) < 8:
                examples.append({
                    "P_GPa": row["P_GPa"], "T_K": row["T_K"],
                    "Z": row["Z"], "x": x,
                    "x_low": result.get("x_low"),
                    "x_high": result.get("x_high"),
                    "status": status
                })
        except Exception:
            raise ValueError(f"Gupta classification failed for row {row['i']}")

    for i in range(1, len(mix_rows)):
        midpoint_counts["total"] += 1
        Pi = mix_rows[i-1]["P_GPa"]
        Pj = mix_rows[i]["P_GPa"]
        Pmid = math.sqrt(Pi * Pj)
        Tmid = _evaluate_tp(tp_pts, Pmid * 1e4)
        Zmid, _ = _law(meta, Pmid)
        try:
            x = gupta.binary_x_from_Z(Zmid, 0.275)
            result = gupta.classify(Pmid, Tmid, x)
            status = result["status"]
            if status == "BINARY_TWO_PHASE_FAVORED":
                midpoint_counts["conflict"] += 1
                binary_status = "CONFLICT"
                if conflict_pmin is None or Pmid < conflict_pmin:
                    conflict_pmin = Pmid
                if conflict_pmax is None or Pmid > conflict_pmax:
                    conflict_pmax = Pmid
            elif status == "UNKNOWN_OUTSIDE_PAPER_DOMAIN":
                midpoint_counts["unknown"] += 1
        except Exception:
            raise ValueError(f"Gupta midpoint classification failed between rows {i-1} and {i}")

    if binary_status != "CONFLICT" and (row_counts["unknown"] > 0 or midpoint_counts["unknown"] > 0):
        binary_status = "UNRESOLVED"

    # Phase counts
    phase_counts = {}
    for row in rows:
        key = row["phase_id"]
        phase_counts[key] = phase_counts.get(key, 0) + 1

    # Radius check
    R = meta["R_Earth"]
    radius_inside = 2.28 <= R <= 2.49
    radius_residual = R - 2.39

    # Hashes
    hashes = {
        "csv": _sha256(csv_path),
        "meta": _sha256(meta_path),
        "tp": _sha256(profile_path),
        "gupta": _sha256(gupta_path)
    }

    wall = time.time() - start

    report = {
        "numerical_status": "PASS",
        "R_Earth": R,
        "radius_inside_interval": radius_inside,
        "radius_residual": radius_residual,
        "derived": {
            "water_mass_Earth": water,
            "gas_mass_Earth": gas,
            "global_water_fraction": water / totalM,
            "global_gas_fraction": gas / totalM,
            "quadrature_delta_Earth": abs(trap - simp),
            "max_deltaZ": max_deltaZ
        },
        "row_count": len(rows),
        "phase_counts": phase_counts,
        "check_counts": {
            "rows": row_counts,
            "midpoints": midpoint_counts
        },
        "binary_status": binary_status,
        "physical_equilibrium_certified": False,
        "helium": "UNKNOWN",
        "thermal": "UNKNOWN_MIXED_THERMAL_CLOSURE",
        "Ledoux": "UNKNOWN_ADIABATIC_DERIVATIVE",
        "file_hashes": hashes,
        "wall_seconds": wall,
        "examples": examples,
        "conflict_P_range": {
            "min_GPa": conflict_pmin,
            "max_GPa": conflict_pmax
        } if conflict_pmin is not None else None
    }
    return report


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--gupta", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if os.path.exists(args.out):
        print(json.dumps({"error": f"Output exists: {args.out}"}, allow_nan=False))
        sys.exit(1)

    try:
        result = check(args.csv, args.profile, args.gupta)
        with open(args.out, "w") as f:
            json.dump(result, f, allow_nan=False, indent=2)
    except Exception as e:
        failure_path = args.out + ".failure.json"
        with open(failure_path, "w") as f:
            json.dump({"error": str(e)}, f, allow_nan=False, indent=2)
        sys.exit(1)


if __name__ == "__main__":
    main()