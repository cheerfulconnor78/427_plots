#!/usr/bin/env python3
"""
IEEE / LaTeX-style publication strip-chart plots for DIR/spad_full_32x64
(full Calibre xRC PEX, 32x64 = 2 kb, 4:1 column mux, TT 25C 1.0V, 1 GHz).
Exports 300 DPI PNG and vector PDF into FINAL/spad_32x64/plots/.
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["DejaVu Serif", "Computer Modern Roman", "Times New Roman"],
    "mathtext.fontset": "cm",
    "font.size": 9.5,
    "axes.labelsize": 9.5,
    "axes.titlesize": 10.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.0,
    "legend.fontsize": 8.0,
    "axes.linewidth": 0.8,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "xtick.major.width": 0.7,
    "ytick.major.width": 0.7,
    "lines.linewidth": 1.35,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

C_BLK  = "#1F2328"
C_NAVY = "#1B3B6F"
C_RED  = "#9E2A2B"
C_GRN  = "#2D6A4F"
C_AMB  = "#B5651D"
C_PURP = "#5A3D7A"
C_SLAT = "#4A5568"

ROOT = "/afs/umich.edu/class/eecs427/f26/group2/FINAL"
OUT_PLT = os.path.join(ROOT, "spad_32x64/plots")
os.makedirs(OUT_PLT, exist_ok=True)
LIS = "/tmp/spad32x64_pex_tt/sim_tt.lis"

def parse_val(t):
    t = t.strip()
    mult = {"m":1e-3,"u":1e-6,"n":1e-9,"p":1e-12,"f":1e-15,"a":1e-18,"k":1e3,"g":1e9}
    if t and t[-1].lower() in mult and not t[-1].isdigit():
        if len(t) >= 2 and t[-2].lower() != "e":
            return float(t[:-1]) * mult[t[-1].lower()]
    return float(t)

def load_waves():
    blocks, cur, in_t = [], [], False
    for line in open(LIS):
        s = line.strip()
        if s.startswith("time "):
            in_t, cur = True, []
            continue
        if in_t:
            if s.startswith("y"):
                in_t = False
                blocks.append(np.array(cur))
                continue
            ps = s.split()
            if len(ps) >= 2:
                try:
                    cur.append([parse_val(x) for x in ps])
                except Exception:
                    pass
    t = blocks[0][:, 0] * 1e9
    return {
        "t": t,
        "clk": blocks[0][:, 1], "pce0": blocks[0][:, 2], "wl0": blocks[0][:, 3], "wl31": blocks[0][:, 4],
        "q0": blocks[1][:, 1], "q31": blocks[1][:, 2], "bl0": blocks[1][:, 3], "blb0": blocks[1][:, 4],
        "bl2": blocks[2][:, 1], "blb2": blocks[2][:, 2], "rbl0": blocks[2][:, 3], "rbl2": blocks[2][:, 4],
        "sae0": blocks[3][:, 1], "sae2": blocks[3][:, 2], "qs0": blocks[3][:, 3], "qs2": blocks[3][:, 4],
        "q15": blocks[4][:, 1],
    }

def style_strip(ax, ylabel, ylim=(-0.12, 1.15)):
    ax.set_ylim(*ylim)
    ax.set_yticks([0.0, 0.5, 1.0])
    ax.yaxis.set_major_formatter(ticker.FormatStrFormatter("%.1f"))
    ax.set_ylabel(ylabel, rotation=0, ha="right", va="center", labelpad=8)
    ax.grid(True, which="major", linestyle=":", linewidth=0.5, color="#CBD5E1")
    ax.spines["top"].set_linewidth(0.6)
    ax.spines["right"].set_linewidth(0.6)

def save_fig(fig, stem):
    fig.savefig(os.path.join(OUT_PLT, f"{stem}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_PLT, f"{stem}.pdf"))
    plt.close(fig)
    print(f"Saved {stem}.png and {stem}.pdf")

def main():
    w = load_waves()
    t = w["t"]

    # 1. Zoomed Single Read '0' on Worst-Case Slice 0 (bottom-left far corner -> 52um M4 -> 4:1 col-mux -> Q[15])
    m = (t >= 1.46) & (t <= 2.20)
    tr = (t[m] - 1.50) * 1e3
    strips = [
        (r"$\mathrm{CLK}$",           [(w["clk"][m],  C_BLK,  "-",  None)]),
        (r"$\mathrm{PCE}_{0}$",       [(w["pce0"][m], C_SLAT, "-",  None)]),
        (r"$\mathrm{WL}_{0}[0]$",     [(w["wl0"][m],  C_RED,  "-",  None)]),
        (r"$\mathrm{RBL}_{0}$",       [(w["rbl0"][m], C_AMB,  "-",  None)]),
        (r"$\mathrm{BL}/\overline{\mathrm{BL}}$",
         [(w["bl0"][m], C_NAVY, "-", r"$\mathrm{BL}_0$"),
          (w["blb0"][m], C_GRN, "--", r"$\overline{\mathrm{BL}}_0$")]),
        (r"$\mathrm{SAE}_{0}$",       [(w["sae0"][m], C_PURP, "-",  None)]),
        (r"$Q_{\mathrm{s0}}[15]$",    [(w["qs0"][m],  C_SLAT, "-",  None)]),
        (r"$Q_{\mathrm{mux}}[15]$",   [(w["q15"][m],  C_NAVY, "-",  None)]),
    ]
    fig, axes = plt.subplots(len(strips), 1, figsize=(7.2, 6.8), sharex=True,
                             gridspec_kw={"hspace": 0.14})
    fig.suptitle(r"$\mathrm{spad\_full\_32\times64}$ (Calibre xRC PEX, TT $25^\circ\mathrm{C}$, $1.0\,\mathrm{V}$) — Self-Timed Read '0' (Slice 0, Row 0 $\to$ 4:1 Mux)",
                 y=0.995)
    for ax, (lbl, curves) in zip(axes, strips):
        for yv, col, ls, leg in curves:
            ax.plot(tr, yv, color=col, ls=ls, label=leg)
        style_strip(ax, lbl)
        ax.axvline(0.0, color="#94A3B8", ls="--", lw=0.6)
        ax.axvline(410.0, color=C_RED, ls=":", lw=0.75)
        if any(c[3] for c in curves):
            ax.legend(loc="lower left", frameon=True, framealpha=0.92, edgecolor="#CBD5E1", handlelength=1.8)
    axes[0].text(404, 0.35, r"Half-cycle 1 GHz ($410\,\mathrm{ps}$)", color=C_RED, fontsize=7.5, ha="right")
    axes[-1].set_xlim(-35, 680)
    axes[-1].set_xlabel(r"Time relative to $\mathrm{CLK}$ rising edge $[\mathrm{ps}]$")
    save_fig(fig, "spad_full_32x64_read_zoom")

    # 2. Zoomed Single Write '0' (Slice 0, Row 0)
    mw = (t >= 0.46) & (t <= 1.25)
    tw = (t[mw] - 0.50) * 1e3
    wstrips = [
        (r"$\mathrm{CLK}$",       [(w["clk"][mw],  C_BLK,  "-", None)]),
        (r"$\mathrm{PCE}_{0}$",   [(w["pce0"][mw], C_SLAT, "-", None)]),
        (r"$\mathrm{WL}_{0}[0]$", [(w["wl0"][mw],  C_RED,  "-", None)]),
        (r"$\mathrm{BL}/\overline{\mathrm{BL}}$",
         [(w["bl0"][mw], C_NAVY, "-", r"$\mathrm{BL}_0$"),
          (w["blb0"][mw], C_GRN, "--", r"$\overline{\mathrm{BL}}_0$")]),
        (r"$Q_{\mathrm{cell}}$",  [(w["q0"][mw],   C_PURP, "-", None)]),
    ]
    fig, axes = plt.subplots(len(wstrips), 1, figsize=(7.2, 4.8), sharex=True,
                             gridspec_kw={"hspace": 0.14})
    fig.suptitle(r"$\mathrm{spad\_full\_32\times64}$ (Calibre xRC PEX, TT $25^\circ\mathrm{C}$, $1.0\,\mathrm{V}$) — Write '0' (Slice 0, Row 0, Col 15)",
                 y=0.995)
    for ax, (lbl, curves) in zip(axes, wstrips):
        for yv, col, ls, leg in curves:
            ax.plot(tw, yv, color=col, ls=ls, label=leg)
        style_strip(ax, lbl)
        ax.axvline(0.0, color="#94A3B8", ls="--", lw=0.6)
        if any(c[3] for c in curves):
            ax.legend(loc="lower right", frameon=True, framealpha=0.92, edgecolor="#CBD5E1", handlelength=1.8)
    axes[-1].set_xlim(-35, 740)
    axes[-1].set_xlabel(r"Time relative to $\mathrm{CLK}$ rising edge $[\mathrm{ps}]$")
    save_fig(fig, "spad_full_32x64_write_zoom")

if __name__ == "__main__":
    main()
