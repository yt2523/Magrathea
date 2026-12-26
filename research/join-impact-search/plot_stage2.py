import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MPLCONFIGDIR = ROOT / "mplconfig"
MPLCONFIGDIR.mkdir(exist_ok=True)
import os
os.environ["MPLCONFIGDIR"] = str(MPLCONFIGDIR)

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib import cm

# Load data
data_path = ROOT / "search" / "benchmark-summary.json"
with open(data_path, "r") as f:
    data = json.load(f)

grid_rows = data["grid_rows"]
validation_rows = data["validation_rows"]
cost = data["cost"]

# Extract grid data
gases = sorted(list(set(r["gas"] for r in grid_rows)))
betas = sorted(list(set(r["beta"] for r in grid_rows)))
gas_percent = [g * 100 for g in gases]  # convert to percent

# Build R_reference matrix
R_ref = np.zeros((len(betas), len(gases)))
for r in grid_rows:
    i = betas.index(r["beta"])
    j = gases.index(r["gas"])
    R_ref[i, j] = r["R_reference"]

# Build R_adaptive matrix
R_adapt = np.zeros((len(betas), len(gases)))
for r in grid_rows:
    i = betas.index(r["beta"])
    j = gases.index(r["gas"])
    R_adapt[i, j] = r["R_adaptive"]

# Build adaptive_observed matrix
adapt_obs = np.zeros((len(betas), len(gases)), dtype=bool)
for r in grid_rows:
    i = betas.index(r["beta"])
    j = gases.index(r["gas"])
    adapt_obs[i, j] = r["adaptive_observed"]

# Identify common warm nodes
common_warm_ids = {"grid_g1_b0", "grid_g1_b4"}
common_warm_coords = []
for r in grid_rows:
    if r["id"] in common_warm_ids:
        i = betas.index(r["beta"])
        j = gases.index(r["gas"])
        common_warm_coords.append((j, i))

# Create figure
fig, axes = plt.subplots(2, 2, figsize=(12, 10))
fig.suptitle("Finite conditional grid search results", fontsize=14, fontweight="bold")

# Panel (a): Reference R heatmap
ax = axes[0, 0]
X, Y = np.meshgrid(gas_percent, betas)
pc = ax.pcolormesh(X, Y, R_ref, cmap="viridis", shading="auto")
cbar = fig.colorbar(pc, ax=ax)
cbar.set_label("Earth radii")
ax.set_xlabel("Target gas mass fraction (%)")
ax.set_ylabel("Beta")
ax.set_title("(a) Reference radius R_reference")
ax.set_xticks(gas_percent)
ax.set_yticks(betas)

# Contour 2.28 if in range
if R_ref.min() <= 2.28 <= R_ref.max():
    cs = ax.contour(X, Y, R_ref, levels=[2.28], colors="white", linestyles="-", linewidths=1.5)
    ax.clabel(cs, fmt={2.28: "2.28"}, inline=True, fontsize=8)
# Note about 2.49
if R_ref.min() <= 2.49 <= R_ref.max():
    cs2 = ax.contour(X, Y, R_ref, levels=[2.49], colors="red", linestyles="--", linewidths=1)
    ax.clabel(cs2, fmt={2.49: "2.49"}, inline=True, fontsize=8)
else:
    ax.text(0.02, 0.98, "2.49 contour outside tested slice", transform=ax.transAxes,
            ha="left", va="top", fontsize=8, color="red",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="none", alpha=0.8))

# Panel (b): Selected vs inferred lattice points
ax = axes[0, 1]
# Filled dark: native selected (adaptive_observed True), excluding common warm
selected_j = []
selected_i = []
for r in grid_rows:
    if r["adaptive_observed"] and r["id"] not in common_warm_ids:
        i = betas.index(r["beta"])
        j = gases.index(r["gas"])
        selected_j.append(gas_percent[j])
        selected_i.append(betas[i])
ax.scatter(selected_j, selected_i, c="darkblue", marker="o", s=60, label="Native selected", zorder=3)

# Star orange: common warm
for idx, (j, i) in enumerate(common_warm_coords):
    ax.scatter(gas_percent[j], betas[i], c="orange", marker="*", s=200,
               label="Common warm" if idx == 0 else "", zorder=4)

# Open gray: inferred (not selected)
inferred_j = []
inferred_i = []
for r in grid_rows:
    if not r["adaptive_observed"]:
        i = betas.index(r["beta"])
        j = gases.index(r["gas"])
        inferred_j.append(gas_percent[j])
        inferred_i.append(betas[i])
ax.scatter(inferred_j, inferred_i, facecolors="none", edgecolors="gray", marker="o", s=60, label="Inferred", zorder=2)

# 2.28 contour from reference (dashed)
if R_ref.min() <= 2.28 <= R_ref.max():
    ax.contour(X, Y, R_ref, levels=[2.28], colors="black", linestyles="--", linewidths=1, alpha=0.7)

ax.set_xlabel("Target gas mass fraction (%)")
ax.set_ylabel("Beta")
ax.set_title("(b) Selected vs inferred lattice points\nDashed line: reference interpolation guide")
ax.legend(loc="upper right", fontsize=8)
ax.set_xticks(gas_percent)
ax.set_yticks(betas)
ax.set_xlim(gas_percent[0] - 0.025 * (gas_percent[-1] - gas_percent[0]),
            gas_percent[-1] + 0.025 * (gas_percent[-1] - gas_percent[0]))
ax.set_ylim(betas[0] - 0.06 * (betas[-1] - betas[0]),
            betas[-1] + 0.06 * (betas[-1] - betas[0]))

# Panel (c): Heldout absolute radius prediction errors
ax = axes[1, 0]
val_ids = [r["id"] for r in validation_rows]
adapt_errs = [abs(r["adaptive_error"]) for r in validation_rows]
ref_errs = [abs(r["reference_error"]) for r in validation_rows]

x_pos = np.arange(len(val_ids))
width = 0.35
bars1 = ax.bar(x_pos - width/2, adapt_errs, width, label="Adaptive", color="darkblue")
bars2 = ax.bar(x_pos + width/2, ref_errs, width, label="Reference", color="gray")
ax.axhline(y=0.001, color="red", linestyle="--", linewidth=1, label="0.001 target")
ax.set_xticks(x_pos)
ax.set_xticklabels(val_ids, fontsize=8)
ax.set_ylabel("Earth radii")
ax.set_xlabel("Validation case")
ax.set_title("(c) Heldout absolute radius prediction errors")
ax.legend(fontsize=8)

# Panel (d): True native attempt counts
ax = axes[1, 1]
categories = ["Adaptive", "Reference"]
attempts = [cost["adaptive"]["native_attempts"], cost["reference"]["native_attempts"]]
bars = ax.bar(categories, attempts, color=["darkblue", "gray"], width=0.5)
max_count = max(attempts)
ax.set_ylim(0, max_count * 1.25)
for bar, val in zip(bars, attempts):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max_count * 0.02, str(val),
            ha="center", va="bottom", fontsize=10, fontweight="bold")
ax.text(0.5, 0.96, "Common warm nodes: 2", transform=ax.transAxes, ha="center", fontsize=9)
validation_attempts = cost["validation_shared_separate"]["native_attempts"]
ax.text(0.5, 0.89, f"Validation separately: {validation_attempts}", transform=ax.transAxes, ha="center", fontsize=9)
ax.set_ylabel("Native attempt count")
ax.set_title("(d) True native attempt counts")

# Footnote
fig.text(0.5, 0.02, "M=8.04 Earth; Fe=0.2991; prescribed shallow T-P / parameterized deep heat; EOS join unresolved; zero phase pre-rejections; NOT posterior/full phase certificate",
         ha="center", fontsize=8, style="italic")

plt.tight_layout(rect=[0, 0.04, 1, 0.96])

# Save outputs
png_path = ROOT / "stage2-search.png"
pdf_path = ROOT / "stage2-search.pdf"

if png_path.exists() or pdf_path.exists():
    print("Error: Output files already exist. Refusing to overwrite.", file=sys.stderr)
    sys.exit(1)

plt.savefig(png_path, dpi=180, bbox_inches="tight")
plt.savefig(pdf_path, bbox_inches="tight")
plt.close()