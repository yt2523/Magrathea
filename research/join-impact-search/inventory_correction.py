import json
import re
import sys
import math

def correct_inventory(cfg, actual_global_gas_fraction, generation=1):
    # Validate inputs
    if not isinstance(cfg, dict):
        raise ValueError("cfg must be a dictionary")
    if 'id' not in cfg or not re.match(r'^[A-Za-z0-9_-]+$', cfg['id']):
        raise ValueError("cfg['id'] must match [A-Za-z0-9_-]+")
    if not isinstance(generation, int) or isinstance(generation, bool) or generation not in (1, 2):
        raise ValueError("generation must be integer 1 or 2")
    
    # Validate Fe
    if 'Fe' not in cfg or not isinstance(cfg['Fe'], (int, float)) or not math.isfinite(cfg['Fe']):
        raise ValueError("Fe must be finite number")
    Fe = cfg['Fe']
    if not (0 < Fe < 1):
        raise ValueError("Fe must be between 0 and 1 exclusive")
    
    # Validate actual_global_gas_fraction
    if not isinstance(actual_global_gas_fraction, (int, float)) or not math.isfinite(actual_global_gas_fraction):
        raise ValueError("actual_global_gas_fraction must be finite number")
    if not (0 <= actual_global_gas_fraction <= 1 - Fe):
        raise ValueError("actual_global_gas_fraction must be between 0 and 1-Fe")
    
    # Validate target_gas_fraction
    if 'target_gas_fraction' not in cfg or not isinstance(cfg['target_gas_fraction'], (int, float)) or not math.isfinite(cfg['target_gas_fraction']):
        raise ValueError("target_gas_fraction must be finite number")
    target = cfg['target_gas_fraction']
    if not (0 <= target <= 1 - Fe):
        raise ValueError("target_gas_fraction must be between 0 and 1-Fe")
    
    # Validate Zout and Zin
    if 'Zout' not in cfg or 'Zin' not in cfg:
        raise ValueError("cfg must contain Zout and Zin")
    Zout = cfg['Zout']
    Zin = cfg['Zin']
    if not isinstance(Zout, (int, float)) or not isinstance(Zin, (int, float)):
        raise ValueError("Zout and Zin must be numbers")
    if not math.isfinite(Zout) or not math.isfinite(Zin):
        raise ValueError("Zout and Zin must be finite")
    if not (0 <= Zout <= Zin <= 1):
        raise ValueError("Must have 0 <= Zout <= Zin <= 1")
    
    # Calculate correction
    error = actual_global_gas_fraction - target
    delta_Z = error / (1 - Fe)
    new_Zout = Zout + delta_Z
    new_Zin = Zin + delta_Z
    
    # Validate new values
    if not (0 <= new_Zout <= new_Zin <= 1):
        raise ValueError("Correction would violate 0 <= Zout <= Zin <= 1")
    
    # Create new config
    new_cfg = cfg.copy()
    new_cfg['Zout'] = new_Zout
    new_cfg['Zin'] = new_Zin
    new_cfg['id'] = cfg['id'] + '_budget' + str(generation)
    new_cfg['inventory_correction'] = {
        'parent_id': cfg['id'],
        'actual_gas_fraction': actual_global_gas_fraction,
        'target_gas_fraction': target,
        'delta_Z': delta_Z,
        'generation': generation
    }
    
    return new_cfg

if __name__ == '__main__':
    if len(sys.argv) < 3 or len(sys.argv) > 4:
        print("Usage: python inventory_correction.py <config.json> <actual_gas_fraction> [generation]", file=sys.stderr)
        sys.exit(1)
    
    try:
        with open(sys.argv[1], 'r') as f:
            cfg = json.load(f)
        actual = float(sys.argv[2])
        generation = int(sys.argv[3]) if len(sys.argv) == 4 else 1
        result = correct_inventory(cfg, actual, generation)
        print(json.dumps(result))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
