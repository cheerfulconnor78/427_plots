#!/usr/bin/env python3
"""
Full Post-Layout Calibre xRC PEX HSPICE Characterization of DIR/spad_full_32 (all 4,433 FETs + R+C):
  - 1 GHz (500 ps precharge / 500 ps active) Write-0 (Row 0 Col 15), Read-0 (Row 0 Col 15),
    Write-1 (Row 31 Col 15), Read-1 (Row 31 Col 15)
  - Self-timed RBL trip, SAE timing, WL shutoff pulse width, Read/Write dynamic energy
  - Active standby leakage (sleep=0) vs Virtual-VSS sleep leakage (sleep=1) + VVSS clamp voltage
  - Generates plots/spad_full_32_pex_waveforms.png & results/spad_full_32_pex_metrics.json
"""
import json
import os
import subprocess
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = "/afs/umich.edu/class/eecs427/f26/group2/FINAL"
PEX_DIR = os.path.join(ROOT, "sram_thin_char/pex/spad_full_32")
OUT_RES = os.path.join(ROOT, "sram_thin_char/results")
OUT_PLT = os.path.join(ROOT, "sram_thin_char/plots")
HSPICE = "/usr/caen/bin/hspice"
MODEL = "/afs/umich.edu/class/eecs427/tsmc65/rf1p9m6x1z1u/models/hspice/crn65gplus_2d5_lk_v1d0.l"

def parse_val(t):
    t = t.strip()
    mult = {"m":1e-3,"u":1e-6,"n":1e-9,"p":1e-12,"f":1e-15,"a":1e-18,"k":1e3,"g":1e9}
    if t and t[-1].lower() in mult and not t[-1].isdigit():
        # handle scientific notation like 1.2e-10 safely
        if len(t) >= 2 and t[-2].lower() != "e":
            return float(t[:-1]) * mult[t[-1].lower()]
    return float(t)

def parse_mt0(path):
    res = {}
    lines = [l.strip() for l in open(path) if l.strip() and not l.startswith("$") and not l.startswith(".")]
    # Header lines end with alter#, followed by value lines
    hdr, vals = [], []
    in_vals = False
    for l in lines:
        toks = l.split()
        if not in_vals:
            hdr.extend(toks)
            if "alter#" in toks:
                in_vals = True
        else:
            vals.extend(toks)
    for k, v in zip(hdr, vals):
        if v.lower() == "failed":
            res[k] = None
        else:
            try:
                res[k] = float(v)
            except Exception:
                res[k] = v
    return res

def parse_print_tran(lis_path, n_cols):
    """Parse HSPICE .print tran table with time + n_cols columns."""
    rows = []
    in_tbl = False
    for line in open(lis_path):
        s = line.strip()
        if s.startswith("time "):
            in_tbl = True
            continue
        if in_tbl:
            if s.startswith("y"):
                in_tbl = False
                continue
            parts = s.split()
            if len(parts) == n_cols + 1:
                try:
                    rows.append([parse_val(p) for p in parts])
                except Exception:
                    pass
    return np.array(rows) if rows else np.zeros((0, n_cols + 1))

def run_corner(corner, temp, vdd, dump_waves=False):
    work = f"/tmp/spad32_pex_{corner}"
    os.makedirs(work, exist_ok=True)
    # Copy/symlink pex files into work so relative .include works cleanly
    for fn in ["spad_full_32.pex.netlist", "spad_full_32.pex.netlist.pex", "spad_full_32.pex.netlist.SPAD_FULL_32.pxi"]:
        dst = os.path.join(work, fn)
        if not os.path.exists(dst):
            os.symlink(os.path.join(PEX_DIR, fn), dst)

    # Exact port order of SPAD_FULL_32:
    # VSS! VDD! ADDR_IN[0..4] CLK_IN EN WE_IN SLEEP Q[0] DB[0] D[0] ... Q[15] DB[15] D[15]
    ports = ["vss", "vdd", "a0", "a1", "a2", "a3", "a4", "clk_in", "en", "we_in", "sleep"]
    for c in range(16):
        ports += [f"q_{c}", f"db_{c}", f"d_{c}"]

    # Drive data cols 0..14 constant 0 (d=0, db=VDD); col 15 writes 0 in cyc1, 1 in cyc3
    data_srcs = []
    for c in range(15):
        data_srcs.append(f"Vd_{c}  d_{c}  0 0")
        data_srcs.append(f"Vdb_{c} db_{c} 0 {vdd}")
        data_srcs.append(f"Cq_{c}  q_{c}  0 5f")
    # Col 15: Write 0 at t=0.5..1.0n (d=0, db=vdd), Write 1 at t=2.5..3.0n (d=vdd, db=0)
    data_srcs.append(f"Vd_15  d_15  0 pwl(0 0 2.0n 0 2.02n {vdd} 3.2n {vdd} 3.22n 0)")
    data_srcs.append(f"Vdb_15 db_15 0 pwl(0 {vdd} 2.0n {vdd} 2.02n 0 3.2n 0 3.22n {vdd})")
    data_srcs.append(f"Cq_15  q_15  0 5f")

    # Address: addr=0 (Row 0) for t=0..2.1n, addr=31 (Row 31) for t=2.1..4.2n
    addr_srcs = "\n".join([f"Va{i} a{i} 0 pwl(0 0 2.1n 0 2.12n {vdd})" for i in range(5)])

    # Clock: 1 GHz (500ps precharge low, 500ps active high):
    #   Cyc1 (Write 0 Row 0): 0.50n..1.00n
    #   Cyc2 (Read  0 Row 0): 1.50n..2.00n
    #   Cyc3 (Write 1 Row 31): 2.50n..3.00n
    #   Cyc4 (Read  1 Row 31): 3.50n..4.00n
    #   Standby (sleep=0): 4.00n..5.50n
    #   Sleep   (sleep=1): 5.50n..8.00n
    print_blk = ""
    if dump_waves:
        print_blk = """
.print tran v(clk_in) v(Xdut.N_PCE_X_ctrl/Xu_core/Xu_top/XU2/MU3_1-M_u3_d) v(Xdut.N_WL[0]_Xbc_0_15/MpgL2_g) v(Xdut.N_WL[31]_Xbc_15_15/MpgL1_g)
.print tran v(Xdut.N_XBC_0_15/Q2_Xbc_0_15/MpdL2_d) v(Xdut.N_XBC_15_15/Q1_Xbc_15_15/MpdL1_d) v(Xdut.N_BL_15_Xsa_15/MinL_g) v(Xdut.N_BLB_15_Xsa_15/MinR_g)
.print tran v(Xdut.N_RBL_X_ctrl/Xu_core/Xu_bot/XFE_DBTC1_rbl/MU1-M_u2_g) v(Xdut.N_SAE_X_ctrl/Xu_core/Xu_bot/Xu_sae_drv/MU1_0-M_u2_d) v(q_15) v(Xdut.N_VVSS_Mfoot_0_d)
"""

    sp = f"""* Full PEX Post-Layout Simulation of SPAD_FULL_32 ({corner}, T={temp}C, VDD={vdd}V)
.lib "{MODEL}" {corner}
.include "spad_full_32.pex.netlist"
.temp {temp}
.option post=0 nomod ingold=2 numdgt=6 method=trap accurate=1

Vdd vdd 0 {vdd}
Vss vss 0 0

Xdut {" ".join(ports)} SPAD_FULL_32

{addr_srcs}
Ven    en     0 {vdd}
Vclk   clk_in 0 pwl(0 0  0.50n 0 0.52n {vdd}  0.98n {vdd} 1.00n 0  1.50n 0 1.52n {vdd}  1.98n {vdd} 2.00n 0  2.50n 0 2.52n {vdd}  2.98n {vdd} 3.00n 0  3.50n 0 3.52n {vdd}  3.98n {vdd} 4.00n 0  8.0n 0)
Vwe    we_in  0 pwl(0 {vdd}  1.10n {vdd} 1.12n 0  2.10n 0 2.12n {vdd}  3.10n {vdd} 3.12n 0  8.0n 0)
Vslp   sleep  0 pwl(0 0  5.50n 0 5.52n {vdd}  8.0n {vdd})

""" + "\n".join(data_srcs) + f"""

* Initialize opposite polarities in worst-case cells Row 0 Col 15 (Q=1) and Row 31 Col 15 (Q=0)
* and initialize SR latch q_15 = 1 so Read-0 flips q_15 1->0 and Read-1 flips q_15 0->1
.ic v(Xdut.N_XBC_0_15/Q2_Xbc_0_15/MpdL2_d)={vdd} v(Xdut.N_XBC_0_15/QB2_Xbc_0_15/MpdL2_g)=0
.ic v(Xdut.N_XBC_15_15/Q1_Xbc_15_15/MpdL1_d)=0 v(Xdut.N_XBC_15_15/QB1_Xbc_15_15/MpdL1_g)={vdd}
.ic v(q_15)={vdd}

.tran 5p 8.0n

* Timing measurements (all referenced to 50% VDD = {0.5*vdd}V)
.measure tran t_clk_wl0   trig v(clk_in) val={0.5*vdd} rise=1 targ v(Xdut.N_WL[0]_Xbc_0_15/MpgL2_g) val={0.5*vdd} rise=1
.measure tran t_wr0_clk   trig v(clk_in) val={0.5*vdd} rise=1 targ v(Xdut.N_XBC_0_15/Q2_Xbc_0_15/MpdL2_d) val={0.5*vdd} fall=1
.measure tran t_wr0_wl    trig v(Xdut.N_WL[0]_Xbc_0_15/MpgL2_g) val={0.5*vdd} rise=1 targ v(Xdut.N_XBC_0_15/Q2_Xbc_0_15/MpdL2_d) val={0.5*vdd} fall=1

.measure tran t_rd0_sae   trig v(clk_in) val={0.5*vdd} rise=2 targ v(Xdut.N_SAE_X_ctrl/Xu_core/Xu_bot/Xu_sae_drv/MU1_0-M_u2_d) val={0.5*vdd} rise=1
.measure tran t_rd0_q     trig v(clk_in) val={0.5*vdd} rise=2 targ v(q_15) val={0.5*vdd} fall=1
.measure tran t_wl0_pw    trig v(Xdut.N_WL[0]_Xbc_0_15/MpgL2_g) val={0.5*vdd} rise=2 targ v(Xdut.N_WL[0]_Xbc_0_15/MpgL2_g) val={0.5*vdd} fall=2

.measure tran t_wr1_clk   trig v(clk_in) val={0.5*vdd} rise=3 targ v(Xdut.N_XBC_15_15/Q1_Xbc_15_15/MpdL1_d) val={0.5*vdd} rise=1
.measure tran t_wr1_wl    trig v(Xdut.N_WL[31]_Xbc_15_15/MpgL1_g) val={0.5*vdd} rise=1 targ v(Xdut.N_XBC_15_15/Q1_Xbc_15_15/MpdL1_d) val={0.5*vdd} rise=1

.measure tran t_rd1_sae   trig v(clk_in) val={0.5*vdd} rise=4 targ v(Xdut.N_SAE_X_ctrl/Xu_core/Xu_bot/Xu_sae_drv/MU1_0-M_u2_d) val={0.5*vdd} rise=2
.measure tran t_rd1_q     trig v(clk_in) val={0.5*vdd} rise=4 targ v(q_15) val={0.5*vdd} rise=1
.measure tran t_wl31_pw   trig v(Xdut.N_WL[31]_Xbc_15_15/MpgL1_g) val={0.5*vdd} rise=2 targ v(Xdut.N_WL[31]_Xbc_15_15/MpgL1_g) val={0.5*vdd} fall=2

* Precharge recovery time after Write-0 (pce fall -> BL reaches 95% VDD)
.measure tran t_prech_95  trig v(Xdut.N_PCE_X_ctrl/Xu_core/Xu_top/XU2/MU3_1-M_u3_d) val={0.5*vdd} fall=1 targ v(Xdut.N_BL_15_Xsa_15/MinL_g) val={0.95*vdd} rise=1 td=0.95n

* Bitline differential at SAE firing during Read-0 and Read-1
.measure tran v_bl_rd0    find v(Xdut.N_BL_15_Xsa_15/MinL_g)  when v(Xdut.N_SAE_X_ctrl/Xu_core/Xu_bot/Xu_sae_drv/MU1_0-M_u2_d)={0.5*vdd} rise=1 td=1.45n
.measure tran v_blb_rd0   find v(Xdut.N_BLB_15_Xsa_15/MinR_g) when v(Xdut.N_SAE_X_ctrl/Xu_core/Xu_bot/Xu_sae_drv/MU1_0-M_u2_d)={0.5*vdd} rise=1 td=1.45n
.measure tran v_bl_rd1    find v(Xdut.N_BL_15_Xsa_15/MinL_g)  when v(Xdut.N_SAE_X_ctrl/Xu_core/Xu_bot/Xu_sae_drv/MU1_0-M_u2_d)={0.5*vdd} rise=1 td=3.45n
.measure tran v_blb_rd1   find v(Xdut.N_BLB_15_Xsa_15/MinR_g) when v(Xdut.N_SAE_X_ctrl/Xu_core/Xu_bot/Xu_sae_drv/MU1_0-M_u2_d)={0.5*vdd} rise=1 td=3.45n

* Dynamic charge/energy per Read / Write cycle (1 ns window: E = -q * VDD)
.measure tran q_wr0_C     integ i(Vdd) from=0.48n to=1.48n
.measure tran q_rd0_C     integ i(Vdd) from=1.48n to=2.48n
.measure tran q_wr1_C     integ i(Vdd) from=2.48n to=3.48n
.measure tran q_rd1_C     integ i(Vdd) from=3.48n to=4.48n
.measure tran i_stby_A    avg   i(Vdd) from=4.80n to=5.45n
.measure tran i_sleep_A   avg   i(Vdd) from=7.40n to=7.95n
.measure tran v_vvss_slp  find  v(Xdut.N_VVSS_Mfoot_0_d) at=7.95n
.measure tran q0_slp_end  find  v(Xdut.N_XBC_0_15/Q2_Xbc_0_15/MpdL2_d) at=7.95n
.measure tran q31_slp_end find  v(Xdut.N_XBC_15_15/Q1_Xbc_15_15/MpdL1_d) at=7.95n

{print_blk}
.end
"""
    sp_path = os.path.join(work, f"sim_{corner}.sp")
    lis_path = os.path.join(work, f"sim_{corner}.lis")
    open(sp_path, "w").write(sp)
    r = subprocess.run([HSPICE, sp_path, "-o", lis_path], cwd=work, capture_output=True, text=True)
    mt0_path = os.path.join(work, f"sim_{corner}.mt0")
    if not os.path.exists(mt0_path):
        print(f"ERROR: HSPICE failed for {corner}: {r.stderr[:400]}")
        return None, None
    m = parse_mt0(mt0_path)
    print(f"=== SPAD_FULL_32 PEX ({corner.upper()} {temp}C {vdd}V) ===")
    for k in ["t_clk_wl0","t_wr0_clk","t_wr0_wl","t_rd0_sae","t_rd0_q","t_wl0_pw",
              "t_wr1_clk","t_wr1_wl","t_rd1_sae","t_rd1_q","t_wl31_pw","t_prech_95",
              "v_bl_rd0","v_blb_rd0","v_bl_rd1","v_blb_rd1",
              "q_wr0_C","q_rd0_C","q_wr1_C","q_rd1_C","i_stby_A","i_sleep_A","v_vvss_slp","q0_slp_end","q31_slp_end"]:
        print(f"  {k:14s} = {m.get(k)}")

    waves = None
    if dump_waves:
        # Parse all 3 .print tran tables from lis_path
        tables = []
        cur = []
        in_t = False
        for line in open(lis_path):
            s = line.strip()
            if s.startswith("time "):
                in_t = True
                cur = []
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
        waves = tables
    return m, waves

def main():
    m_tt, waves = run_corner("tt", 25, 1.0, dump_waves=True)
    m_ss, _     = run_corner("ss", 125, 0.9, dump_waves=False)
    out = {"tt_25C_1.0V": m_tt, "ss_125C_0.9V": m_ss}
    with open(os.path.join(OUT_RES, "spad_full_32_pex_metrics.json"), "w") as f:
        json.dump(out, f, indent=2)

    if waves and len(waves) >= 3:
        t1 = waves[0][:, 0] * 1e9
        clk, pce, wl0, wl31 = waves[0][:, 1], waves[0][:, 2], waves[0][:, 3], waves[0][:, 4]
        q0, q31, bl15, blb15 = waves[1][:, 1], waves[1][:, 2], waves[1][:, 3], waves[1][:, 4]
        rbl, sae, qout, vvss = waves[2][:, 1], waves[2][:, 2], waves[2][:, 3], waves[2][:, 4]

        fig, axes = plt.subplots(4, 1, figsize=(12, 9.5), sharex=True)
        fig.suptitle("DIR/spad_full_32 — Full Post-Layout Calibre xRC PEX Waveforms (1 GHz, TT 25°C, 1.0V, 4,433 FETs)", fontsize=12.5, fontweight="bold")

        axes[0].plot(t1, clk, "k-", lw=1.6, label="clk_in")
        axes[0].plot(t1, pce, "b--", lw=1.4, label="pce (active-low)")
        axes[0].plot(t1, wl0, "r-", lw=1.6, label="wl[0] (Row 0, Col 15)")
        axes[0].plot(t1, wl31, "m-", lw=1.6, label="wl[31] (Row 31, Col 15)")
        axes[0].set_ylabel("Voltage [V]"); axes[0].legend(loc="upper right", ncol=4, fontsize=8.5); axes[0].grid(True, alpha=0.3)
        axes[0].set_title("Control & Wordlines (Self-Timed WL Shutoff Visible on Reads @ 1.5ns & 3.5ns)", fontsize=9.5)

        axes[1].plot(t1, bl15, "b-", lw=1.6, label="BL[15] @ SA")
        axes[1].plot(t1, blb15, "r-", lw=1.6, label="BLB[15] @ SA")
        axes[1].plot(t1, rbl, "g--", lw=1.6, label="RBL (Col 17)")
        axes[1].set_ylabel("Voltage [V]"); axes[1].legend(loc="lower right", ncol=3, fontsize=8.5); axes[1].grid(True, alpha=0.3)
        axes[1].set_title("Bitlines & Replica Bitline (Col 15 + Col 17 RBL)", fontsize=9.5)

        axes[2].plot(t1, q0, "r-", lw=1.6, label="Cell Q (Row 0, Col 15)")
        axes[2].plot(t1, q31, "m-", lw=1.6, label="Cell Q (Row 31, Col 15)")
        axes[2].plot(t1, sae, "c--", lw=1.4, label="SAE")
        axes[2].plot(t1, qout, "k-", lw=2.0, label="Q_out[15] (SR Latch)")
        axes[2].set_ylabel("Voltage [V]"); axes[2].legend(loc="center right", ncol=2, fontsize=8.5); axes[2].grid(True, alpha=0.3)
        axes[2].set_title("Storage Nodes, Self-Timed SAE & SR Latch Output", fontsize=9.5)

        axes[3].plot(t1, vvss, "darkorange", lw=2.0, label="VVSS (Virtual VSS footer node)")
        axes[3].axvline(5.5, color="gray", ls=":", lw=1.3, label="sleep asserted (5.5 ns)")
        axes[3].set_ylabel("VVSS [V]"); axes[3].set_xlabel("Time [ns]"); axes[3].legend(loc="upper left", fontsize=8.5); axes[3].grid(True, alpha=0.3)
        axes[3].set_title("Virtual-VSS Sleep Mode (sleep=1 @ 5.5 ns, Diode-Clamped Retention)", fontsize=9.5)

        # Annotate phases
        for x, lbl in [(0.75,"WR0\nRow0"),(1.75,"RD0\nRow0"),(2.75,"WR1\nRow31"),(3.75,"RD1\nRow31"),(4.75,"Standby\n(slp=0)"),(6.75,"Sleep\n(slp=1)")]:
            axes[0].text(x, 1.07, lbl, ha="center", va="bottom", fontsize=8, fontweight="bold", color="#333")
        axes[0].set_ylim(-0.1, 1.28)
        axes[0].set_xlim(0, 8.0)
        plt.tight_layout(rect=[0, 0, 1, 0.96])
        plt.savefig(os.path.join(OUT_PLT, "spad_full_32_pex_waveforms.png"), dpi=180)
        plt.close()
        print("PLOTTED spad_full_32_pex_waveforms.png")

if __name__ == "__main__":
    main()
