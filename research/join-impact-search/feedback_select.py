import json
import sys
import math
from typing import Any, Dict, List, Optional, Tuple


def _validate_state(state: Any) -> Dict[str, Any]:
    if not isinstance(state, dict):
        raise ValueError("state must be a dict")
    nodes = state.get("nodes")
    if not isinstance(nodes, list) or len(nodes) != 25:
        raise ValueError("nodes must be a list of 25")
    seen_ids = set()
    seen_coords = set()
    for node in nodes:
        if not isinstance(node, dict):
            raise ValueError("node must be dict")
        nid = node.get("id")
        if not isinstance(nid, str) or not nid:
            raise ValueError("node id must be non-empty string")
        if nid in seen_ids:
            raise ValueError("duplicate node id")
        seen_ids.add(nid)
        i = node.get("i")
        j = node.get("j")
        if isinstance(i, bool) or isinstance(j, bool):
            raise ValueError("i,j must be ints not bool")
        if not isinstance(i, int) or not isinstance(j, int):
            raise ValueError("i,j must be ints")
        if not (0 <= i <= 4 and 0 <= j <= 4):
            raise ValueError("i,j out of range")
        coord = (i, j)
        if coord in seen_coords:
            raise ValueError("duplicate coordinate")
        seen_coords.add(coord)
    if len(seen_coords) != 25:
        raise ValueError("must have exactly 25 distinct coordinates")
    for i in range(5):
        for j in range(5):
            if (i, j) not in seen_coords:
                raise ValueError("missing coordinate")
    observations = state.get("observations")
    if not isinstance(observations, dict):
        raise ValueError("observations must be dict")
    if not set(observations.keys()).issubset(seen_ids):
        raise ValueError("observations keys must be subset of node ids")
    for nid, obs in observations.items():
        if not isinstance(obs, dict):
            raise ValueError("observation must be dict")
        status = obs.get("status")
        if status not in ("NUMERICAL_OK", "PRESCREEN_REJECT", "UNKNOWN"):
            raise ValueError("invalid status")
        r = obs.get("R")
        if status == "NUMERICAL_OK":
            if not isinstance(r, (int, float)) or isinstance(r, bool):
                raise ValueError("NUMERICAL_OK requires numeric R")
            if not math.isfinite(r) or r <= 0:
                raise ValueError("NUMERICAL_OK requires positive finite R")
        else:
            if r is not None:
                raise ValueError("non-NUMERICAL_OK must have R None")
    radius_interval = state.get("radius_interval")
    if not isinstance(radius_interval, list) or len(radius_interval) != 2:
        raise ValueError("radius_interval must be list of 2")
    low, high = radius_interval
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (low, high)):
        raise ValueError("radius_interval values must be numeric")
    if not (math.isfinite(low) and math.isfinite(high)):
        raise ValueError("radius_interval must be finite")
    if low >= high:
        raise ValueError("radius_interval low must be < high")
    radius_resolution = state.get("radius_resolution")
    if not isinstance(radius_resolution, (int, float)) or isinstance(radius_resolution, bool):
        raise ValueError("radius_resolution must be numeric")
    if not math.isfinite(radius_resolution) or radius_resolution <= 0:
        raise ValueError("radius_resolution must be positive finite")
    return state


def _classify(r: float, low: float, high: float) -> str:
    if r < low:
        return "BELOW"
    if r > high:
        return "ABOVE"
    return "IN"


def _bilinear(r00: float, r10: float, r01: float, r11: float, fx: float, fy: float) -> float:
    return (r00 * (1 - fx) * (1 - fy) +
            r10 * fx * (1 - fy) +
            r01 * (1 - fx) * fy +
            r11 * fx * fy)


def suggest(state: Any) -> Dict[str, Any]:
    state = _validate_state(state)
    nodes = state["nodes"]
    observations = state["observations"]
    radius_interval = state["radius_interval"]
    radius_resolution = state["radius_resolution"]
    low, high = radius_interval

    node_by_coord = {(n["i"], n["j"]): n for n in nodes}
    obs_by_coord = {(n["i"], n["j"]): observations[n["id"]] for n in nodes if n["id"] in observations}

    # Coarse seeds: even i, even j
    coarse_coords = [(i, j) for i in (0, 2, 4) for j in (0, 2, 4)]
    missing_coarse = [c for c in coarse_coords if c not in obs_by_coord]
    if missing_coarse:
        missing_coarse.sort()
        return {
            "stage": "COARSE_SEED",
            "next": [node_by_coord[c]["id"] for c in missing_coarse],
            "physical_equilibrium_certified": False,
            "continuous_region_certified": False,
            "observed_unknown_count": sum(1 for o in observations.values() if o["status"] == "UNKNOWN"),
        }

    # Centers: odd i, odd j
    center_coords = [(i, j) for i in (1, 3) for j in (1, 3)]
    missing_centers = [c for c in center_coords if c not in obs_by_coord]
    if missing_centers:
        missing_centers.sort()
        return {
            "stage": "CENTER",
            "next": [node_by_coord[c]["id"] for c in missing_centers],
            "physical_equilibrium_certified": False,
            "continuous_region_certified": False,
            "observed_unknown_count": sum(1 for o in observations.values() if o["status"] == "UNKNOWN"),
        }

    # Refine cells
    cells = [
        (0, 2, 0, 2),
        (0, 2, 2, 4),
        (2, 4, 0, 2),
        (2, 4, 2, 4),
    ]
    marked_cells = []
    for i_low, i_high, j_low, j_high in cells:
        corners = [
            (i_low, j_low),
            (i_low, j_high),
            (i_high, j_low),
            (i_high, j_high),
        ]
        center = ((i_low + i_high) // 2, (j_low + j_high) // 2)
        all_five = corners + [center]
        statuses = [obs_by_coord[c]["status"] for c in all_five]
        rs = [obs_by_coord[c]["R"] for c in all_five]
        reasons = []
        if any(s == "UNKNOWN" for s in statuses):
            reasons.append("UNKNOWN")
        if len(set(statuses)) > 1:
            reasons.append("status_variation")
        numeric_rs = [r for r, s in zip(rs, statuses) if s == "NUMERICAL_OK"]
        if numeric_rs:
            span = max(numeric_rs) - min(numeric_rs)
            if min(numeric_rs) <= low <= max(numeric_rs) or min(numeric_rs) <= high <= max(numeric_rs):
                reasons.append("radius_boundary_crossing")
            if all(s == "NUMERICAL_OK" for s in statuses):
                r00 = rs[0]
                r01 = rs[1]
                r10 = rs[2]
                r11 = rs[3]
                r_center = rs[4]
                bilinear_mean = _bilinear(r00, r10, r01, r11, 0.5, 0.5)
                if abs(r_center - bilinear_mean) > radius_resolution:
                    reasons.append("center_differs")
        if reasons:
            marked_cells.append((i_low, i_high, j_low, j_high, reasons))

    if marked_cells:
        missing = set()
        for i_low, i_high, j_low, j_high, _ in marked_cells:
            for i in range(i_low, i_high + 1):
                for j in range(j_low, j_high + 1):
                    if (i, j) not in obs_by_coord:
                        missing.add((i, j))
        missing_sorted = sorted(missing)
        if not missing_sorted:
            return {
                "stage": "DONE",
                "next": [],
                "physical_equilibrium_certified": False,
                "continuous_region_certified": False,
                "observed_unknown_count": sum(1 for o in observations.values() if o["status"] == "UNKNOWN"),
            }
        return {
            "stage": "REFINE",
            "next": [node_by_coord[c]["id"] for c in missing_sorted],
            "physical_equilibrium_certified": False,
            "continuous_region_certified": False,
            "observed_unknown_count": sum(1 for o in observations.values() if o["status"] == "UNKNOWN"),
            "cell_reasons": [
                {
                    "i_low": i_low,
                    "i_high": i_high,
                    "j_low": j_low,
                    "j_high": j_high,
                    "reasons": reasons,
                }
                for i_low, i_high, j_low, j_high, reasons in marked_cells
            ],
        }

    return {
        "stage": "DONE",
        "next": [],
        "physical_equilibrium_certified": False,
        "continuous_region_certified": False,
        "observed_unknown_count": sum(1 for o in observations.values() if o["status"] == "UNKNOWN"),
    }


def predict(state: Any, nodeid: str) -> Dict[str, Any]:
    state = _validate_state(state)
    if not isinstance(nodeid, str) or not nodeid:
        raise ValueError("nodeid must be non-empty string")
    nodes = state["nodes"]
    observations = state["observations"]
    radius_interval = state["radius_interval"]
    low, high = radius_interval

    node = next((n for n in nodes if n["id"] == nodeid), None)
    if node is None:
        raise ValueError("nodeid not found")
    if nodeid in observations:
        obs = observations[nodeid]
        if obs["status"] == "NUMERICAL_OK":
            r = obs["R"]
            return {
                "status": "NUMERICAL_OK",
                "R": r,
                "classification": _classify(r, low, high),
                "physical_equilibrium_certified": False,
            }
        if obs["status"] == "PRESCREEN_REJECT":
            return {
                "status": "PRESCREEN_REJECT",
                "R": None,
                "classification": None,
                "physical_equilibrium_certified": False,
            }
        return {
            "status": "UNKNOWN",
            "R": None,
            "classification": None,
            "physical_equilibrium_certified": False,
        }
    # nodeid absent: fall through to existing i/j interpolation
    i = node["i"]
    j = node["j"]
    # Determine enclosing coarse cell
    if i <= 2:
        i_low, i_high = 0, 2
    else:
        i_low, i_high = 2, 4
    if j <= 2:
        j_low, j_high = 0, 2
    else:
        j_low, j_high = 2, 4
    corners = [
        (i_low, j_low),
        (i_low, j_high),
        (i_high, j_low),
        (i_high, j_high),
    ]
    node_by_coord = {(n["i"], n["j"]): n for n in nodes}
    obs_by_coord = {(n["i"], n["j"]): observations[n["id"]] for n in nodes if n["id"] in observations}
    corner_obs = [obs_by_coord.get(c) for c in corners]
    if all(o is not None and o["status"] == "NUMERICAL_OK" for o in corner_obs):
        r00 = corner_obs[0]["R"]
        r01 = corner_obs[1]["R"]
        r10 = corner_obs[2]["R"]
        r11 = corner_obs[3]["R"]
        fx = (i - i_low) / 2.0
        fy = (j - j_low) / 2.0
        r_pred = _bilinear(r00, r10, r01, r11, fx, fy)
        return {
            "status": "PREDICTED_ONLY",
            "R": r_pred,
            "classification": _classify(r_pred, low, high),
            "physical_equilibrium_certified": False,
        }
    return {
        "status": "UNKNOWN",
        "R": None,
        "classification": None,
        "physical_equilibrium_certified": False,
    }


def main() -> None:
    if len(sys.argv) != 2:
        print(json.dumps({"error": "usage: feedback_select.py state.json"}))
        sys.exit(1)
    try:
        with open(sys.argv[1], "r") as f:
            state = json.load(f)
        result = suggest(state)
        print(json.dumps(result))
    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()