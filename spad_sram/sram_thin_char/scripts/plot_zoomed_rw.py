#!/usr/bin/env python3
"""Generates clean zoomed-in single Write and single Read waveform plots from full PEX spad_full_32."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

LIS = "/tmp/spad32_pex_tt/sim_tt.lis"
OUT_PLT = "/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_thin_char/plots"

def parse_val(t):
    t = t.strip()
    mult = {"m":1e-3,"u":1e-6,"n":1e-9,"p":1e-12,"f":1e-15,"a":1e-18,"k":1e3,"g":1e9}
    if t and t[-1].lower() in mult and not t[-1].isdigit():
        if len(t) >= 2 and t[-2].lower() != "e":
            return float(t[:-1]) * mult[t[-1].lower()]
    return float(t)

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
clk, pce, wl0, wl31 = tables[0][:, 1], tables[0][:, 2], tables[0][:, 3], tables[0][:, 4]
q0, q31, bl15, blb15 = tables[1][:, 1], tables[1][:, 2], tables[1][:, 3], tables[1][:, 4]
rbl, sae, qout, vvss = tables[2][:, 1], tables[2][:, 2], tables[2][:, 3], tables[2][:, 4]

# 1. Zoomed Single WRITE '0' Operation (Row 0, Col 15: t = 0.45 .. 1.35 ns)
m_wr = (t >= 0.45) & (t <= 1.35)
tw = (t[m_wr] - 0.50) * 1e3 # ps relative to clk_in rise at 0.50 ns
fig, axes = plt.subplots(3, 1, figsize=(10.5, 7.5), sharex=True)
fig.suptitle("spad_full_32 (Calibre xRC PEX, 4,433 FETs, TT 25°C 1.0V) — Single Write '0' Operation (Row 0, Col 15)", fontsize=12, fontweight="bold")

axes[0].plot(tw, clk[m_wr], "k-", lw=1.8, label="clk_in (input)")
axes[0].plot(tw, pce[m_wr], "b--", lw=1.6, label="pce (precharge OFF=1)")
axes[0].plot(tw, wl0[m_wr], "r-", lw=2.0, label="wl[0] @ Col 15")
axes[0].set_ylabel("Voltage [V]"); axes[0].legend(loc="right", fontsize=8.5); axes[0].grid(True, alpha=0.3)
axes[0].set_title("Input Clock, Precharge Control & Far-End Wordline", fontsize=9.5)

axes[1].plot(tw, bl15[m_wr], "b-", lw=2.0, label="BL[15] (pulled to 0V by 3T write driver)")
axes[1].plot(tw, blb15[m_wr], "r--", lw=1.6, label="BLB[15] (stays high)")
axes[1].plot(tw, rbl[m_wr], "g:", lw=2.0, label="RBL (Col 17 — stays high during write)")
axes[1].set_ylabel("Voltage [V]"); axes[1].legend(loc="lower right", fontsize=8.5); axes[1].grid(True, alpha=0.3)
axes[1].set_title("Data Bitlines (BL/BLB) & Replica Bitline (RBL) + Precharge Recovery", fontsize=9.5)

axes[2].plot(tw, q0[m_wr], "m-", lw=2.2, label="Internal Cell Q (Row 0, Col 15: 1 → 0)")
axes[2].plot(tw, sae[m_wr], "c--", lw=1.6, label="SAE (stays 0 during write)")
axes[2].axvline(434.8, color="m", ls=":", lw=1.2)
axes[2].annotate("Q flips 1→0\n(clk→Q = 435 ps,\nWL→Q = 38 ps)", xy=(435, 0.5), xytext=(510, 0.60),
                 arrowprops=dict(arrowstyle="->", color="m"), fontsize=8.5, color="m", fontweight="bold")
axes[2].set_ylabel("Voltage [V]"); axes[2].set_xlabel("Time Relative to clk_in Rise [ps]")
axes[2].legend(loc="center left", fontsize=8.5); axes[2].grid(True, alpha=0.3)
axes[2].set_title("Bitcell Storage Node Q & Sense-Amp Enable (SAE)", fontsize=9.5)

plt.tight_layout(rect=[0, 0, 1, 0.95])
plt.savefig(os.path.join(OUT_PLT, "spad_full_32_write_zoom.png"), dpi=180)
plt.close()

# 2. Zoomed Single READ '1' Operation (Row 31, Col 15: t = 3.45 .. 4.35 ns)
m_rd = (t >= 3.45) & (t <= 4.35)
tr = (t[m_rd] - 3.50) * 1e3 # ps relative to clk_in rise at 3.50 ns
fig, axes = plt.subplots(3, 1, figsize=(10.5, 7.5), sharex=True)
fig.suptitle("spad_full_32 (Calibre xRC PEX, 4,433 FETs, TT 25°C 1.0V) — Single Self-Timed Read '1' Operation (Row 31, Col 15)", fontsize=12, fontweight="bold")

axes[0].plot(tr, clk[m_rd], "k-", lw=1.8, label="clk_in (input)")
axes[0].plot(tr, pce[m_rd], "b--", lw=1.6, label="pce (precharge OFF=1)")
axes[0].plot(tr, wl31[m_rd], "r-", lw=2.0, label="wl[31] @ Col 15 (self-timed 108 ps pulse!)")
axes[0].set_ylabel("Voltage [V]"); axes[0].legend(loc="right", fontsize=8.5); axes[0].grid(True, alpha=0.3)
axes[0].set_title("Input Clock, Precharge Control & Self-Timed Wordline Shutoff", fontsize=9.5)

axes[1].plot(tr, bl15[m_rd], "b-", lw=1.8, label="BL[15] @ SA (stays ~1.0V)")
axes[1].plot(tr, blb15[m_rd], "r-", lw=2.0, label="BLB[15] @ SA (discharged by cell, ΔV=89mV @ SAE)")
axes[1].plot(tr, rbl[m_rd], "g-", lw=2.2, label="RBL (Col 17 — trips @ ~0.5V to fire SAE)")
axes[1].axhline(0.5, color="green", ls=":", lw=1.0, alpha=0.7)
axes[1].set_ylabel("Voltage [V]"); axes[1].legend(loc="lower right", fontsize=8.5); axes[1].grid(True, alpha=0.3)
axes[1].set_title("Bitlines (BL/BLB) & Self-Timed Replica Bitline (RBL)", fontsize=9.5)

axes[2].plot(tr, sae[m_rd], "c-", lw=2.0, label="SAE (fired by RBL inverter @ 399 ps)")
axes[2].plot(tr, qout[m_rd], "k-", lw=2.2, label="Q_out[15] (SR Latch output: 0 → 1)")
axes[2].plot(tr, q31[m_rd], "m--", lw=1.5, label="Internal Cell Q (Row 31, Col 15 — undisturbed)")
axes[2].axvline(399.1, color="c", ls=":", lw=1.2)
axes[2].axvline(538.8, color="k", ls=":", lw=1.2)
axes[2].annotate("RBL trips → SAE=1\n(399 ps)", xy=(399, 0.5), xytext=(220, 0.55),
                 arrowprops=dict(arrowstyle="->", color="c"), fontsize=8.5, color="teal", fontweight="bold")
axes[2].annotate("Q_out flips 0→1\n(539 ps)", xy=(539, 0.5), xytext=(590, 0.35),
                 arrowprops=dict(arrowstyle="->", color="k"), fontsize=8.5, color="k", fontweight="bold")
axes[2].set_ylabel("Voltage [V]"); axes[2].set_xlabel("Time Relative to clk_in Rise [ps]")
axes[2].legend(loc="upper left", fontsize=8.5); axes[2].grid(True, alpha=0.3)
axes[2].set_title("Self-Timed SAE, SR Latch Output Q_out[15] & Non-Destructive Cell Q", fontsize=9.5)

plt.tight_layout(rect=[0, 0, 1, 0.95])
plt.savefig(os.path.join(OUT_PLT, "spad_full_32_read_zoom.png"), dpi=180)
plt.close()
print("GENERATED_ZOOM_PLOTS_OK")
