#!/usr/bin/env python3
"""
IEEE / LaTeX-style publication waveform & SNM plots (clean strip-charts, Computer Modern serif,
muted palette, zero clutter, exported as both 300 DPI PNG and vector PDF).
"""
import csv
import json
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

# IEEE / LaTeX publication styling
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

# Muted IEEE palette
C_BLK  = "#1F2328"
C_NAVY = "#1B3B6F"
C_RED  = "#9E2A2B"
C_GRN  = "#2D6A4F"
C_AMB  = "#B5651D"
C_PURP = "#5A3D7A"
C_SLAT = "#4A5568"

ROOT = "/afs/umich.edu/class/eecs427/f26/group2/FINAL"
OUT_PLT = os.path.join(ROOT, "sram_thin_char/plots")
OUT_RES = os.path.join(ROOT, "sram_thin_char/results")
LIS = "/tmp/spad32_pex_tt/sim_tt.lis"

def parse_val(t):
    t = t.strip()
    mult = {"m":1e-3,"u":1e-6,"n":1e-9,"p":1e-12,"f":1e-15,"a":1e-18,"k":1e3,"g":1e9}
    if t and t[-1].lower() in mult and not t[-1].isdigit():
        if len(t) >= 2 and t[-2].lower() != "e":
            return float(t[:-1]) * mult[t[-1].lower()]
    return float(t)

def load_pex_waves():
    tables, cur, in_t = [], [], False
    for line in open(LIS):
        s = line.strip()
        if s.startswith("time "):
            in_t, cur = True, []
            continue
        if in_t:
            if s.startswith("y"):
                in_t = False
                tables.append(np.array(cur))
                continue
            parts = s.split()
            if len(parts) == 5:
                try:
                    cur.append([parse_val(p) for p in parts])
                except Exception:
                    pass
    t = tables[0][:, 0] * 1e9
    return {
        "t": t,
        "clk": tables[0][:, 1], "pce": tables[0][:, 2],
        "wl0": tables[0][:, 3], "wl31": tables[0][:, 4],
        "q0": tables[1][:, 1],  "q31": tables[1][:, 2],
        "bl": tables[1][:, 3],  "blb": tables[1][:, 4],
        "rbl": tables[2][:, 1], "sae": tables[2][:, 2],
        "qout": tables[2][:, 3], "vvss": tables[2][:, 4],
    }

def style_strip(ax, ylabel, ylim=(-0.08, 1.12), yticks=(0.0, 0.5, 1.0)):
    ax.set_ylim(*ylim)
    ax.set_yticks(yticks)
    ax.set_ylabel(ylabel, rotation=0, ha="right", va="center", labelpad=8)
    ax.grid(True, which="major", linestyle=":", linewidth=0.5, color="#B0B8C1", alpha=0.8)
    ax.spines["top"].set_color("#888888")
    ax.spines["right"].set_color("#888888")

def plot_strip_operation(t_ps, tracks, title, out_base, xlim, vlines=()):
    """tracks: list of (ylabel, [(y_arr, color, ls, label_or_None), ...])"""
    n = len(tracks)
    fig, axes = plt.subplots(n, 1, figsize=(6.8, 0.88 * n + 0.55), sharex=True,
                             gridspec_kw={"hspace": 0.14})
    axes[0].set_title(title, pad=10, fontsize=10.5)
    for ax, (ylab, curves) in zip(axes, tracks):
        for y, col, ls, lbl in curves:
            ax.plot(t_ps, y, color=col, linestyle=ls, label=lbl)
        style_strip(ax, ylab)
        for xv, vcol in vlines:
            ax.axvline(xv, color=vcol, linestyle="--", linewidth=0.75, alpha=0.65)
        if any(lbl for _, _, _, lbl in curves):
            ax.legend(loc="lower left", ncol=2, frameon=True, framealpha=0.95,
                      edgecolor="#CCCCCC", borderpad=0.25, handlelength=1.8)
    axes[-1].set_xlim(*xlim)
    axes[-1].set_xlabel(r"Time relative to $\mathrm{clk\_in}$ rising edge (ps)")
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT_PLT, f"{out_base}.{ext}"))
    plt.close(fig)

def parse_dc_print(lis_path):
    xs, ys = [], []
    in_tbl = False
    for line in open(lis_path):
        s = line.strip()
        if s.startswith("x"):
            in_tbl = True; continue
        if in_tbl:
            if s.startswith("y"): break
            parts = s.split()
            if len(parts) >= 2:
                try:
                    xs.append(parse_val(parts[0]))
                    ys.append(parse_val(parts[1]))
                except Exception:
                    pass
    return np.array(xs), np.array(ys)

def plot_snm_pub():
    # Read cached TT VTC sweeps from /tmp/snm_thin_tt
    vin, vh = parse_dc_print("/tmp/snm_thin_tt/hold.lis")
    _,   vr = parse_dc_print("/tmp/snm_thin_tt/read.lis")
    _,   vw = parse_dc_print("/tmp/snm_thin_tt/write.lis")
    _,   vs = parse_dc_print("/tmp/snm_thin_tt/sleep.lis")

    # Compute exact inscribed squares for TT
    def sym_box(x, y):
        c = np.where(np.diff(np.sign(y - x)))[0][0]
        vt = x[c]
        best, box = 0.0, (0, 0, 0)
        for x0 in np.linspace(vt, 0.99, 400):
            y0 = float(np.interp(x0, x, y))
            if np.interp(y0, x, y) < x0: continue
            lo, hi = 0.0, min(1.0 - x0, 1.0 - y0)
            for _ in range(25):
                m = 0.5*(lo+hi)
                if x0+m <= float(np.interp(y0+m, x, y)): lo = m
                else: hi = m
            if lo > best: best, box = lo, (x0, y0, lo)
        return best, box

    _, b_rd = sym_box(vin, vr)

    # WNM box
    u1, v1 = (vin - vw)/np.sqrt(2), (vin + vw)/np.sqrt(2)
    u2, v2 = (vr - vin)/np.sqrt(2), (vr + vin)/np.sqrt(2)
    o2 = np.argsort(u2)
    ug = np.linspace(max(u1[0], u2[o2][0]), 0.65/np.sqrt(2), 600)
    v1g, v2g = np.interp(ug, u1, v1), np.interp(ug, u2[o2], v2[o2])
    gap = (v2g - v1g)/np.sqrt(2)
    idx = int(np.argmin(gap))
    wnm = float(gap[idx])
    x0w = (ug[idx] + v1g[idx])/np.sqrt(2)
    y0w = (v1g[idx] - ug[idx])/np.sqrt(2)

    # Load PVT table
    rows = list(csv.DictReader(open(os.path.join(OUT_RES, "snm_pvt_6t_sram_thin.csv"))))

    fig, axes = plt.subplots(1, 3, figsize=(10.6, 3.3), gridspec_kw={"wspace": 0.28})

    # (a) Hold / Read / Sleep Butterfly
    ax = axes[0]
    ax.plot(vin, vh, color=C_NAVY, ls="-",  label=r"Hold (333 mV)")
    ax.plot(vh, vin, color=C_NAVY, ls="-")
    ax.plot(vin, vs, color=C_GRN,  ls="--", label=r"Sleep 0.35 V (247 mV)")
    ax.plot(vs, vin, color=C_GRN,  ls="--")
    ax.plot(vin, vr, color=C_RED,  ls="-",  label=r"Read (141 mV)")
    ax.plot(vr, vin, color=C_RED,  ls="-")
    ax.add_patch(plt.Rectangle((b_rd[0], b_rd[1]), b_rd[2], b_rd[2],
                               fill=True, fc=C_RED, alpha=0.14, ec=C_RED, lw=0.9))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal")
    ax.set_xlabel(r"$V_{QB}$ (V)"); ax.set_ylabel(r"$V_{Q}$ (V)")
    ax.set_title("(a) Hold, Read & Sleep SNM")
    ax.grid(True, ls=":", lw=0.5, color="#B0B8C1")
    ax.legend(loc="lower left", frameon=True, framealpha=0.95, edgecolor="#CCCCCC", fontsize=7.5)

    # (b) Write Noise Margin
    ax = axes[1]
    ax.plot(vin, vw, color=C_PURP, ls="-", label=r"Write-0 ($BL=0$)")
    ax.plot(vr, vin, color=C_NAVY, ls="-", label=r"Read-1 ($BLB=V_{DD}$)")
    ax.add_patch(plt.Rectangle((x0w, y0w), wnm, wnm,
                               fill=True, fc=C_PURP, alpha=0.14, ec=C_PURP, lw=0.9,
                               label=f"WNM ({wnm*1e3:.0f} mV)"))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal")
    ax.set_xlabel(r"$V_{QB}$ (V)"); ax.set_ylabel(r"$V_{Q}$ (V)")
    ax.set_title("(b) Write Noise Margin")
    ax.grid(True, ls=":", lw=0.5, color="#B0B8C1")
    ax.legend(loc="lower left", frameon=True, framealpha=0.95, edgecolor="#CCCCCC", fontsize=7.5)

    # (c) PVT Summary
    ax = axes[2]
    x = np.arange(len(rows))
    bw = 0.20
    ax.bar(x - 1.5*bw, [float(r["hold_snm_mV"]) for r in rows],  bw, color=C_NAVY, label="Hold")
    ax.bar(x - 0.5*bw, [float(r["write_nm_mV"]) for r in rows],  bw, color=C_PURP, label="Write")
    ax.bar(x + 0.5*bw, [float(r["sleep_snm_mV"]) for r in rows], bw, color=C_GRN,  label="Sleep")
    ax.bar(x + 1.5*bw, [float(r["read_snm_mV"]) for r in rows],  bw, color=C_RED,  label="Read")
    ax.set_xticks(x)
    ax.set_xticklabels([r["corner"] for r in rows])
    ax.set_ylim(0, 410)
    ax.set_xlabel("Process Corner")
    ax.set_ylabel("Noise Margin (mV)")
    ax.set_title("(c) PVT Corner Comparison")
    ax.grid(True, axis="y", ls=":", lw=0.5, color="#B0B8C1")
    ax.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.92, edgecolor="#CCCCCC", fontsize=7.2)

    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT_PLT, f"snm_butterfly_6t_sram_thin.{ext}"))
    plt.close(fig)

def plot_mc_and_scaling_pub():
    # Monte Carlo write delay
    mc = json.load(open(os.path.join(OUT_RES, "mc_write_delay_6t_sram_thin.json")))
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.0), gridspec_kw={"wspace": 0.25})
    for ax, (pol, title, col) in zip(axes, [("write0", r"(a) Write '0' ($Q: 1 \rightarrow 0$)", C_NAVY),
                                            ("write1", r"(b) Write '1' ($Q: 0 \rightarrow 1$)", C_RED)]):
        d = mc[pol]
        vals = np.array(d["values_ps"])
        ax.hist(vals, bins=20, color=col, alpha=0.78, edgecolor="#1F2328", linewidth=0.55)
        ax.axvline(d["mean_ps"], color=C_BLK, ls="--", lw=1.1, label=rf"$\mu = {d['mean_ps']:.1f}\,$ps")
        ax.axvline(d["mean_ps"] + 3*d["std_ps"], color=C_AMB, ls=":", lw=1.3,
                   label=rf"$\mu+3\sigma = {d['mean_ps']+3*d['std_ps']:.1f}\,$ps")
        ax.set_title(title)
        ax.set_xlabel(r"$\mathrm{WL}$-to-$Q$ write delay (ps)")
        ax.set_ylabel("Samples (out of 200)")
        ax.grid(True, axis="y", ls=":", lw=0.5, color="#B0B8C1")
        ax.legend(loc="upper right", frameon=True, framealpha=0.94, edgecolor="#CCCCCC", fontsize=7.5)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT_PLT, f"mc_write_delay_6t_sram_thin.{ext}"))
    plt.close(fig)

    # Height scaling limit test
    rows = json.load(open(os.path.join(OUT_RES, "height_scaling_limit_test.json")))
    tt = [r for r in rows if r["corner"] == "TT"]
    ss = [r for r in rows if r["corner"] == "SS"]
    ns = [r["n_rows"] for r in tt]
    x = np.arange(len(ns))

    fig, axes = plt.subplots(1, 3, figsize=(10.8, 3.3), gridspec_kw={"wspace": 0.28})
    # (a) TT Read / Write / Precharge delays
    ax = axes[0]
    ax.plot(x, [r["t_rd_tot_ps"] for r in tt],  "o-",  color=C_NAVY, ms=4.5, label="Read (Row $N-1$)")
    ax.plot(x, [r["t_wr_tot_ps"] for r in tt],  "s--", color=C_RED,  ms=4.5, label="Write-0 (Row 0)")
    ax.plot(x, [r["t_prech_95_ps"] for r in tt],"^:",  color=C_GRN,  ms=4.8, label="Precharge (95%)")
    ax.axhline(500, color=C_SLAT, ls="-.", lw=0.9, label="500 ps (1 GHz)")
    ax.set_xticks(x); ax.set_xticklabels(ns); ax.set_yscale("log")
    ax.set_xlabel("Array height (rows)"); ax.set_ylabel("Delay (ps)")
    ax.set_title(r"(a) Component Delays (TT, 1.0 V)")
    ax.grid(True, which="both", ls=":", lw=0.45, color="#B0B8C1")
    ax.legend(loc="upper left", frameon=True, framealpha=0.94, edgecolor="#CCCCCC", fontsize=7.3)

    # (b) Bitline differential at SAE
    ax = axes[1]
    ax.plot(x, [r["dv_bl_mV"] for r in tt], "o-",  color=C_NAVY, ms=4.5, label=r"TT ($25\,^\circ$C, 1.0 V)")
    ax.plot(x, [r["dv_bl_mV"] for r in ss], "s--", color=C_RED,  ms=4.5, label=r"SS ($125\,^\circ$C, 0.9 V)")
    ax.axhline(125, color=C_SLAT, ls=":", lw=0.9, label=r"Ideal $V_{DD}/(2K)$")
    ax.set_xticks(x); ax.set_xticklabels(ns); ax.set_ylim(0, 630)
    ax.set_xlabel("Array height (rows)"); ax.set_ylabel(r"$\Delta V_{BL}$ at SAE (mV)")
    ax.set_title(r"(b) Self-Timed RBL Tracking ($K=4$)")
    ax.grid(True, ls=":", lw=0.5, color="#B0B8C1")
    ax.legend(loc="upper right", frameon=True, framealpha=0.94, edgecolor="#CCCCCC", fontsize=7.5)

    # (c) Max operating frequency f_max
    ax = axes[2]
    ax.plot(x, [r["fmax_MHz"] for r in tt], "o-",  color=C_NAVY, ms=4.5, label=r"TT ($25\,^\circ$C, 1.0 V)")
    ax.plot(x, [r["fmax_MHz"] for r in ss], "s--", color=C_RED,  ms=4.5, label=r"SS ($125\,^\circ$C, 0.9 V)")
    ax.axhline(1000, color=C_GRN, ls="-.", lw=0.9, label="1 GHz target")
    ax.set_xticks(x); ax.set_xticklabels(ns); ax.set_ylim(0, 1550)
    ax.set_xlabel("Array height (rows)"); ax.set_ylabel(r"$f_{\max}$ (MHz)")
    ax.set_title(r"(c) Maximum Frequency Scaling")
    ax.grid(True, ls=":", lw=0.5, color="#B0B8C1")
    ax.legend(loc="upper right", frameon=True, framealpha=0.94, edgecolor="#CCCCCC", fontsize=7.5)

    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT_PLT, f"height_scaling_limit_test.{ext}"))
    plt.close(fig)

def main():
    w = load_pex_waves()
    t = w["t"]

    # 1. Single Self-Timed READ '1' (Row 31, Col 15: t = 3.45 .. 4.25 ns)
    m_rd = (t >= 3.45) & (t <= 4.25)
    tr = (t[m_rd] - 3.50) * 1e3
    rd_tracks = [
        (r"$\mathrm{clk\_in}$",     [(w["clk"][m_rd],  C_BLK,  "-",  None)]),
        (r"$\mathrm{pce}$",         [(w["pce"][m_rd],  C_SLAT, "-",  None)]),
        (r"$\mathrm{wl}[31]$",      [(w["wl31"][m_rd], C_NAVY, "-",  None)]),
        (r"$\mathrm{BL/BLB}$",      [(w["bl"][m_rd],   C_NAVY, "-",  r"$\mathrm{BL}[15]$"),
                                     (w["blb"][m_rd],  C_RED,  "--", r"$\mathrm{BLB}[15]$")]),
        (r"$\mathrm{RBL}$",         [(w["rbl"][m_rd],  C_GRN,  "-",  None)]),
        (r"$\mathrm{SAE}$",         [(w["sae"][m_rd],  C_AMB,  "-",  None)]),
        (r"$Q_{\mathrm{cell}}$",    [(w["q31"][m_rd],  C_PURP, "-",  None)]),
        (r"$Q_{\mathrm{out}}[15]$", [(w["qout"][m_rd], C_BLK,  "-",  None)]),
    ]
    plot_strip_operation(
        tr, rd_tracks,
        r"Post-Layout PEX Read '1' — Row 31, Col 15 (TT, $25\,^\circ\mathrm{C}$, $V_{DD}=1.0\,$V)",
        "spad_full_32_read_zoom",
        xlim=(-40, 720),
        vlines=[(399.1, C_AMB), (538.8, C_BLK)],
    )

    # 2. Single WRITE '0' (Row 0, Col 15: t = 0.45 .. 1.35 ns)
    m_wr = (t >= 0.45) & (t <= 1.35)
    tw = (t[m_wr] - 0.50) * 1e3
    wr_tracks = [
        (r"$\mathrm{clk\_in}$",  [(w["clk"][m_wr], C_BLK,  "-",  None)]),
        (r"$\mathrm{pce}$",      [(w["pce"][m_wr], C_SLAT, "-",  None)]),
        (r"$\mathrm{wl}[0]$",    [(w["wl0"][m_wr], C_NAVY, "-",  None)]),
        (r"$\mathrm{BL/BLB}$",   [(w["bl"][m_wr],  C_NAVY, "-",  r"$\mathrm{BL}[15]$"),
                                  (w["blb"][m_wr], C_RED,  "--", r"$\mathrm{BLB}[15]$")]),
        (r"$\mathrm{RBL}$",      [(w["rbl"][m_wr], C_GRN,  "-",  None)]),
        (r"$\mathrm{SAE}$",      [(w["sae"][m_wr], C_AMB,  "-",  None)]),
        (r"$Q_{\mathrm{cell}}$", [(w["q0"][m_wr],  C_RED,  "-",  None)]),
    ]
    plot_strip_operation(
        tw, wr_tracks,
        r"Post-Layout PEX Write '0' — Row 0, Col 15 (TT, $25\,^\circ\mathrm{C}$, $V_{DD}=1.0\,$V)",
        "spad_full_32_write_zoom",
        xlim=(-40, 820),
        vlines=[(397.2, C_NAVY), (434.8, C_RED)],
    )

    # 3. Clean SNM butterfly + PVT figure & MC / height-scaling figures
    plot_snm_pub()
    plot_mc_and_scaling_pub()
    print("PUB_PLOTS_OK")

if __name__ == "__main__":
    main()
