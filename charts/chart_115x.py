import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

# ── palette ──────────────────────────────────────────────────────────────
BG          = "#EFEFEF"   # Stripe Press warm gray
TEXT_DARK   = "#1a1a1a"
TEXT_MID    = "#555555"
TEXT_LIGHT  = "#888888"
CIRCLE_MAP  = "#c8c8c8"   # muted — the map is the lesser thing
CIRCLE_REAL = "#2d4a3e"   # deep green — real work, dominant

# ── figure ───────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(12, 7))
fig.patch.set_facecolor(BG)
ax.set_facecolor(BG)
ax.set_aspect("equal")
ax.axis("off")

# ── circles ──────────────────────────────────────────────────────────────
# Areas proportional to values (1 vs 115)
# r = sqrt(value / pi) * scale
scale   = 1.4
r_map   = np.sqrt(1   / np.pi) * scale
r_real  = np.sqrt(115 / np.pi) * scale

# Position: map left, real right, breathing room between
gap    = 0.35
x_map  = -r_real - r_map - gap
x_real = 0.0
y      = 0.0

circle_map  = plt.Circle((x_map,  y), r_map,  color=CIRCLE_MAP,  zorder=2)
circle_real = plt.Circle((x_real, y), r_real, color=CIRCLE_REAL, zorder=2)
ax.add_patch(circle_map)
ax.add_patch(circle_real)

# ── numbers inside circles ───────────────────────────────────────────────
ax.text(x_map, y, "1",
        ha="center", va="center",
        fontsize=18, fontweight="bold",
        color=TEXT_DARK, fontfamily="Georgia", zorder=3)

ax.text(x_real, y, "115",
        ha="center", va="center",
        fontsize=52, fontweight="bold",
        color="white", fontfamily="Georgia", zorder=3)

# ── labels below circles ─────────────────────────────────────────────────
label_y = -r_real - 0.22

ax.text(x_map, label_y, "process map\n(median paths)",
        ha="center", va="top",
        fontsize=9, color=TEXT_MID,
        fontfamily="Georgia", linespacing=1.6)

ax.text(x_real, label_y, "real work\n(median paths)",
        ha="center", va="top",
        fontsize=9, color=TEXT_MID,
        fontfamily="Georgia", linespacing=1.6)

# ── title block ──────────────────────────────────────────────────────────
title_x = x_map - r_map - 0.5
title_y_top = r_real * 0.6

ax.text(title_x, title_y_top,
        "Work is 115× more complex\nthan the plan to automate it",
        ha="right", va="top",
        fontsize=15, fontweight="bold",
        color=TEXT_DARK, fontfamily="Georgia",
        linespacing=1.5)

ax.text(title_x, title_y_top - 0.72,
        "Median cyclomatic complexity:\n8,457 process maps vs 599,113\nreal cases of work",
        ha="right", va="top",
        fontsize=8.5, color=TEXT_LIGHT,
        fontfamily="Georgia", linespacing=1.6)

# ── axes limits ───────────────────────────────────────────────────────────
pad = 0.6
ax.set_xlim(x_map - r_map - 3.2,  r_real + pad)
ax.set_ylim(-r_real - 1.1,         r_real + pad)

plt.tight_layout(pad=0.3)
plt.savefig("/Users/stephen/Projects/research-engine/output/115x_v1.png",
            dpi=200, bbox_inches="tight", facecolor=BG)
print("saved → output/115x_v1.png")
