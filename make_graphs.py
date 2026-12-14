import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

out = "graphs"
os.makedirs(out, exist_ok=True)
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

policies = ["FCFS", "EDF", "LST", "RFDS", "risk", "nofair", "nofeas"]
met      = [25, 26, 27, 34, 33, 32, 30]
rate_a   = [0.36, 0.36, 0.36, 0.54, 0.57, 0.46, 0.46]
rate_b   = [0.47, 0.50, 0.53, 0.59, 0.53, 0.59, 0.53]
jain     = [0.982, 0.973, 0.963, 0.997, 0.999, 0.985, 0.995]
seeds    = [6, 7, 8, 9, 10]
per_seed = {"FCFS": [5, 6, 7, 3, 4], "EDF": [5, 6, 8, 4, 3], "LST": [5, 6, 9, 4, 3],
            "RFDS": [7, 6, 10, 5, 6], "risk": [6, 6, 8, 6, 7],
            "nofair": [7, 6, 8, 5, 6], "nofeas": [6, 7, 9, 5, 3]}
colors = {"FCFS": "#9e9e9e", "EDF": "#7fa7d9", "LST": "#5b8bc7", "RFDS": "#2e9e5b",
          "risk": "#e0a030", "nofair": "#d9685b", "nofeas": "#b04a8a"}

# 1. Experiment 1: baseline vs EDF
fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
x = np.arange(2); w = 0.35
base = [62.9, 84.8]; edf = [85.2, 23.4]
ax[0].bar(x - w/2, base, w, label="Baseline (arrival order)", color="#9e9e9e")
ax[0].bar(x + w/2, edf, w, label="EDF", color="#2e9e5b")
for i, d in enumerate([200, 45]):
    ax[0].hlines(d, i - 0.45, i + 0.45, colors="red", linestyles="--")
    ax[0].text(i, d + 4, f"deadline {d}s", color="red", ha="center", fontsize=9)
for xs, vals in ((x - w/2, base), (x + w/2, edf)):
    for xi, v in zip(xs, vals):
        ax[0].text(xi, v + 3, f"{v:.0f}s", ha="center", fontsize=9)
ax[0].set_xticks(x); ax[0].set_xticklabels(["Tenant A\n(60 s jobs)", "Tenant B\n(20 s jobs)"])
ax[0].set_ylabel("Mean completion time (s)"); ax[0].set_ylim(0, 225); ax[0].set_xlim(-0.6, 1.6)
ax[0].set_title("Completion time vs deadline"); ax[0].legend(loc="center right", fontsize=9)
bars = ax[1].bar(["Baseline", "EDF"], [15, 30], color=["#9e9e9e", "#2e9e5b"], width=0.5)
for b, v in zip(bars, [15, 30]):
    ax[1].text(b.get_x() + b.get_width()/2, v + 0.6, f"{v}/30", ha="center", fontweight="bold")
ax[1].set_ylim(0, 35); ax[1].set_ylabel("Deadlines met (5 runs x 6 jobs)")
ax[1].set_title("Deadlines met on the real cluster")
fig.suptitle("Experiment 1: Baseline vs EDF (kind cluster, 3 workers)", fontweight="bold")
fig.tight_layout(); fig.savefig(f"{out}/1_exp1_baseline_vs_edf.png", dpi=150); plt.close(fig)

# 2. Deadlines met per policy
fig, ax = plt.subplots(figsize=(8, 4.5))
bars = ax.bar(policies, met, color=[colors[p] for p in policies])
for b, v in zip(bars, met):
    ax.text(b.get_x() + b.get_width()/2, v + 0.5, f"{v}/60", ha="center", fontsize=10)
ax.set_ylim(0, 40); ax.set_ylabel("Deadlines met (60 jobs, 5 seeds)")
ax.set_title("Deadlines met per policy", fontweight="bold")
fig.tight_layout(); fig.savefig(f"{out}/2_deadlines_met.png", dpi=150); plt.close(fig)

# 3. Per-seed
fig, ax = plt.subplots(figsize=(10, 4.6))
main = ["FCFS", "EDF", "LST", "RFDS"]; w = 0.2; x = np.arange(len(seeds))
for i, p in enumerate(main):
    ax.bar(x + (i - 1.5) * w, per_seed[p], w, label=p, color=colors[p])
ax.set_xticks(x); ax.set_xticklabels([f"seed {s}" for s in seeds])
ax.set_ylabel("Deadlines met (out of 12)"); ax.set_ylim(0, 12)
ax.set_title("Per-seed results: FCFS vs EDF vs LST vs RFDS", fontweight="bold")
ax.legend(ncol=4, loc="upper left", fontsize=9)
fig.tight_layout(); fig.savefig(f"{out}/3_per_seed.png", dpi=150); plt.close(fig)

# 4. Per-tenant met rate
fig, ax = plt.subplots(figsize=(9, 4.6))
x = np.arange(len(policies)); w = 0.38
ax.bar(x - w/2, rate_a, w, label="Tenant A", color="#5b8bc7")
ax.bar(x + w/2, rate_b, w, label="Tenant B", color="#e0a030")
for xi, a, b in zip(x, rate_a, rate_b):
    ax.text(xi - w/2, a + 0.01, f"{a:.2f}", ha="center", fontsize=8)
    ax.text(xi + w/2, b + 0.01, f"{b:.2f}", ha="center", fontsize=8)
ax.set_xticks(x); ax.set_xticklabels(policies); ax.set_ylim(0, 0.75)
ax.set_ylabel("Deadline-met rate"); ax.legend(loc="upper left")
ax.set_title("Per-tenant deadline-met rate", fontweight="bold")
fig.tight_layout(); fig.savefig(f"{out}/4_tenant_rates.png", dpi=150); plt.close(fig)

# 5. Jain's index
fig, ax = plt.subplots(figsize=(8, 4.5))
bars = ax.bar(policies, jain, color=[colors[p] for p in policies])
for b, v in zip(bars, jain):
    ax.text(b.get_x() + b.get_width()/2, v + 0.0008, f"{v:.3f}", ha="center", fontsize=9)
ax.set_ylim(0.95, 1.005); ax.set_ylabel("Jain's fairness index")
ax.set_title("Jain's index over per-tenant met rate (y-axis starts at 0.95)", fontweight="bold", fontsize=11)
fig.tight_layout(); fig.savefig(f"{out}/5_jain_fairness.png", dpi=150); plt.close(fig)

# 6. Ablation
abl = ["RFDS", "risk", "nofair", "nofeas"]
fig, ax = plt.subplots(figsize=(7.5, 4.5))
vals = [met[policies.index(p)] for p in abl]
bars = ax.bar(abl, vals, color=[colors[p] for p in abl])
for b, v in zip(bars, vals):
    d = v - 34
    ax.text(b.get_x() + b.get_width()/2, v + 0.4, f"{v}" + ("" if d == 0 else f" ({d:+d})"), ha="center")
ax.set_ylim(0, 40); ax.set_ylabel("Deadlines met (out of 60)")
ax.set_title("Ablation: effect of removing each component", fontweight="bold")
fig.tight_layout(); fig.savefig(f"{out}/6_ablation.png", dpi=150); plt.close(fig)

# 7. Trade-off scatter
fig, ax = plt.subplots(figsize=(7.5, 4.8))
for p, m, j in zip(policies, met, jain):
    ax.scatter(m, j, s=110, color=colors[p], zorder=3)
    ax.annotate(p, (m, j), textcoords="offset points", xytext=(7, 5), fontsize=10)
ax.set_xlabel("Deadlines met (out of 60)"); ax.set_ylabel("Jain's fairness index")
ax.set_title("Deadline satisfaction vs fairness", fontweight="bold"); ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig(f"{out}/7_tradeoff.png", dpi=150); plt.close(fig)
print(sorted(os.listdir(out)))
