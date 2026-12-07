#!/usr/bin/env python3
"""
Generates three clean, minimal, IEEE-style PNG + PDF plots for the Digital CIM:
  1. plot_cim_snm_combined.{png,pdf}
  2. plot_cim_mc_write_combined.{png,pdf}
  3. plot_cim_timing_breakdown.{png,pdf}
"""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

DATA_DIR = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_clean/latex/plots/data")
OUT_DIR  = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_4tile/latex/plots")
OUT_DIR.mkdir(parents=True, exist_ok=True)

C = {
    "blk":  "#1F2328",
    "navy": "#1B3B6F",
    "red":  "#9E2A2B",
    "grn":  "#2D6A4F",
    "amb":  "#B5651D",
    "teal": "#0E7490",
    "purp": "#6D28D9",
    "gray": "#64748B",
    "grid": "#CBD5E1",
}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#475569",
    "axes.linewidth": 0.9,
    "grid.color": C["grid"],
    "grid.linestyle": ":",
    "grid.linewidth": 0.8,
})


def load_table(path):
    with open(path) as f:
        hdr = f.readline().strip().split()
    arr = np.loadtxt(path, skiprows=1)
    if arr.ndim == 1:
        arr = arr[None, :]
    return {h: arr[:, i] for i, h in enumerate(hdr)}


# ---------------------------------------------------------------------------
# 1. Clean Side-by-Side SNM Butterfly Plot
# ---------------------------------------------------------------------------
def make_snm_combined():
    d = load_table(DATA_DIR / "cim_snm_vtc_tt.dat")
    vin, hold, read, write = d["vin"], d["hold"], d["read"], d["write"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 4.7), dpi=300)
    fig.patch.set_facecolor("white")

    # (a) Compute SNM vs Read SNM
    ax1.plot(vin, hold, color=C["navy"], lw=2.0, label="CIM Compute")
    ax1.plot(hold, vin, color=C["navy"], lw=2.0)
    ax1.plot(vin, read, color=C["red"], lw=1.7, ls="--", label="SRAM Read")
    ax1.plot(read, vin, color=C["red"], lw=1.7, ls="--")

    ax1.add_patch(mpatches.Rectangle((0.5536, 0.0258), 0.3332, 0.3332,
                                     facecolor=C["navy"], alpha=0.14, edgecolor=C["navy"], lw=1.2))
    ax1.add_patch(mpatches.Rectangle((0.7664, 0.2072), 0.1407, 0.1407,
                                     facecolor=C["red"], alpha=0.22, edgecolor=C["red"], lw=1.2))
    ax1.text(0.720, 0.115, "333 mV", color=C["navy"], fontsize=9.5, fontweight="bold", ha="center", va="center")
    ax1.text(0.837, 0.278, "141 mV", color=C["red"], fontsize=7.2, fontweight="bold", ha="center", va="center")

    ax1.set_xlim(0, 1.0); ax1.set_ylim(0, 1.0)
    ax1.set_aspect("equal", adjustable="box")
    ax1.set_xticks(np.linspace(0, 1, 6)); ax1.set_yticks(np.linspace(0, 1, 6))
    ax1.set_xlabel(r"$V(\mathrm{QB})$ [V]", fontsize=10.5)
    ax1.set_ylabel(r"$V(\mathrm{Q})$ [V]", fontsize=10.5)
    ax1.set_title("(a) Compute SNM", fontsize=11, fontweight="bold", pad=28, color=C["blk"])
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, fontsize=8.8, frameon=True, edgecolor=C["grid"])
    ax1.grid(True)

    # (b) Write Margin
    ax2.plot(vin, write, color=C["grn"], lw=2.0, label="Write-0")
    ax2.plot(read, vin, color=C["grn"], lw=2.0, ls="--", label="Read-1")
    ax2.add_patch(mpatches.Rectangle((0.6510, 0.0020), 0.3077, 0.3077,
                                     facecolor=C["grn"], alpha=0.18, edgecolor=C["grn"], lw=1.2))
    ax2.text(0.805, 0.156, "308 mV", color=C["grn"], fontsize=9.5, fontweight="bold", ha="center", va="center")

    ax2.set_xlim(0, 1.0); ax2.set_ylim(0, 1.0)
    ax2.set_aspect("equal", adjustable="box")
    ax2.set_xticks(np.linspace(0, 1, 6)); ax2.set_yticks(np.linspace(0, 1, 6))
    ax2.set_xlabel(r"$V(\mathrm{QB})$ [V]", fontsize=10.5)
    ax2.set_ylabel(r"$V(\mathrm{Q})$ [V]", fontsize=10.5)
    ax2.set_title("(b) Write Margin", fontsize=11, fontweight="bold", pad=28, color=C["blk"])
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, fontsize=8.8, frameon=True, edgecolor=C["grid"])
    ax2.grid(True)

    plt.tight_layout(w_pad=2.5)
    for ext in ("png", "pdf"):
        out = OUT_DIR / f"plot_cim_snm_combined.{ext}"
        fig.savefig(out, dpi=300, bbox_inches="tight")
        print("Wrote", out)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 2. Clean Combined Monte Carlo Write-0 & Write-1 Histogram
# ---------------------------------------------------------------------------
def make_mc_combined():
    w0 = load_table(DATA_DIR / "cim_mc_write0.dat")
    w1 = load_table(DATA_DIR / "cim_mc_write1.dat")

    fig, ax = plt.subplots(figsize=(8.0, 4.2), dpi=300)
    fig.patch.set_facecolor("white")

    bw0 = np.median(np.diff(w0["bin_c"])) * 0.85
    bw1 = np.median(np.diff(w1["bin_c"])) * 0.85

    ax.bar(w0["bin_c"], w0["count"], width=bw0, color=C["navy"], alpha=0.72, edgecolor=C["navy"], lw=1.0,
           label=r"Write-0 ($\mu=17.4\,\mathrm{ps},\ \sigma=1.2\,\mathrm{ps}$)")
    ax.bar(w1["bin_c"], w1["count"], width=bw1, color=C["grn"], alpha=0.68, edgecolor=C["grn"], lw=1.0,
           label=r"Write-1 ($\mu=23.8\,\mathrm{ps},\ \sigma=2.0\,\mathrm{ps}$)")

    ax.axvline(17.43, color=C["navy"], ls="--", lw=1.5)
    ax.axvline(23.77, color=C["grn"],  ls="--", lw=1.5)
    ax.text(17.15, 97, "17.4 ps", color=C["navy"], fontsize=9, fontweight="bold", ha="right", va="top")
    ax.text(23.50, 97, "23.8 ps", color=C["grn"],  fontsize=9, fontweight="bold", ha="right", va="top")

    ax.set_xlim(12, 32)
    ax.set_ylim(0, 105)
    ax.set_xticks(range(12, 33, 2))
    ax.set_xlabel(r"Write Delay $t_{\mathrm{WL}\to Q}$ [ps]", fontsize=10.5)
    ax.set_ylabel("Count (N = 200)", fontsize=10.5)
    ax.set_title("Monte Carlo Bitcell Write Delay", fontsize=11.5, fontweight="bold", pad=10, color=C["blk"])
    ax.legend(loc="upper right", fontsize=9, frameon=True, edgecolor=C["grid"], facecolor="white")
    ax.grid(True, axis="both")

    plt.tight_layout()
    for ext in ("png", "pdf"):
        out = OUT_DIR / f"plot_cim_mc_write_combined.{ext}"
        fig.savefig(out, dpi=300, bbox_inches="tight")
        print("Wrote", out)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 3. Clean CIM Timing Breakdown Plot
# ---------------------------------------------------------------------------
def make_timing_breakdown():
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.4, 6.2), dpi=300,
                                   gridspec_kw={"height_ratios": [0.95, 1.50]})
    fig.patch.set_facecolor("white")

    # Soft, warm, human-friendly cohesive palette
    P_GRAY  = "#94A3B8"
    P_STEEL = "#5B8FB9"
    P_NAVY  = "#2E5A88"
    P_OCHRE = "#DF9A57"
    P_PERI  = "#8E87C4"
    P_CORAL = "#CF746E"
    P_SAGE  = "#66A586"

    # (a) 1.0 GHz (1000 ps) Cycle Budget
    stages = [
        ("Skew",       5.0,  P_GRAY),
        ("Input Reg", 110.0, P_STEEL),
        ("CIM Array", 667.0, P_NAVY),
        ("Out Logic",  49.0, P_OCHRE),
        ("Setup",      13.0, P_PERI),
        ("Unc.",       80.0, P_CORAL),
        ("Slack",      76.0, P_SAGE),
    ]

    left = 0.0
    for lbl, val, col in stages:
        ax1.barh(0, val, left=left, height=0.50, color=col, alpha=0.92, edgecolor="white", lw=1.4)
        cx = left + val / 2.0
        if val >= 200:
            ax1.text(cx, 0, f"{lbl}  ({val:.0f} ps)", color="white", fontsize=9.5, fontweight="bold", ha="center", va="center")
        elif val >= 70:
            ax1.text(cx, 0, f"{lbl}\n{val:.0f} ps", color="white", fontsize=7.8, fontweight="bold", ha="center", va="center")
        elif val >= 45:
            ax1.text(cx, 0, f"{val:.0f}", color="white", fontsize=8.2, fontweight="bold", ha="center", va="center")
            ax1.annotate(f"{lbl} ({val:.0f} ps)", xy=(cx, 0.26), xytext=(cx - 42, 0.44),
                         fontsize=8.2, fontweight="bold", color="#B87333", ha="center",
                         arrowprops=dict(arrowstyle="-", color="#B87333", lw=0.9))
        else:
            if lbl == "Skew":
                ax1.annotate(f"Skew ({val:.0f} ps)", xy=(cx, -0.26), xytext=(42, -0.44),
                             fontsize=8.0, fontweight="bold", color="#64748B", ha="center", va="top",
                             arrowprops=dict(arrowstyle="-", color="#64748B", lw=0.9))
            else:
                ax1.annotate(f"Setup ({val:.0f} ps)", xy=(cx, 0.26), xytext=(cx + 50, 0.44),
                             fontsize=8.0, fontweight="bold", color="#6B63A8", ha="center", va="bottom",
                             arrowprops=dict(arrowstyle="-", color="#6B63A8", lw=0.9))
        left += val

    ax1.set_xlim(0, 1005)
    ax1.set_ylim(-0.60, 0.60)
    ax1.set_yticks([])
    ax1.set_xticks(range(0, 1050, 100))
    ax1.set_xlabel("Time [ps]", fontsize=10)
    ax1.set_title("(a) 1.0 GHz Cycle Budget", fontsize=11, fontweight="bold", color=C["blk"], pad=8)
    ax1.grid(True, axis="x")
    for s in ("left", "right", "top"):
        ax1.spines[s].set_visible(False)

    # (b) Post-PEX Stage Delays
    items = [
        ("Bitcell Write-0",  17.4,  P_SAGE),
        ("Bitcell Write-1",  23.8,  P_SAGE),
        ("Output Reg t_cq", 145.7,  P_STEEL),
        ("Bit 0 (2×2 MUL)", 315.4,  "#4D7EA8"),
        ("Bit 2 (CSA)",     437.5,  "#42719C"),
        ("Bit 3 (CSA)",     553.9,  "#376591"),
        ("Bit 4 (CPA)",     618.6,  P_NAVY),
        ("Bit 5 (CPA)",     652.4,  P_OCHRE),
        ("Worst Case",      680.7,  P_CORAL),
    ]

    labels = [x[0] for x in items]
    vals   = [x[1] for x in items]
    cols   = [x[2] for x in items]
    y_pos  = np.arange(len(items))

    bars = ax2.barh(y_pos, vals, height=0.62, color=cols, alpha=0.92, edgecolor="white", lw=0.8)
    for bar, v in zip(bars, vals):
        ax2.text(v + 10, bar.get_y() + bar.get_height() / 2.0, f"{v:.1f} ps",
                 va="center", ha="left", fontsize=8.8, fontweight="bold", color=C["blk"])

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels, fontsize=9.2)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 780)
    ax2.set_xticks(range(0, 800, 100))
    ax2.set_xlabel("Post-PEX Delay [ps]", fontsize=10)
    ax2.set_title("(b) Post-PEX Stage Delays", fontsize=11, fontweight="bold", color=C["blk"], pad=8)
    ax2.grid(True, axis="x")

    plt.tight_layout(h_pad=1.8)
    for ext in ("png", "pdf"):
        out = OUT_DIR / f"plot_cim_timing_breakdown.{ext}"
        fig.savefig(out, dpi=300, bbox_inches="tight")
        print("Wrote", out)
    plt.close(fig)


if __name__ == "__main__":
    make_snm_combined()
    make_mc_combined()
    make_timing_breakdown()
