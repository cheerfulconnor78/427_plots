#!/usr/bin/env python3
"""
IEEE / LaTeX-style publication strip-chart plots for DIR/spad_full_64x32
(full Calibre xRC PEX, 64x32 = 2 kb, 2:1 column mux, posedge full-cycle self-timed 1 GHz,
TT 25C 1.0V).
Exports 300 DPI PNG and vector PDF into FINAL/spad_64x32/plots/:
  1) spad_full_64x32_pex_waveforms.{png,pdf}  - Full 6-cycle 1 GHz sequence
  2) spad_full_64x32_read_zoom.{png,pdf}      - Zoomed self-timed posedge Read '0' (Slice 0, Row 0)
  3) spad_full_64x32_write_zoom.{png,pdf}     - Zoomed self-timed posedge Write '0' (Slice 0, Row 0)
"""
import json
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
    "legend.fontsize": 7.8,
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
C_TEAL = "#0E7490"

ROOT = "/afs/umich.edu/class/eecs427/f26/group2/FINAL"
OUT_PLT = os.path.join(ROOT, "spad_64x32/plots")
os.makedirs(OUT_PLT, exist_ok=True)
LIS = "/tmp/spad64x32_pex_tt/sim_tt.lis"
METRICS_JSON = os.path.join(ROOT, "spad_64x32/results/spad_full_64x32_pex_metrics.json")

def parse_val(t):
    t = t.strip()
    mult = {"m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15, "a": 1e-18, "k": 1e3, "g": 1e9}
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
        "clk": blocks[0][:, 1], "act": blocks[0][:, 2], "pce0": blocks[0][:, 3], "wl0": blocks[0][:, 4],
        "wl63": blocks[1][:, 1], "q0": blocks[1][:, 2], "q63": blocks[1][:, 3], "bl0": blocks[1][:, 4],
        "blb0": blocks[2][:, 1], "bl1": blocks[2][:, 2], "blb1": blocks[2][:, 3], "rbl0": blocks[2][:, 4],
        "rbl1": blocks[3][:, 1], "sae0": blocks[3][:, 2], "sae1": blocks[3][:, 3], "qs0": blocks[3][:, 4],
        "qs1": blocks[4][:, 1], "q15": blocks[4][:, 2], "pce1": blocks[4][:, 3],
    }

def style_strip(ax, ylabel, ylim=(-0.12, 1.16)):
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
    met = json.load(open(METRICS_JSON)).get("tt", {}) if os.path.exists(METRICS_JSON) else {}

    # 1. Full 6-cycle 1 GHz posedge sequence
    mf = (t >= 0.35) & (t <= 6.55)
    tf = t[mf]
    fstrips = [
        (r"$\mathrm{CLK}$",           [(w["clk"][mf],  C_BLK,  "-",  None)]),
        (r"$\mathrm{ACT}$",           [(w["act"][mf],  C_TEAL, "-",  r"$\mathrm{act\_core}$")]),
        (r"$\mathrm{PCE}$",           [(w["pce0"][mf], C_SLAT, "-",  r"$\mathrm{PCE}_0$"),
                                       (w["pce1"][mf], C_AMB,  "--", r"$\mathrm{PCE}_1$")]),
        (r"$\mathrm{WL}$",            [(w["wl0"][mf],  C_RED,  "-",  r"$\mathrm{WL}_0[0]$"),
                                       (w["wl63"][mf], C_NAVY, "--", r"$\mathrm{WL}_1[63]$")]),
        (r"$\mathrm{RBL}$",           [(w["rbl0"][mf], C_AMB,  "-",  r"$\mathrm{RBL}_0$"),
                                       (w["rbl1"][mf], C_GRN,  "--", r"$\mathrm{RBL}_1$")]),
        (r"$\mathrm{SAE}$",           [(w["sae0"][mf], C_PURP, "-",  r"$\mathrm{SAE}_0$"),
                                       (w["sae1"][mf], C_TEAL, "--", r"$\mathrm{SAE}_1$")]),
        (r"$Q_{\mathrm{cell}}$",      [(w["q0"][mf],   C_RED,  "-",  r"$Q_{\mathrm{s0,r0}}$"),
                                       (w["q63"][mf],  C_GRN,  "--", r"$Q_{\mathrm{s1,r63}}$")]),
        (r"$Q_{\mathrm{mux}}[15]$",   [(w["q15"][mf],  C_NAVY, "-",  None)]),
    ]
    fig, axes = plt.subplots(len(fstrips), 1, figsize=(8.2, 7.2), sharex=True,
                             gridspec_kw={"hspace": 0.14})
    fig.suptitle(r"$\mathrm{spad\_full\_64\times32}$ (Calibre xRC PEX, TT $25^\circ\mathrm{C}$, $1.0\,\mathrm{V}$) — Full 6-Cycle 1 GHz Posedge Self-Timed Operation",
                 y=0.995)
    cyc_labels = [(1.0, "W0 (S0,R0)"), (2.0, "R0 (S0,R0)"), (3.0, "W1 (S1,R63)"),
                  (4.0, "R1 (S1,R63)"), (5.0, "R0 (S0,R0)"), (6.0, "R1 (S1,R63)")]
    for ax, (lbl, curves) in zip(axes, fstrips):
        for yv, col, ls, leg in curves:
            ax.plot(tf, yv, color=col, ls=ls, label=leg)
        style_strip(ax, lbl)
        for ce in [0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5]:
            ax.axvline(ce, color="#94A3B8", ls="--", lw=0.55)
        if any(c[3] for c in curves):
            ax.legend(loc="center right", ncol=2, frameon=True, framealpha=0.92, edgecolor="#CBD5E1", handlelength=1.6)
    for cx, clbl in cyc_labels:
        axes[0].text(cx, 1.24, clbl, ha="center", va="bottom", fontsize=7.6, color=C_NAVY, fontweight="bold")
    axes[-1].set_xlim(0.35, 6.55)
    axes[-1].set_xlabel(r"Time $[\mathrm{ns}]$")
    fig.subplots_adjust(top=0.92)
    save_fig(fig, "spad_full_64x32_pex_waveforms")

    # 2. Zoomed Single Self-Timed Posedge Read '0' (Cycle 2, posedge at 1.50 ns)
    m = (t >= 1.46) & (t <= 2.55)
    tr = (t[m] - 1.50) * 1e3
    strips = [
        (r"$\mathrm{CLK}$",           [(w["clk"][m],  C_BLK,  "-",  None)]),
        (r"$\mathrm{ACT}$",           [(w["act"][m],  C_TEAL, "-",  None)]),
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
    fig, axes = plt.subplots(len(strips), 1, figsize=(7.4, 7.6), sharex=True,
                             gridspec_kw={"hspace": 0.14})
    fig.suptitle(r"$\mathrm{spad\_full\_64\times32}$ (Calibre xRC PEX, TT $25^\circ\mathrm{C}$, $1.0\,\mathrm{V}$) — Posedge Self-Timed Read '0' (Slice 0, Row 0 $\to$ 2:1 Mux)",
                 y=0.995)
    t_rd = met.get("t_clk_q_r0")
    t_pre = met.get("t_pre0_done_r")
    for ax, (lbl, curves) in zip(axes, strips):
        for yv, col, ls, leg in curves:
            ax.plot(tr, yv, color=col, ls=ls, label=leg)
        style_strip(ax, lbl)
        ax.axvline(0.0, color="#94A3B8", ls="--", lw=0.6)
        ax.axvline(1000.0, color=C_GRN, ls=":", lw=0.9)
        if t_rd:
            ax.axvline(t_rd * 1e12, color=C_NAVY, ls="-.", lw=0.65, alpha=0.8)
        if any(c[3] for c in curves):
            ax.legend(loc="lower left", frameon=True, framealpha=0.92, edgecolor="#CBD5E1", handlelength=1.8)
    axes[0].text(992, 0.55, r"Next $\mathrm{posedge\ CLK}$ ($1000\,\mathrm{ps}$)", color=C_GRN, fontsize=7.6, ha="right")
    if t_rd:
        axes[-1].text(t_rd * 1e12 + 12, 0.55, rf"$t_{{\mathrm{{clk}}\to Q}} = {t_rd*1e12:.1f}\,\mathrm{{ps}}$",
                      color=C_NAVY, fontsize=7.6, ha="left")
    if t_pre:
        axes[5].axvline(t_pre * 1e12, color=C_GRN, ls="-.", lw=0.65, alpha=0.8)
        axes[5].text(t_pre * 1e12 - 12, 0.22, rf"Precharge 95%: ${t_pre*1e12:.0f}\,\mathrm{{ps}}$",
                     color=C_GRN, fontsize=7.4, ha="right")
    axes[-1].set_xlim(-35, 1035)
    axes[-1].set_xlabel(r"Time relative to $\mathrm{CLK}$ rising edge $[\mathrm{ps}]$")
    save_fig(fig, "spad_full_64x32_read_zoom")

    # 3. Zoomed Single Self-Timed Posedge Write '0' (Cycle 1, posedge at 0.50 ns)
    mw = (t >= 0.46) & (t <= 1.55)
    tw = (t[mw] - 0.50) * 1e3
    wstrips = [
        (r"$\mathrm{CLK}$",       [(w["clk"][mw],  C_BLK,  "-", None)]),
        (r"$\mathrm{ACT}$",       [(w["act"][mw],  C_TEAL, "-", None)]),
        (r"$\mathrm{PCE}_{0}$",   [(w["pce0"][mw], C_SLAT, "-", None)]),
        (r"$\mathrm{WL}_{0}[0]$", [(w["wl0"][mw],  C_RED,  "-", None)]),
        (r"$\mathrm{RBL}_{0}$",   [(w["rbl0"][mw], C_AMB,  "-", None)]),
        (r"$\mathrm{BL}/\overline{\mathrm{BL}}$",
         [(w["bl0"][mw], C_NAVY, "-", r"$\mathrm{BL}_0$"),
          (w["blb0"][mw], C_GRN, "--", r"$\overline{\mathrm{BL}}_0$")]),
        (r"$Q_{\mathrm{cell}}$",  [(w["q0"][mw],   C_PURP, "-", None)]),
    ]
    fig, axes = plt.subplots(len(wstrips), 1, figsize=(7.4, 6.2), sharex=True,
                             gridspec_kw={"hspace": 0.14})
    fig.suptitle(r"$\mathrm{spad\_full\_64\times32}$ (Calibre xRC PEX, TT $25^\circ\mathrm{C}$, $1.0\,\mathrm{V}$) — Posedge Self-Timed Write '0' (Slice 0, Row 0, Col 15)",
                 y=0.995)
    t_wr = met.get("t_wr0")
    t_pre_w = met.get("t_pre0_done_w")
    for ax, (lbl, curves) in zip(axes, wstrips):
        for yv, col, ls, leg in curves:
            ax.plot(tw, yv, color=col, ls=ls, label=leg)
        style_strip(ax, lbl)
        ax.axvline(0.0, color="#94A3B8", ls="--", lw=0.6)
        ax.axvline(1000.0, color=C_GRN, ls=":", lw=0.9)
        if t_wr:
            ax.axvline(t_wr * 1e12, color=C_PURP, ls="-.", lw=0.65, alpha=0.8)
        if any(c[3] for c in curves):
            ax.legend(loc="lower left", frameon=True, framealpha=0.92, edgecolor="#CBD5E1", handlelength=1.8)
    axes[0].text(992, 0.55, r"Next $\mathrm{posedge\ CLK}$ ($1000\,\mathrm{ps}$)", color=C_GRN, fontsize=7.6, ha="right")
    if t_wr:
        axes[-1].text(t_wr * 1e12 + 12, 0.55, rf"$t_{{\mathrm{{wr}}}} = {t_wr*1e12:.1f}\,\mathrm{{ps}}$",
                      color=C_PURP, fontsize=7.6, ha="left")
    if t_pre_w:
        axes[5].axvline(t_pre_w * 1e12, color=C_GRN, ls="-.", lw=0.65, alpha=0.8)
        axes[5].text(t_pre_w * 1e12 - 14, 0.22, rf"Precharge 95%: ${t_pre_w*1e12:.0f}\,\mathrm{{ps}}$",
                     color=C_GRN, fontsize=7.4, ha="right")
    axes[-1].set_xlim(-35, 1035)
    axes[-1].set_xlabel(r"Time relative to $\mathrm{CLK}$ rising edge $[\mathrm{ps}]$")
    save_fig(fig, "spad_full_64x32_write_zoom")

if __name__ == "__main__":
    main()
