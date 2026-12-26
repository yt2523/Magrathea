#!/usr/bin/env python3
"""
study_runner.py - Orchestration for TOI-732c join-impact search study.

Self-contained Python3 stdlib orchestration file.
Implements prepare and run phases with strict validation and provenance.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Tuple, Dict, Any, Optional

# ==============================================================================
# Module Constants
# ==============================================================================

ROOT = Path(__file__).resolve().parent

# Executable and data paths (Windows paths, converted to WSL paths when needed)
THERMAL_EXE_WIN = Path("D:/Codex/downloads/toi732c-native-thermal-coupling-20261224/gradient/thermal_gradient")
POTENTIAL_WIN = Path("D:/Codex/downloads/subneptune-research-workflow/research/composition-thermal-path/expanded-fit/expanded-hhe-potential.txt")
NATIVE_EXE_WIN = Path("D:/Codex/downloads/toi732c-native-thermal-coupling-20261224/initializer/gradient_planet_cap32")
NATIVE_BACKEND_WIN = Path("D:/Codex/downloads/toi732c-native-thermal-coupling-20261224/native-build/backend")
OUTER_TP_WIN = Path("D:/Codex/downloads/subneptune-research-workflow/research/composition-gradient/inputs/profile-gradient.csv")

# WSL conversion
def to_wsl_path(win_path: Path) -> str:
    """Convert Windows path to WSL path."""
    path_str = str(win_path).replace("\\", "/")
    if path_str[1:3] == ":/":
        drive = path_str[0].lower()
        return f"/mnt/{drive}{path_str[2:]}"
    return path_str

THERMAL_EXE_WSL = to_wsl_path(THERMAL_EXE_WIN)
POTENTIAL_WSL = to_wsl_path(POTENTIAL_WIN)
NATIVE_EXE_WSL = to_wsl_path(NATIVE_EXE_WIN)
NATIVE_BACKEND_WSL = to_wsl_path(NATIVE_BACKEND_WIN)
OUTER_TP_WSL = to_wsl_path(OUTER_TP_WIN)

# WSL TMPDIR
WSL_TMPDIR = "/mnt/d/Codex/tmp"

# Timeouts
THERMAL_TIMEOUT = 300
NATIVE_TIMEOUT = 900
NATIVE_SUBPROCESS_LIMIT = 930

# Validation constants
VALID_SHAPES = {"smooth", "linear"}
VALID_PRECISIONS = {"normal", "tight"}
REQUIRED_ETA = 0.01
ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")

# ==============================================================================
# Utility Functions
# ==============================================================================

def sha256_file(path: Path) -> str:
    """Compute SHA256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    """Compute SHA256 hash of bytes."""
    return hashlib.sha256(data).hexdigest()


def atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
    """Write JSON atomically using temp file + rename."""
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)
    os.replace(tmp_path, path)


def atomic_write_text(path: Path, text: str) -> None:
    """Write text atomically using temp file + rename."""
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "w") as f:
        f.write(text)
    os.replace(tmp_path, path)


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write bytes atomically using temp file + rename."""
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with open(tmp_path, "wb") as f:
        f.write(data)
    os.replace(tmp_path, path)


def validate_id(output_id: str) -> bool:
    """Validate output ID against regex."""
    return bool(ID_PATTERN.match(output_id))


def ensure_within_root(path: Path) -> bool:
    """Ensure path is within ROOT."""
    try:
        path.resolve().relative_to(ROOT.resolve())
        return True
    except ValueError:
        return False


def check_finite(value: float) -> bool:
    """Check if value is finite."""
    return math.isfinite(value)


def check_positive(value: float) -> bool:
    """Check if value is positive and finite."""
    return check_finite(value) and value > 0


# ==============================================================================
# TP Interpolation
# ==============================================================================

def interpolate_tp(rows: List[Tuple[float, float]], P_bar: float) -> float:
    """
    Interpolate temperature linearly against ln(P) from TP rows.
    
    Args:
        rows: List of (P_bar, T_K) tuples, strictly increasing P_bar, >=2 rows
        P_bar: Pressure in bar to interpolate at
    
    Returns:
        Interpolated temperature in K
    
    Raises:
        ValueError: If P_bar outside range or rows invalid
    """
    if len(rows) < 2:
        raise ValueError("Need at least 2 TP rows for interpolation")
    
    # Validate rows
    for i in range(len(rows)):
        if not check_positive(rows[i][0]) or not check_positive(rows[i][1]):
            raise ValueError(f"Invalid TP row at index {i}: {rows[i]}")
        if i > 0 and rows[i][0] <= rows[i-1][0]:
            raise ValueError(f"Pressures not strictly increasing at index {i}")
    
    # Check query pressure is finite and positive
    if not check_positive(P_bar):
        raise ValueError(f"P_bar={P_bar} must be finite and positive")
    
    # Check bounds
    if P_bar < rows[0][0] or P_bar > rows[-1][0]:
        raise ValueError(f"P_bar={P_bar} outside range [{rows[0][0]}, {rows[-1][0]}]")
    
    # Exact endpoint
    if P_bar == rows[0][0]:
        return rows[0][1]
    if P_bar == rows[-1][0]:
        return rows[-1][1]
    
    # Find bracketing interval
    ln_P = math.log(P_bar)
    for i in range(len(rows) - 1):
        P0, T0 = rows[i]
        P1, T1 = rows[i+1]
        if P0 <= P_bar <= P1:
            ln_P0 = math.log(P0)
            ln_P1 = math.log(P1)
            if ln_P1 == ln_P0:
                return T0
            frac = (ln_P - ln_P0) / (ln_P1 - ln_P0)
            return T0 + frac * (T1 - T0)
    
    # Should not reach here
    raise ValueError("Interpolation failed")


def read_outer_tp(path: Path) -> List[Tuple[float, float]]:
    """Read outer TP CSV file."""
    rows = []
    with open(path, "r") as f:
        reader = csv.reader(f)
        header = next(reader)
        if header != ["P_bar", "T_K"]:
            raise ValueError(f"Unexpected header: {header}")
        for row in reader:
            if len(row) != 2:
                raise ValueError(f"Invalid row: {row}")
            P = float(row[0])
            T = float(row[1])
            if not check_positive(P) or not check_positive(T):
                raise ValueError(f"Invalid values: P={P}, T={T}")
            rows.append((P, T))
    
    if len(rows) < 2:
        raise ValueError("Need at least 2 TP rows")
    
    # Check strictly increasing
    for i in range(1, len(rows)):
        if rows[i][0] <= rows[i-1][0]:
            raise ValueError(f"Pressures not strictly increasing at index {i}")
    
    return rows


# ==============================================================================
# Profile Building
# ==============================================================================

def build_profile(outer_rows: List[Tuple[float, float]], 
                  deep_rows: List[Tuple[float, float]], 
                  required_bar: List[float]) -> List[Tuple[float, float]]:
    """
    Build composite profile from outer and deep rows.
    
    Args:
        outer_rows: Original outer TP rows (P_bar, T_K)
        deep_rows: Deep thermal rows (P_bar, T_K)
        required_bar: Required pressure nodes to include
    
    Returns:
        Combined sorted profile rows
    """
    # Find first deep pressure
    if not deep_rows:
        raise ValueError("No deep rows provided")
    first_deep_P = deep_rows[0][0]
    
    # Preserve outer nodes strictly below first deep pressure
    profile = []
    for P, T in outer_rows:
        if P < first_deep_P:
            profile.append((P, T))
    
    # Add all deep nodes
    profile.extend(deep_rows)
    
    # Sort by pressure
    profile.sort(key=lambda x: x[0])
    
    # Remove duplicates (exact same pressure)
    deduped = []
    for P, T in profile:
        if not deduped or abs(P - deduped[-1][0]) > 1e-15:
            deduped.append((P, T))
    profile = deduped
    
    # Add required pressure nodes by interpolation
    for P_req in required_bar:
        # Check if already present within relative tolerance
        found = False
        for P, T in profile:
            if abs(P - P_req) / max(P_req, 1e-300) < 1e-12:
                found = True
                break
        if not found:
            # Interpolate T at P_req
            T_interp = interpolate_tp(profile, P_req)
            profile.append((P_req, T_interp))
            profile.sort(key=lambda x: x[0])
    
    # Validate final profile
    for i in range(len(profile)):
        P, T = profile[i]
        if not check_positive(P) or not check_positive(T):
            raise ValueError(f"Invalid profile point: P={P}, T={T}")
        if i > 0 and profile[i][0] <= profile[i-1][0]:
            raise ValueError(f"Profile pressures not strictly increasing at index {i}")
    
    return profile


# ==============================================================================
# Configuration Validation
# ==============================================================================

def validate_config(config: Dict[str, Any]) -> None:
    """Validate configuration dictionary."""
    # Required fields
    if "id" not in config:
        raise ValueError("Config missing 'id'")
    if not validate_id(config["id"]):
        raise ValueError(f"Invalid id: {config['id']}")
    
    if "Zout" not in config:
        raise ValueError("Config missing 'Zout'")
    if "Zin" not in config:
        raise ValueError("Config missing 'Zin'")
    if "join_GPa" not in config:
        raise ValueError("Config missing 'join_GPa'")
    
    # Optional with defaults
    M = config.get("M", 8.04)
    Fe = config.get("Fe", 0.2991)
    shape = config.get("shape", "smooth")
    Plo_bar = config.get("Plo_bar", 100000)
    Phi_bar = config.get("Phi_bar", 1000000)
    Pend_GPa = config.get("Pend_GPa", 700)
    eta = config.get("eta", 0.01)
    dlnP = config.get("dlnP", 0.005)
    precision = config.get("precision", "normal")
    
    # Validate numeric fields
    if not check_positive(M):
        raise ValueError(f"Invalid M: {M}")
    
    if not check_finite(Fe) or Fe <= 0.20001 or Fe >= 1.0:
        raise ValueError(f"Invalid Fe: {Fe}, must be >0.20001 and <1")
    
    if shape not in VALID_SHAPES:
        raise ValueError(f"Invalid shape: {shape}")
    
    Zout = config["Zout"]
    Zin = config["Zin"]
    if not check_finite(Zout) or not check_finite(Zin):
        raise ValueError("Zout and Zin must be finite")
    if not (0 <= Zout <= Zin <= 1):
        raise ValueError(f"Invalid Z range: 0 <= Zout({Zout}) <= Zin({Zin}) <= 1")
    
    if not check_positive(Plo_bar):
        raise ValueError(f"Invalid Plo_bar: {Plo_bar}")
    if not check_positive(Phi_bar):
        raise ValueError(f"Invalid Phi_bar: {Phi_bar}")
    if not check_positive(config["join_GPa"]):
        raise ValueError(f"Invalid join_GPa: {config['join_GPa']}")
    
    # Validate join_GPa < Pend_GPa and Pend_GPa >= Phi_bar conversion
    join_GPa = config["join_GPa"]
    if join_GPa >= Pend_GPa:
        raise ValueError(f"join_GPa ({join_GPa}) must be < Pend_GPa ({Pend_GPa})")
    if Pend_GPa * 1e4 < Phi_bar:
        raise ValueError(f"Pend_GPa ({Pend_GPa}) converts to {Pend_GPa * 1e4} bar, must be >= Phi_bar ({Phi_bar})")
    if not check_positive(Pend_GPa):
        raise ValueError(f"Invalid Pend_GPa: {Pend_GPa}")
    
    if eta != REQUIRED_ETA:
        raise ValueError(f"eta must be exactly {REQUIRED_ETA}, got {eta}")
    
    if not check_positive(dlnP):
        raise ValueError(f"Invalid dlnP: {dlnP}")
    
    if precision not in VALID_PRECISIONS:
        raise ValueError(f"Invalid precision: {precision}")


# ==============================================================================
# Prepare Phase
# ==============================================================================

def prepare(root: Path, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prepare a case directory with thermal.csv and profile.csv.
    
    Returns receipt dictionary.
    """
    # Validate root
    if Path(root).resolve() != ROOT.resolve():
        raise ValueError(f"root must be module ROOT: {root}")
    if root.drive.lower() != "d:":
        raise ValueError(f"root drive must be D:, got {root.drive}")
    
    # Validate config
    validate_config(config)
    
    case_id = config["id"]
    prepared_dir = root / "prepared" / case_id
    
    # Check if already exists
    if prepared_dir.exists():
        raise FileExistsError(f"Prepared directory already exists: {prepared_dir}")
    
    # Ensure within root
    if not ensure_within_root(prepared_dir):
        raise ValueError(f"Prepared directory outside root: {prepared_dir}")
    
    # Create directory
    prepared_dir.mkdir(parents=True, exist_ok=False)
    
    # Extract config values
    M = config.get("M", 8.04)
    Fe = config.get("Fe", 0.2991)
    shape = config.get("shape", "smooth")
    Zout = config["Zout"]
    Zin = config["Zin"]
    Plo_bar = config.get("Plo_bar", 100000)
    Phi_bar = config.get("Phi_bar", 1000000)
    join_GPa = config["join_GPa"]
    Pend_GPa = config.get("Pend_GPa", 700)
    eta = config.get("eta", 0.01)
    dlnP = config.get("dlnP", 0.005)
    precision = config.get("precision", "normal")
    
    # Convert units
    PstartPa = join_GPa * 1e9
    PendPa = Pend_GPa * 1e9
    PloPa = Plo_bar * 1e5
    PhiPa = Phi_bar * 1e5
    
    # Read outer TP
    outer_tp_path = OUTER_TP_WIN
    if not outer_tp_path.exists():
        raise FileNotFoundError(f"Outer TP file not found: {outer_tp_path}")
    outer_rows = read_outer_tp(outer_tp_path)
    
    # Get Tstart at join_GPa (converted to bar)
    join_bar = join_GPa * 1e4
    TstartK = interpolate_tp(outer_rows, join_bar)
    
    # Prepare thermal command
    out_csv = prepared_dir / "thermal.csv"
    label = case_id
    
    thermal_cmd = [
        "wsl.exe", "--exec", "env",
        f"TMPDIR={WSL_TMPDIR}",
        "timeout", str(THERMAL_TIMEOUT),
        THERMAL_EXE_WSL,
        POTENTIAL_WSL,
        str(PstartPa),
        str(TstartK),
        str(PendPa),
        shape,
        str(Zout),
        str(Zin),
        str(PloPa),
        str(PhiPa),
        str(eta),
        str(dlnP),
        to_wsl_path(out_csv),
        label
    ]
    
    # Record start time
    start_time = time.time()
    
    # Run thermal command
    try:
        result = subprocess.run(
            thermal_cmd,
            capture_output=True,
            timeout=THERMAL_TIMEOUT + 10,
            cwd=str(root)
        )
        exit_code = result.returncode
        stdout_bytes = result.stdout
        stderr_bytes = result.stderr
    except subprocess.TimeoutExpired as e:
        exit_code = -1
        stdout_bytes = e.stdout if e.stdout else b""
        stderr_bytes = e.stderr if e.stderr else b""
    
    wall_time = time.time() - start_time
    
    # Save stdout/stderr
    stdout_path = prepared_dir / "thermal.stdout"
    stderr_path = prepared_dir / "thermal.stderr"
    atomic_write_bytes(stdout_path, stdout_bytes)
    atomic_write_bytes(stderr_path, stderr_bytes)
    
    # Compute hashes
    hashes = {
        "thermal_exe": sha256_file(THERMAL_EXE_WIN) if THERMAL_EXE_WIN.exists() else "missing",
        "native_exe": sha256_file(NATIVE_EXE_WIN) if NATIVE_EXE_WIN.exists() else "missing",
        "potential": sha256_file(POTENTIAL_WIN) if POTENTIAL_WIN.exists() else "missing",
        "outer_tp": sha256_file(outer_tp_path),
        "config": sha256_bytes(json.dumps(config, sort_keys=True).encode()),
    }
    
    # Build receipt
    receipt = {
        "status": "UNKNOWN",
        "case_id": case_id,
        "config": config,
        "thermal_argv": thermal_cmd,
        "wall_time_seconds": wall_time,
        "exit_code": exit_code,
        "hashes": hashes,
        "stdout_sha256": sha256_bytes(stdout_bytes),
        "stderr_sha256": sha256_bytes(stderr_bytes),
        "timestamp": time.time(),
    }
    
    # Check thermal success
    if exit_code != 0:
        receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
        atomic_write_json(prepared_dir / "receipt.json", receipt)
        return receipt
    
    # Validate thermal CSV
    if not out_csv.exists():
        receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
        atomic_write_json(prepared_dir / "receipt.json", receipt)
        return receipt
    
    try:
        thermal_rows = validate_thermal_csv(out_csv, join_bar, shape, Zout, Zin, Plo_bar, Phi_bar)
    except Exception as e:
        receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
        receipt["validation_error"] = str(e)
        atomic_write_json(prepared_dir / "receipt.json", receipt)
        return receipt
    
    # Verify thermal.csv.thermo.csv exists (native diagnostic output)
    thermo_csv = prepared_dir / "thermal.csv.thermo.csv"
    if not thermo_csv.exists():
        receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
        receipt["validation_error"] = "thermal.csv.thermo.csv missing"
        atomic_write_json(prepared_dir / "receipt.json", receipt)
        return receipt
    
    # Verify last thermal P matches Pend_GPa*1e4 and first T matches TstartK
    last_P_bar = thermal_rows[-1][0]
    expected_last_P_bar = Pend_GPa * 1e4
    if abs(last_P_bar - expected_last_P_bar) / expected_last_P_bar > 1e-10:
        receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
        receipt["validation_error"] = f"Last thermal P {last_P_bar} doesn't match Pend_GPa*1e4 {expected_last_P_bar}"
        atomic_write_json(prepared_dir / "receipt.json", receipt)
        return receipt
    
    first_T = thermal_rows[0][1]
    if abs(first_T - TstartK) / TstartK > 1e-10:
        receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
        receipt["validation_error"] = f"First thermal T {first_T} doesn't match TstartK {TstartK}"
        atomic_write_json(prepared_dir / "receipt.json", receipt)
        return receipt
    
    # Validate diagnostic header and content
    with open(thermo_csv, "r") as f:
        reader = csv.reader(f)
        thermo_header = next(reader)
        expected_thermo_header = ["P_bar", "T_K", "Z", "dZ_dlnP", "chiZ", "delta", "B", "nabla_ad", "nabla_T", "Ledoux_margin", "eta"]
        if thermo_header != expected_thermo_header:
            receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
            receipt["validation_error"] = f"Unexpected thermo header: {thermo_header}"
            atomic_write_json(prepared_dir / "receipt.json", receipt)
            return receipt
        
        thermo_rows = []
        for row in reader:
            if len(row) != 11:
                receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
                receipt["validation_error"] = f"Invalid thermo row length: {len(row)}"
                atomic_write_json(prepared_dir / "receipt.json", receipt)
                return receipt
            try:
                P = float(row[0])
                T = float(row[1])
                Z = float(row[2])
                dZ_dlnP = float(row[3])
                chiZ = float(row[4])
                delta = float(row[5])
                B = float(row[6])
                nabla_ad = float(row[7])
                nabla_T = float(row[8])
                Ledoux_margin = float(row[9])
                eta_val = float(row[10])
            except ValueError as e:
                receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
                receipt["validation_error"] = f"Invalid thermo row value: {e}"
                atomic_write_json(prepared_dir / "receipt.json", receipt)
                return receipt
            
            if not all(check_finite(x) for x in [P, T, Z, dZ_dlnP, chiZ, delta, B, nabla_ad, nabla_T, Ledoux_margin, eta_val]):
                receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
                receipt["validation_error"] = f"Non-finite values in thermo row: {row}"
                atomic_write_json(prepared_dir / "receipt.json", receipt)
                return receipt
            
            thermo_rows.append((P, T, Z, dZ_dlnP, chiZ, delta, B, nabla_ad, nabla_T, Ledoux_margin, eta_val))
    
    # Verify thermo row count matches thermal row count
    if len(thermo_rows) != len(thermal_rows):
        receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
        receipt["validation_error"] = f"Thermo row count {len(thermo_rows)} doesn't match thermal row count {len(thermal_rows)}"
        atomic_write_json(prepared_dir / "receipt.json", receipt)
        return receipt
    
    # Verify P, T, Z coordinates match between thermo and thermal rows
    for i, (thermo_row, thermal_row) in enumerate(zip(thermo_rows, thermal_rows)):
        P_thermo, T_thermo, Z_thermo = thermo_row[0], thermo_row[1], thermo_row[2]
        P_thermal, T_thermal, Z_thermal = thermal_row[0], thermal_row[1], thermal_row[2]
        
        if abs(P_thermo - P_thermal) / max(abs(P_thermal), 1e-300) > 1e-10:
            receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
            receipt["validation_error"] = f"P mismatch at row {i}: thermo={P_thermo}, thermal={P_thermal}"
            atomic_write_json(prepared_dir / "receipt.json", receipt)
            return receipt
        
        if abs(T_thermo - T_thermal) / max(abs(T_thermal), 1e-300) > 1e-10:
            receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
            receipt["validation_error"] = f"T mismatch at row {i}: thermo={T_thermo}, thermal={T_thermal}"
            atomic_write_json(prepared_dir / "receipt.json", receipt)
            return receipt
        
        if abs(Z_thermo - Z_thermal) > 1e-10:
            receipt["status"] = "PROVIDER_OR_THERMAL_FAILURE_UNKNOWN"
            receipt["validation_error"] = f"Z mismatch at row {i}: thermo={Z_thermo}, thermal={Z_thermal}"
            atomic_write_json(prepared_dir / "receipt.json", receipt)
            return receipt
    
    # Build profile
    deep_rows = [(row[0], row[1]) for row in thermal_rows]  # P_bar, T_K
    required_bar = [Plo_bar, Phi_bar]
    profile_rows = build_profile(outer_rows, deep_rows, required_bar)
    
    # Write profile.csv
    profile_path = prepared_dir / "profile.csv"
    with open(profile_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["P_bar", "T_K"])
        for P, T in profile_rows:
            writer.writerow([f"{P:.17g}", f"{T:.17g}"])
    
    # Save case.json
    case_json_path = prepared_dir / "case.json"
    atomic_write_json(case_json_path, config)
    
    # Update receipt
    receipt["status"] = "PREPARED"
    receipt["thermal_csv_sha256"] = sha256_file(out_csv)
    receipt["thermo_csv_sha256"] = sha256_file(thermo_csv)
    receipt["profile_csv_sha256"] = sha256_file(profile_path)
    receipt["profile_rows"] = len(profile_rows)
    receipt["thermal_rows"] = len(thermal_rows)
    receipt["TstartK"] = TstartK
    receipt["join_bar"] = join_bar
    
    atomic_write_json(prepared_dir / "receipt.json", receipt)
    
    return receipt


def validate_thermal_csv(path: Path, join_bar: float, shape: str, 
                         Zout: float, Zin: float, Plo_bar: float, 
                         Phi_bar: float) -> List[Tuple[float, ...]]:
    """
    Validate thermal CSV file.
    
    Returns list of rows as tuples.
    """
    rows = []
    with open(path, "r") as f:
        reader = csv.reader(f)
        header = next(reader)
        expected_header = ["P_bar", "T_K", "Z", "rho_kg_m3", "cp_J_kg_K", "alpha_per_K", "nabla_ad"]
        if header != expected_header:
            raise ValueError(f"Unexpected thermal CSV header: {header}")
        
        for row in reader:
            if len(row) != 7:
                raise ValueError(f"Invalid thermal row: {row}")
            P = float(row[0])
            T = float(row[1])
            Z = float(row[2])
            rho = float(row[3])
            cp = float(row[4])
            alpha = float(row[5])
            nabla = float(row[6])
            
            if not all(check_finite(x) for x in [P, T, Z, rho, cp, alpha, nabla]):
                raise ValueError(f"Non-finite values in row: {row}")
            if not all(x > 0 for x in [T, rho, cp, alpha, nabla]):
                raise ValueError(f"Non-positive values in row: {row}")
            if not (0 <= Z <= 1):
                raise ValueError(f"Z out of range: {Z}")
            
            rows.append((P, T, Z, rho, cp, alpha, nabla))
    
    if len(rows) < 2:
        raise ValueError("Need at least 2 thermal rows")
    
    # Check first pressure matches join_bar
    if abs(rows[0][0] - join_bar) / join_bar > 1e-10:
        raise ValueError(f"First pressure {rows[0][0]} doesn't match join_bar {join_bar}")
    
    # Check strictly increasing pressure
    for i in range(1, len(rows)):
        if rows[i][0] <= rows[i-1][0]:
            raise ValueError(f"Pressures not strictly increasing at index {i}")
    
    # Verify analytic Z(P)
    for P, T, Z, rho, cp, alpha, nabla in rows:
        Z_analytic = analytic_Z(P, shape, Zout, Zin, Plo_bar, Phi_bar)
        if abs(Z - Z_analytic) > 1e-8:
            raise ValueError(f"Z mismatch at P={P}: CSV={Z}, analytic={Z_analytic}")
    
    return rows


def analytic_Z(P_bar: float, shape: str, Zout: float, Zin: float, 
               Plo_bar: float, Phi_bar: float) -> float:
    """Compute analytic Z at given pressure."""
    if P_bar <= Plo_bar:
        return Zout
    elif P_bar >= Phi_bar:
        return Zin
    else:
        if shape == "smooth":
            # Smooth interpolation (cubic smoothstep)
            x = (math.log(P_bar) - math.log(Plo_bar)) / (math.log(Phi_bar) - math.log(Plo_bar))
            # Cubic smoothstep: 3*t*t - 2*t*t*t
            Z = Zout + (Zin - Zout) * (3.0 * x * x - 2.0 * x * x * x)
            return Z
        elif shape == "linear":
            # Linear in log P
            x = (math.log(P_bar) - math.log(Plo_bar)) / (math.log(Phi_bar) - math.log(Plo_bar))
            return Zout + (Zin - Zout) * x
        else:
            raise ValueError(f"Unknown shape: {shape}")


# ==============================================================================
# Run Native Phase
# ==============================================================================

def run_native(root: Path, caseid: str) -> Dict[str, Any]:
    """
    Run native executable for a prepared case.
    
    Returns receipt dictionary.
    """
    # Validate root
    if Path(root).resolve() != ROOT.resolve():
        raise ValueError(f"root must be module ROOT: {root}")
    if root.drive.lower() != "d:":
        raise ValueError(f"root drive must be D:, got {root.drive}")
    
    if not validate_id(caseid):
        raise ValueError(f"Invalid caseid: {caseid}")
    
    prepared_dir = root / "prepared" / caseid
    results_dir = root / "results" / caseid
    profile_path = prepared_dir / "profile.csv"
    thermal_path = prepared_dir / "thermal.csv"
    
    # Early symlink/path guard before any receipt access
    for p in (prepared_dir, prepared_dir / "receipt.json", prepared_dir / "case.json", profile_path, thermal_path, prepared_dir / "thermal.csv.thermo.csv"):
        if not ensure_within_root(p): raise ValueError(f"Path outside root: {p}")
    
    # Check prepared exists
    if not prepared_dir.exists():
        raise FileNotFoundError(f"Prepared directory not found: {prepared_dir}")
    
    # Check receipt exists
    receipt_path = prepared_dir / "receipt.json"
    if not receipt_path.exists():
        raise FileNotFoundError(f"Receipt not found: {receipt_path}")
    
    # Load receipt
    with open(receipt_path, "r") as f:
        prep_receipt = json.load(f)
    
    if prep_receipt.get("status") != "PREPARED":
        raise ValueError(f"Case not successfully prepared: {prep_receipt.get('status')}")
    
    # Check results doesn't exist
    if results_dir.exists():
        raise FileExistsError(f"Results directory already exists: {results_dir}")
    
    # Ensure within root
    if not ensure_within_root(results_dir):
        raise ValueError(f"Results directory outside root: {results_dir}")
    
    # Resolve and guard all prepared files within module ROOT before any reading
    prepared_dir_resolved = prepared_dir.resolve()
    if not ensure_within_root(prepared_dir_resolved):
        raise ValueError(f"Prepared directory outside root: {prepared_dir_resolved}")
    
    receipt_path_resolved = receipt_path.resolve()
    if not ensure_within_root(receipt_path_resolved):
        raise ValueError(f"Receipt path outside root: {receipt_path_resolved}")
    
    case_json_path = prepared_dir / "case.json"
    case_json_path_resolved = case_json_path.resolve()
    if not ensure_within_root(case_json_path_resolved):
        raise ValueError(f"case.json path outside root: {case_json_path_resolved}")
    
    profile_path_resolved = profile_path.resolve()
    if not ensure_within_root(profile_path_resolved):
        raise ValueError(f"profile.csv path outside root: {profile_path_resolved}")
    
    thermal_path_resolved = thermal_path.resolve()
    if not ensure_within_root(thermal_path_resolved):
        raise ValueError(f"thermal.csv path outside root: {thermal_path_resolved}")
    
    thermo_csv_path = prepared_dir / "thermal.csv.thermo.csv"
    thermo_csv_path_resolved = thermo_csv_path.resolve()
    if not ensure_within_root(thermo_csv_path_resolved):
        raise ValueError(f"thermal.csv.thermo.csv path outside root: {thermo_csv_path_resolved}")
    
    # Verify hashes and config BEFORE creating results directory
    if sha256_file(profile_path_resolved) != prep_receipt.get("profile_csv_sha256"):
        raise ValueError("Profile CSV hash mismatch")
    if sha256_file(thermal_path_resolved) != prep_receipt.get("thermal_csv_sha256"):
        raise ValueError("Thermal CSV hash mismatch")
    if sha256_file(thermo_csv_path_resolved) != prep_receipt.get("thermo_csv_sha256"):
        raise ValueError("Thermo CSV hash mismatch")
    
    # Load config and validate
    with open(case_json_path_resolved, "r") as f:
        config = json.load(f)
    validate_config(config)
    
    # Verify config hash matches prepare receipt
    config_hash = sha256_bytes(json.dumps(config, sort_keys=True).encode())
    if config_hash != prep_receipt.get("hashes", {}).get("config"):
        raise ValueError("Config hash mismatch with prepare receipt")
    
    # Verify native executable hash
    if sha256_file(NATIVE_EXE_WIN) != prep_receipt.get("hashes", {}).get("native_exe"):
        raise ValueError("Native executable hash mismatch")
    
    # Create results directory
    results_dir.mkdir(parents=True, exist_ok=False)
    
    # Verify prepared files
    if not profile_path_resolved.exists() or not thermal_path_resolved.exists() or not thermo_csv_path_resolved.exists():
        raise FileNotFoundError("Prepared files missing")
    
    # Verify executable exists
    if not NATIVE_EXE_WIN.exists():
        raise FileNotFoundError(f"Native executable not found: {NATIVE_EXE_WIN}")
    
    # Extract config values
    M = config.get("M", 8.04)
    Fe = config.get("Fe", 0.2991)
    shape = config.get("shape", "smooth")
    Zout = config["Zout"]
    Zin = config["Zin"]
    Plo_bar = config.get("Plo_bar", 100000)
    Phi_bar = config.get("Phi_bar", 1000000)
    precision = config.get("precision", "normal")
    
    # Output CSV path
    out_csv = results_dir / "OUT.csv"
    
    # Build native command
    profile_wsl = to_wsl_path(profile_path)
    thermal_wsl = to_wsl_path(thermal_path)
    out_csv_wsl = to_wsl_path(out_csv)
    
    native_cmd = [
        "wsl.exe", "--cd", NATIVE_BACKEND_WSL,
        "--exec", "env",
        f"TMPDIR={WSL_TMPDIR}",
        f"TOI_DEEP_CURVE={thermal_wsl}",
        "TOI_DENSITY_BACKEND=path",
        "timeout", str(NATIVE_TIMEOUT),
        NATIVE_EXE_WSL,
        profile_wsl,
        out_csv_wsl,
        precision,
        str(M),
        str(Fe),
        shape,
        str(Zout),
        str(Zin),
        str(Plo_bar),
        str(Phi_bar)
    ]
    
    # Record start
    start_time = time.time()
    host_start = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    
    # Write RUNNING STARTED.json
    running_receipt = {
        "status": "RUNNING",
        "case_id": caseid,
        "argv": native_cmd,
        "input_hashes": {
            "profile_csv": prep_receipt.get("profile_csv_sha256"),
            "thermal_csv": prep_receipt.get("thermal_csv_sha256"),
            "thermo_csv": prep_receipt.get("thermo_csv_sha256"),
        },
        "binary_sha256": sha256_file(NATIVE_EXE_WIN),
        "host_start": host_start,
        "timestamp": time.time(),
    }
    atomic_write_json(results_dir / "STARTED.json", running_receipt)
    
    # Run native command
    try:
        result = subprocess.run(
            native_cmd,
            capture_output=True,
            timeout=NATIVE_SUBPROCESS_LIMIT,
            cwd=str(root)
        )
        exit_code = result.returncode
        stdout_bytes = result.stdout
        stderr_bytes = result.stderr
        timed_out = False
    except subprocess.TimeoutExpired as e:
        exit_code = -1
        stdout_bytes = e.stdout if e.stdout else b""
        stderr_bytes = e.stderr if e.stderr else b""
        timed_out = True
    
    wall_time = time.time() - start_time
    
    # Save stdout/stderr
    stdout_path = results_dir / "native.stdout"
    stderr_path = results_dir / "native.stderr"
    atomic_write_bytes(stdout_path, stdout_bytes)
    atomic_write_bytes(stderr_path, stderr_bytes)
    
    # Build final receipt
    final_receipt = {
        "status": "UNKNOWN",
        "case_id": caseid,
        "argv": native_cmd,
        "wall_time_seconds": wall_time,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "stdout_sha256": sha256_bytes(stdout_bytes),
        "stderr_sha256": sha256_bytes(stderr_bytes),
        "binary_sha256": sha256_file(NATIVE_EXE_WIN),
        "input_hashes": {
            "profile_csv": prep_receipt.get("profile_csv_sha256"),
            "thermal_csv": prep_receipt.get("thermal_csv_sha256"),
            "thermo_csv": prep_receipt.get("thermo_csv_sha256"),
        },
        "host_start": host_start,
        "host_end": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "timestamp": time.time(),
    }
    
    # Check success
    if exit_code == 0 and out_csv.exists() and not timed_out:
        # Check for meta file
        meta_path = results_dir / "OUT.csv.meta.csv"
        if meta_path.exists():
            final_receipt["status"] = "NEEDS_INDEPENDENT_CHECK"
            final_receipt["output_csv_sha256"] = sha256_file(out_csv)
            final_receipt["meta_sha256"] = sha256_file(meta_path)
        else:
            final_receipt["status"] = "NEEDS_INDEPENDENT_CHECK"
            final_receipt["output_csv_sha256"] = sha256_file(out_csv)
    else:
        final_receipt["status"] = "NUMERICAL_OR_PROVIDER_FAILURE_NOT_PHYSICAL_REJECTION"
    
    atomic_write_json(results_dir / "receipt.json", final_receipt)
    
    return final_receipt


# ==============================================================================
# CLI
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(description="TOI-732c study runner")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # Prepare subcommand
    prepare_parser = subparsers.add_parser("prepare", help="Prepare a case")
    prepare_parser.add_argument("config_json", type=str, help="Path to config JSON file")
    
    # Run subcommand
    run_parser = subparsers.add_parser("run", help="Run native for a prepared case")
    run_parser.add_argument("case_id", type=str, help="Case ID")
    
    args = parser.parse_args()
    
    if args.command == "prepare":
        config_path = Path(args.config_json)
        if not config_path.exists():
            print(json.dumps({"status": "ERROR", "error": f"Config file not found: {config_path}"}))
            return 1
        
        try:
            with open(config_path, "r") as f:
                config = json.load(f)
            
            receipt = prepare(ROOT, config)
            print(json.dumps({"status": receipt["status"], "case_id": receipt.get("case_id")}))
            
            if receipt["status"] == "PREPARED":
                return 0
            else:
                return 1
        except Exception as e:
            print(json.dumps({"status": "ERROR", "error": str(e)}))
            return 1
    
    elif args.command == "run":
        try:
            receipt = run_native(ROOT, args.case_id)
            print(json.dumps({"status": receipt["status"], "case_id": receipt.get("case_id")}))
            
            if receipt["status"] == "NEEDS_INDEPENDENT_CHECK":
                return 0
            else:
                return 1
        except Exception as e:
            print(json.dumps({"status": "ERROR", "error": str(e)}))
            return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())