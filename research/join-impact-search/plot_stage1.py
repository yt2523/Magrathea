import os
from pathlib import Path

ROOT = Path(__file__).parent
MPLCONFIGDIR = ROOT / "mplconfig"
os.makedirs(MPLCONFIGDIR, exist_ok=True)
os.environ["MPLCONFIGDIR"] = str(MPLCONFIGDIR)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import json

# Load data
with open(ROOT / "composition-impact-summary.json", "r") as f:
    impact_data = json.load(f)['rows']

with open(ROOT / "join-components-check.json", "r") as f:
    components_data = json.load(f)

# Extract data
join_pressures = [row["join_GPa"] for row in impact_data]
scenarios = impact_data[0]["scenarios"]
models = list(scenarios.keys())
colors = {"uniform": "#1f77b4", "mild": "#ff7f0e", "strong": "#2ca02c"}

# Panel a: raw R vs join pressure
R_uniform = [row["scenarios"]["uniform"]["R"] for row in impact_data]
R_mild = [row["scenarios"]["mild"]["R"] for row in impact_data]
R_strong = [row["scenarios"]["strong"]["R"] for row in impact_data]

# Panel b: corrected gradient signal percent change vs 1 GPa
mild_change = [row["corrected_mild_signal_change"] for row in impact_data]
strong_change = [row["corrected_strong_signal_change"] for row in impact_data]
row_1gpa = next(row for row in impact_data if abs(row["join_GPa"] - 1.0) < 1e-9)
mild_signal_1gpa = row_1gpa["corrected_mild_signal"]
strong_signal_1gpa = row_1gpa["corrected_strong_signal"]
mild_pct = [100 * c / mild_signal_1gpa for c in mild_change]
strong_pct = [100 * c / strong_signal_1gpa for c in strong_change]

# Panel c: equivalent gas adjustment in percentage points of planet mass
gas_uniform = [100 * row["scenarios"]["uniform"]["gas_adjustment_to_hold_same_radius_local_linear"] for row in impact_data]
gas_mild = [100 * row["scenarios"]["mild"]["gas_adjustment_to_hold_same_radius_local_linear"] for row in impact_data]
gas_strong = [100 * row["scenarios"]["strong"]["gas_adjustment_to_hold_same_radius_local_linear"] for row in impact_data]

# Panel d: specific volume contribution stacked bar for rows ending with j1p0
j1p0_rows = [q for q in components_data["local_queries"] if q["id"].endswith("j1p0")]
water_fracs = [100 * q["water_fraction_of_specific_volume_difference"] for q in j1p0_rows]
hhe_fracs = [100 * q["HHe_fraction_of_specific_volume_difference"] for q in j1p0_rows]
bar_labels = [q["id"] for q in j1p0_rows]

# Create figure
fig, axes = plt.subplots(2, 2, figsize=(12, 10))
fig.suptitle("M8.04 Fe.2991", fontsize=12, fontweight="bold")

# Panel a
ax = axes[0, 0]
ax.plot(join_pressures, R_uniform, 'o-', color=colors["uniform"], label="uniform", markersize=4, linewidth=1.5)
ax.plot(join_pressures, R_mild, 's-', color=colors["mild"], label="mild", markersize=4, linewidth=1.5)
ax.plot(join_pressures, R_strong, '^-', color=colors["strong"], label="strong", markersize=4, linewidth=1.5)
ax.set_xlabel("Prescribed connection pressure (GPa)", fontsize=10)
ax.set_ylabel(r"Radius (R$_\oplus$)", fontsize=10)
ax.set_title("(a) Raw radius vs. join pressure", fontsize=10)
ax.legend(fontsize=9)
ax.grid(True, alpha=0.3)
ax.tick_params(labelsize=9)

# Panel b
ax = axes[0, 1]
ax.plot(join_pressures, mild_pct, 's-', color=colors["mild"], label="mild", markersize=4, linewidth=1.5)
ax.plot(join_pressures, strong_pct, '^-', color=colors["strong"], label="strong", markersize=4, linewidth=1.5)
ax.axhline(y=0, color='gray', linestyle='--', linewidth=0.8)
ax.set_xlabel("Prescribed connection pressure (GPa)", fontsize=10)
ax.set_ylabel("Signal change vs 1 GPa (%)", fontsize=10)
ax.set_title("(b) Corrected gradient signal change", fontsize=10)
ax.legend(fontsize=9)
ax.grid(True, alpha=0.3)
ax.tick_params(labelsize=9)

# Panel c
ax = axes[1, 0]
ax.plot(join_pressures, gas_uniform, 'o-', color=colors["uniform"], label="uniform", markersize=4, linewidth=1.5)
ax.plot(join_pressures, gas_mild, 's-', color=colors["mild"], label="mild", markersize=4, linewidth=1.5)
ax.plot(join_pressures, gas_strong, '^-', color=colors["strong"], label="strong", markersize=4, linewidth=1.5)
ax.set_xlabel("Prescribed connection pressure (GPa)", fontsize=10)
ax.set_ylabel("Gas adjustment (percentage points of planet mass)", fontsize=10)
ax.set_title("(c) M8.04 Fe.2991", fontsize=10)
ax.legend(fontsize=9)
ax.grid(True, alpha=0.3)
ax.tick_params(labelsize=9)

# Panel d
ax = axes[1, 1]
x_pos = np.arange(len(bar_labels))
width = 0.6
p1 = ax.bar(x_pos, water_fracs, width, label="Water", color="#4dbeee", edgecolor="black", linewidth=0.5)
p2 = ax.bar(x_pos, hhe_fracs, width, bottom=water_fracs, label="H/He", color="#d62728", edgecolor="black", linewidth=0.5)
ax.set_xticks(x_pos)
ax.set_xticklabels(bar_labels, fontsize=9, rotation=0)
ax.set_ylabel("Contribution to specific volume difference (%)", fontsize=10)
ax.set_title("(d) Specific volume difference at 1 GPa join", fontsize=10)
ax.legend(fontsize=9)
ax.grid(True, alpha=0.3, axis='y')
ax.tick_params(labelsize=9)

# Add footnote
fig.text(0.5, 0.01, 
         "Test outer TP; EOS join unresolved; inventory correction linearized; not posterior/full phase certificate",
         ha='center', fontsize=8, style='italic')

plt.tight_layout(rect=[0, 0.03, 1, 0.95])

# Save outputs
png_path = ROOT / "stage1-impact.png"
pdf_path = ROOT / "stage1-impact.pdf"

if png_path.exists() or pdf_path.exists():
    raise FileExistsError("Output files already exist. Refusing to overwrite.")

fig.savefig(png_path, dpi=180, bbox_inches='tight')
fig.savefig(pdf_path, bbox_inches='tight')
plt.close(fig)
