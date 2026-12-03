"""Render docs/latency-chart.png from the measured load-test numbers.

Source: load_test_results.json + REPORT.md Section 2. N=50 p50 is plotted
at 1.3 s, the midpoint of the measured 1.2-1.4 s range. Run:
python3 docs/build_latency_chart.py (from the repo root)
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent / "latency-chart.png"

N = [1, 10, 20, 50, 100]
P50_MS = [50, 291, 462, 1300, 2632]  # N=50 at the midpoint of 1.2-1.4 s

fig, ax = plt.subplots(figsize=(9.5, 3.6))
fig.patch.set_facecolor("white")
ax.set_facecolor("white")
ax.plot(N, P50_MS, marker="o", color="#2b5ea7", lw=2, markersize=6,
        label="Median turn (p50)")
ax.axhline(3000, color="#a02735", lw=1.5, ls="--",
           label="Challenge target (~3 s)")
for x, y in zip(N, P50_MS):
    ax.annotate(f"{y} ms" if y < 1000 else f"{y/1000:.1f} s",
                (x, y), textcoords="offset points", xytext=(0, 10),
                ha="center", fontsize=9, color="#1a1a2e")
ax.set_xscale("log")
ax.set_xticks(N)
ax.set_xticklabels(["1", "10", "20", "50", "100"])
ax.set_xlabel("Concurrent turns (N) — log scale", fontsize=10)
ax.set_ylabel("Median turn time (ms)", fontsize=10)
ax.set_title("Load test: median turn time vs concurrent turns "
             "(rule-based simulator)", fontsize=11, fontweight="bold",
             color="#1a1a2e")
ax.set_ylim(0, 5200)
ax.grid(axis="y", color="#d9e2f0", lw=0.7)
ax.legend(loc="upper left", fontsize=9, frameon=False)
for spine in ("top", "right"):
    ax.spines[spine].set_visible(False)
plt.tight_layout()
plt.savefig(OUT, dpi=170)
print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")
