#!/usr/bin/env python3
"""Adaptive next-point proposer for planetary interior parameter sweeps."""

import json
import math
import sys
from collections import defaultdict

OBS_RANGE = (2.28, 2.49)
WATER_END = 0.995


def _is_finite(v):
    return v is not None and math.isfinite(v)


def _valid_z(z):
    return _is_finite(z) and 0.0 < z < 1.0


def _valid_eta(eta):
    return _is_finite(eta) and 0.0 <= eta <= 1.0


def _parse_records(data):
    if isinstance(data, dict):
        meta = {k: v for k, v in data.items() if k != "records"}
        records = data.get("records", [])
    elif isinstance(data, list):
        meta = {}
        records = data
    else:
        raise ValueError("data JSON must be list or object with 'records' key")

    parsed = []
    for r in records:
        if not isinstance(r, dict):
            raise ValueError("each record must be an object")
        z = r.get("z")
        eta = r.get("eta")
        r_earth = r.get("R_Earth")
        if r_earth is not None and (not isinstance(r_earth, (int, float)) or not math.isfinite(r_earth)):
            raise ValueError(f"invalid R_Earth in record: {r}")
        if not _valid_z(z) or not _valid_eta(eta):
            raise ValueError(f"invalid z/eta in record: {r}")
        parsed.append(r)
    return parsed, meta


def _corner_key(z, eta):
    return (round(z, 12), round(eta, 12))


def _phase_signature(r):
    """Return a compact signature of phase/status fields."""
    sig = []
    for field in ("numerical_status", "mixed_statuses", "interface_diagnostics"):
        val = r.get(field)
        if val is None:
            sig.append("none")
        elif isinstance(val, list):
            sig.append(tuple(val))
        else:
            sig.append(str(val))
    return tuple(sig)


def _r_range(r):
    """Return (min_R, max_R) from record if both finite, else None."""
    re_val = r.get("R_Earth")
    if re_val is not None and not _is_finite(re_val):
        raise ValueError(f"R_Earth must be finite if present, got: {re_val}")
    if _is_finite(re_val):
        return (re_val, re_val)
    return None


def _ranges_intersect_obs(rng):
    if rng is None:
        return False
    lo, hi = rng
    return hi >= OBS_RANGE[0] and lo <= OBS_RANGE[1]


def _ranges_far_from_obs(rng):
    if rng is None:
        return False
    lo, hi = rng
    return hi < OBS_RANGE[0] - 0.5 or lo > OBS_RANGE[1] + 0.5


def suggest(records, limit=4):
    """Return list of candidate dicts with z, eta, priority, reasons, status."""
    if not isinstance(limit, int) or limit <= 0:
        raise ValueError("limit must be a positive integer")
    if not records:
        return []

    parsed, _ = _parse_records(records if isinstance(records, list) else {"records": records})

    # Build lookup of existing corners
    corners = {}
    for r in parsed:
        key = _corner_key(r["z"], r["eta"])
        corners[key] = r

    # Collect unique sorted axes
    z_vals = sorted({round(r["z"], 12) for r in parsed})
    eta_vals = sorted({round(r["eta"], 12) for r in parsed})

    # Broadcast baseline: all eta=0 equivalent, ensure exists across all z
    eta0_records = [r for r in parsed if abs(r["eta"]) < 1e-12]
    if eta0_records:
        baseline = eta0_records[0]
        for z in z_vals:
            key = _corner_key(z, 0.0)
            if key not in corners:
                corners[key] = dict(baseline, z=z, eta=0.0)

    # Recompute axes after broadcast
    z_vals = sorted({k[0] for k in corners})
    eta_vals = sorted({k[1] for k in corners})

    # Generate candidate centres from adjacent rectangles
    candidates = []
    seen = set()

    for i in range(len(z_vals) - 1):
        z_mid = (z_vals[i] + z_vals[i + 1]) / 2.0
        for j in range(len(eta_vals) - 1):
            eta_mid = (eta_vals[j] + eta_vals[j + 1]) / 2.0
            key = _corner_key(z_mid, eta_mid)
            if key in corners:
                continue
            if key in seen:
                continue
            seen.add(key)

            # Four corners of the rectangle
            c00 = corners.get(_corner_key(z_vals[i], eta_vals[j]))
            c10 = corners.get(_corner_key(z_vals[i + 1], eta_vals[j]))
            c01 = corners.get(_corner_key(z_vals[i], eta_vals[j + 1]))
            c11 = corners.get(_corner_key(z_vals[i + 1], eta_vals[j + 1]))

            corner_list = [c00, c10, c01, c11]
            missing = sum(1 for c in corner_list if c is None)
            failures = sum(
                1 for c in corner_list
                if c is not None and c.get("numerical_status") not in (None, "ok", "success", 0, "NUMERICAL_PASS", "PASS_CONDITIONAL_NUMERICAL")
            )

            reasons = []
            score = 0

            # Global exploration priority: every cell gets positive weight
            score += 1
            reasons.append("global_exploration")

            # Missing or failed corners raise priority (discovery, not exclusion)
            if missing > 0:
                score += 3 * missing
                reasons.append(f"missing_corners:{missing}")
            if failures > 0:
                score += 2 * failures
                reasons.append(f"failed_corners:{failures}")

            # R range intersection with observation interval
            r_ranges = [_r_range(c) for c in corner_list if c is not None]
            valid_ranges = [rng for rng in r_ranges if rng is not None]
            if valid_ranges:
                min_corner = min(rng[0] for rng in valid_ranges)
                max_corner = max(rng[1] for rng in valid_ranges)
                aggregate_range = (min_corner, max_corner)
                intersects = _ranges_intersect_obs(aggregate_range)
                if intersects:
                    score += 4
                    reasons.append("R_intersects_observation")

                # Phase/status signature changes
                sigs = [_phase_signature(c) for c in corner_list if c is not None]
                unique_sigs = set(sigs)
                if len(unique_sigs) > 1:
                    score += 2
                    reasons.append("phase_signature_change")

                # Far from observation and same phase flags -> lower priority, not zero
                all_far = all(_ranges_far_from_obs(rng) for rng in valid_ranges)
                if all_far and len(unique_sigs) == 1:
                    score -= 1
                    reasons.append("far_from_obs_same_phase")

            # Ensure positive score
            if score < 1:
                score = 1

            candidates.append({
                "z": round(z_mid, 12),
                "eta": round(eta_mid, 12),
                "priority": score,
                "reasons": reasons,
                "status": "PLANNED_NOT_RUN",
                "R_Earth": None,
            })

    # Deduplicate and sort
    deduped = {}
    for c in candidates:
        key = _corner_key(c["z"], c["eta"])
        if key not in deduped or c["priority"] > deduped[key]["priority"]:
            deduped[key] = c

    sorted_candidates = sorted(
        deduped.values(),
        key=lambda x: (-x["priority"], x["z"], x["eta"])
    )

    return sorted_candidates[:limit]


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Adaptive next-point proposer")
    parser.add_argument("--data", required=True, help="Input JSON file with records")
    parser.add_argument("--out", required=True, help="Output JSON file (must not exist)")
    parser.add_argument("--limit", type=int, default=4, help="Max candidates to return")
    args = parser.parse_args()

    if args.limit <= 0:
        raise ValueError("--limit must be positive")

    if not isinstance(args.limit, int):
        raise ValueError("--limit must be an integer")

    import os
    if os.path.exists(args.out):
        raise FileExistsError(f"Output file already exists: {args.out}")

    with open(args.data, "r") as f:
        data = json.load(f)

    parsed, meta = _parse_records(data)

    if not parsed:
        suggestions = []
    else:
        suggestions = suggest(parsed, limit=args.limit)

    output = {
        "suggestions": suggestions,
        "scope": {
            "disclaimer": (
                "heuristic priority not proof all regions found; "
                "corner agreement no completeness guarantee; "
                "predictions not actual radii"
            ),
            "no_actual_forward_runs": True,
            "planned_count": len(suggestions),
        },
    }
    if meta:
        output["metadata"] = meta

    with open(args.out, "w") as f:
        json.dump(output, f, indent=2)

    print(f"Planned {len(suggestions)} next-point candidates.")
    for s in suggestions:
        print(f"  z={s['z']:.6f} eta={s['eta']:.6f} priority={s['priority']} reasons={s['reasons']}")


if __name__ == "__main__":
    main()