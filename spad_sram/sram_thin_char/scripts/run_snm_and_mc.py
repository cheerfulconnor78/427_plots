#!/usr/bin/env python3
"""
6T SRAM Bitcell (6t_sram_thin: W_PD=335n, W_PG=210n, W_PU=150n, L=60n) Characterization:
  1. Hold SNM, Read SNM, Write Margin (WNM), and Sleep Retention SNM (VVSS=0.35V, P-sub=0V)
     across 5 PVT corners (TT, SS, FF, FS, SF) + Butterfly Curves Plot
  2. 200-sample Monte Carlo (stat + mc) Write-0 & Write-1 Delay Histogram (per EECS427 Guide Part 1)
"""
import csv
import json
import os
import re
import subprocess
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = "/afs/umich.edu/class/eecs427/f26/group2/FINAL"
OUT_RES = os.path.join(ROOT, "sram_thin_char/results")
OUT_PLT = os.path.join(ROOT, "sram_thin_char/plots")
os.makedirs(OUT_RES, exist_ok=True)
os.makedirs(OUT_PLT, exist_ok=True)

HSPICE = "/usr/caen/bin/hspice"
MODEL = "/afs/umich.edu/class/eecs427/tsmc65/rf1p9m6x1z1u/models/hspice/crn65gplus_2d5_lk_v1d0.l"

W_PD, W_PG, W_PU, L_MIN = "335n", "210n", "150n", "60n"

def parse_dc_print(lis_path):
    """Parse HSPICE .print dc table -> (x, y) numpy arrays."""
    xs, ys = [], []
    in_tbl = False
    for line in open(lis_path):
        s = line.strip()
        if s.startswith("x"):
            in_tbl = True
            continue
        if in_tbl:
            if s.startswith("y"):
                break
            parts = s.split()
            if len(parts) >= 2:
                try:
                    def pv(t):
                        mult = {"m":1e-3,"u":1e-6,"n":1e-9,"p":1e-12,"f":1e-15,"a":1e-18,"k":1e3}
                        if t[-1] in mult: return float(t[:-1])*mult[t[-1]]
                        return float(t)
                    xs.append(pv(parts[0]))
                    ys.append(pv(parts[1]))
                except Exception:
                    pass
    return np.array(xs), np.array(ys)

def compute_snm_symmetric(vin, vout, vdd=1.0):
    """Exact largest-inscribed-square SNM for symmetric butterfly curves (vout(vin) vs mirrored)."""
    # Rotate by 45 deg: u = (x - y)/sqrt(2), v = (x + y)/sqrt(2)
    # Equivalently search x0 on lower lobe
    diff = vout - vin
    crossings = np.where(np.diff(np.sign(diff)))[0]
    if len(crossings) == 0:
        return 0.0, (0, 0, 0)
    vtrip = vin[crossings[0]]
    best_s = 0.0
    best_box = (0, 0, 0)
    for x0 in np.linspace(vtrip, vdd * 0.99, 500):
        y0 = float(np.interp(x0, vin, vout))
        if np.interp(y0, vin, vout) < x0:
            continue
        lo, hi = 0.0, min(vdd - x0, vdd - y0)
        if hi <= best_s:
            continue
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if (x0 + mid) <= float(np.interp(y0 + mid, vin, vout)):
                lo = mid
            else:
                hi = mid
        if lo > best_s:
            best_s = lo
            best_box = (x0, y0, lo)
    return best_s, best_box

def compute_wnm_asymmetric(vin, v_rd, v_wr, vdd=1.0):
    """Exact Seevinck Write Noise Margin (WNM): bottleneck inscribed square between
    Write-0 curve C1: (QB=vin, Q=v_wr) and Read-1 curve C2: (QB=v_rd, Q=vin)
    in the upper-left channel before the written equilibrium (QB~VDD, Q~0)."""
    u1 = (vin - v_wr) / np.sqrt(2.0)
    v1 = (vin + v_wr) / np.sqrt(2.0)
    u2 = (v_rd - vin) / np.sqrt(2.0)
    v2 = (v_rd + vin) / np.sqrt(2.0)

    # Sort u2 ascending for interpolation
    ord2 = np.argsort(u2)
    u2_s, v2_s = u2[ord2], v2[ord2]

    # Upper-left write channel spans from u1[0] (QB=0) to the knee before written eq (QB~0.85*VDD)
    u_lo = max(float(u1[0]), float(u2_s[0]))
    # Find written equilibrium crossing near right end (u > 0.3*vdd)
    u_hi = 0.65 * vdd / np.sqrt(2.0)
    u_grid = np.linspace(u_lo, u_hi, 800)
    v1_g = np.interp(u_grid, u1, v1)
    v2_g = np.interp(u_grid, u2_s, v2_s)
    gap = (v2_g - v1_g) / np.sqrt(2.0)
    idx = int(np.argmin(gap))
    wnm = max(0.0, float(gap[idx]))
    u_opt = float(u_grid[idx])
    v_lo = float(v1_g[idx])
    # In (QB, Q) plane, bottom-left corner on C1 is (x0, y0)
    x0 = (u_opt + v_lo) / np.sqrt(2.0)
    y0 = (v_lo - u_opt) / np.sqrt(2.0)
    # Wait: the square spans from (x0, y0) on C1 up-and-right or up-and-left?
    # Along constant u = (x - y)/sqrt(2), moving +dv increases BOTH x and y by dv/sqrt(2) = wnm!
    # So (x0, y0) on C1 -> (x0 + wnm, y0 + wnm) on C2!
    return wnm, (x0, y0, wnm)

def run_vtc_corner(corner, temp, vdd, vvss_sleep=0.35):
    work = f"/tmp/snm_thin_{corner}"
    os.makedirs(work, exist_ok=True)
    sp = f"""* 6t_sram_thin VTC extraction ({corner}, T={temp}, VDD={vdd})
.lib "{MODEL}" {corner}
.temp {temp}
.option post=0 nomod ingold=2 numdgt=6

Vdd vdd 0 {vdd}
Vss vss 0 0
Vvvss_slp vvss_s 0 {vvss_sleep}
Vin vin 0 0

* 1. Hold half-cell (WL=0, VVSS=0)
Mpu_h q_h vin vdd vdd pch L={L_MIN} W={W_PU}
Mpd_h q_h vin vss vss nch L={L_MIN} W={W_PD}
Mpg_h bl_h vss q_h vss nch L={L_MIN} W={W_PG}
Vbl_h bl_h 0 {vdd}

* 2. Read half-cell (WL=VDD, BL=VDD, VVSS=0)
Mpu_r q_r vin vdd vdd pch L={L_MIN} W={W_PU}
Mpd_r q_r vin vss vss nch L={L_MIN} W={W_PD}
Mpg_r bl_r vdd q_r vss nch L={L_MIN} W={W_PG}
Vbl_r bl_r 0 {vdd}

* 3. Write-0 half-cell (WL=VDD, BL=0, VVSS=0)
Mpu_w q_w vin vdd vdd pch L={L_MIN} W={W_PU}
Mpd_w q_w vin vss vss nch L={L_MIN} W={W_PD}
Mpg_w bl_w vdd q_w vss nch L={L_MIN} W={W_PG}
Vbl_w bl_w 0 0

* 4. Sleep Retention half-cell (WL=0, VVSS={vvss_sleep}V, P-sub=0V reverse body bias!)
Mpu_s q_s vin vdd vdd pch L={L_MIN} W={W_PU}
Mpd_s q_s vin vvss_s vss nch L={L_MIN} W={W_PD}
Mpg_s bl_s vss q_s vss nch L={L_MIN} W={W_PG}
Vbl_s bl_s 0 {vdd}

.dc Vin 0 {vdd} 0.002
.print dc v(q_h)
.end
"""
    # Run 4 tiny sweeps cleanly (one per .print so parsing is trivial & exact)
    curves = {}
    for key, node in [("hold", "q_h"), ("read", "q_r"), ("write", "q_w"), ("sleep", "q_s")]:
        sp_k = sp.replace(".print dc v(q_h)", f".print dc v({node})")
        sp_path = f"{work}/{key}.sp"
        lis_path = f"{work}/{key}.lis"
        open(sp_path, "w").write(sp_k)
        subprocess.run([HSPICE, sp_path, "-o", lis_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        curves[key] = parse_dc_print(lis_path)

    vin = curves["hold"][0]
    h_snm, h_box = compute_snm_symmetric(vin, curves["hold"][1], vdd)
    r_snm, r_box = compute_snm_symmetric(vin, curves["read"][1], vdd)
    w_nm,  w_box = compute_wnm_asymmetric(vin, curves["read"][1], curves["write"][1], vdd)
    s_snm, s_box = compute_snm_symmetric(vin, curves["sleep"][1], vdd)

    return {
        "corner": corner, "temp": temp, "vdd": vdd,
        "hold_snm_mV": h_snm * 1e3, "read_snm_mV": r_snm * 1e3,
        "write_nm_mV": w_nm * 1e3,  "sleep_snm_mV": s_snm * 1e3,
        "vin": vin, "v_hold": curves["hold"][1], "v_read": curves["read"][1],
        "v_write": curves["write"][1], "v_sleep": curves["sleep"][1],
        "boxes": {"hold": h_box, "read": r_box, "write": w_box, "sleep": s_box},
    }

def run_mc_write_delay(n_samples=200):
    """200-sample Monte Carlo Write-0 and Write-1 delay (EECS427 Guide Part 1)."""
    work = "/tmp/mc_write_6t_thin"
    os.makedirs(work, exist_ok=True)
    results = {}
    for pol in ["write0", "write1"]:
        if pol == "write0":
            # Initially Q=1, QB=0; drive d=0, db=1 -> Mdb pulls BL down -> Q falls
            ic_q, ic_qb, vd, vdb, edge = "1.0", "0.0", "0.0", "1.0", "fall=1"
        else:
            # Initially Q=0, QB=1; drive d=1, db=0 -> Md pulls BLB down -> Q rises
            ic_q, ic_qb, vd, vdb, edge = "0.0", "1.0", "1.0", "0.0", "rise=1"

        sp = f"""* 200-sample Monte Carlo {pol} Delay (6t_sram_thin + 3T write driver, 32-row BL load)
.lib "{MODEL}" stat
.lib "{MODEL}" mc
.temp 25
.option nomod post=0

Vdd vdd 0 1.0
Vss vss 0 0.0

* 6t_sram_thin cell (W_PD=335n, W_PG=210n, W_PU=150n, L=60n)
MpuL q  qb vdd vdd pch L={L_MIN} W={W_PU}
MpuR qb q  vdd vdd pch L={L_MIN} W={W_PU}
MpdL q  qb vss vss nch L={L_MIN} W={W_PD}
MpdR qb q  vss vss nch L={L_MIN} W={W_PD}
MpgL bl  wl q  vss nch L={L_MIN} W={W_PG}
MpgR blb wl qb vss nch L={L_MIN} W={W_PG}

* Real 3T / 6-finger NMOS write driver (W=320n x 2 fingers each) + 32-row BL load (15fF)
Mdb0 bl  db mid vss nch L=60n W=320n
Mdb1 bl  db mid vss nch L=60n W=320n
Mwe0 mid we vss vss nch L=60n W=320n
Mwe1 mid we vss vss nch L=60n W=320n
Md0  blb d  mid vss nch L=60n W=320n
Md1  blb d  mid vss nch L=60n W=320n

Cbl  bl  0 15f
Cblb blb 0 15f
Vd  d  0 {vd}
Vdb db 0 {vdb}
Vwe we 0 pulse(0 1.0 100p 20p 20p 600p 2n)
Vwl wl 0 pulse(0 1.0 100p 20p 20p 600p 2n)
.ic v(q)={ic_q} v(qb)={ic_qb} v(bl)=1.0 v(blb)=1.0

.tran 1p 800p sweep MONTE={n_samples}
.measure tran t_write trig v(wl) val=0.5 rise=1 targ v(q) val=0.5 {edge}
.end
"""
        sp_path = f"{work}/{pol}.sp"
        lis_path = f"{work}/{pol}.lis"
        open(sp_path, "w").write(sp)
        subprocess.run([HSPICE, sp_path, "-o", lis_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # Parse .mt0
        mt0 = f"{work}/{pol}.mt0"
        vals = []
        fails = 0
        lines = open(mt0).readlines()
        header_done = False
        for ln in lines:
            s = ln.strip()
            if not s or s.startswith("$") or s.startswith("."):
                continue
            if "alter#" in s:
                header_done = True
                continue
            if header_done:
                toks = s.split()
                if len(toks) >= 2:
                    tok = toks[1]
                    if tok.lower() == "failed":
                        fails += 1
                    else:
                        vals.append(float(tok) * 1e12) # ps
        arr = np.array(vals)
        results[pol] = {
            "n_samples": n_samples, "n_pass": len(arr), "n_fail": fails,
            "mean_ps": float(np.mean(arr)), "std_ps": float(np.std(arr)),
            "min_ps": float(np.min(arr)), "max_ps": float(np.max(arr)),
            "p99_ps": float(np.percentile(arr, 99)),
            "values_ps": vals,
        }
        print(f"[MC {pol}] pass={len(arr)}/{n_samples}, mean={np.mean(arr):.2f} ps, std={np.std(arr):.2f} ps, max={np.max(arr):.2f} ps")
    return results

def main():
    corners = [
        ("tt", 25,  1.0),
        ("ss", 125, 0.9),
        ("ff", -40, 1.1),
        ("fs", 25,  1.0),
        ("sf", 25,  1.0),
    ]
    snm_rows = []
    tt_data = None
    for c, t, v in corners:
        res = run_vtc_corner(c, t, v, vvss_sleep=0.35)
        snm_rows.append(res)
        if c == "tt":
            tt_data = res
        print(f"[SNM {c.upper():2s} T={t:3d}C VDD={v:.1f}V] Hold={res['hold_snm_mV']:.1f} mV | Read={res['read_snm_mV']:.1f} mV | Write={res['write_nm_mV']:.1f} mV | Sleep(0.35V)={res['sleep_snm_mV']:.1f} mV")

    # Save SNM CSV
    csv_path = os.path.join(OUT_RES, "snm_pvt_6t_sram_thin.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["corner", "temp_C", "vdd_V", "hold_snm_mV", "read_snm_mV", "write_nm_mV", "sleep_snm_mV"])
        for r in snm_rows:
            w.writerow([r["corner"].upper(), r["temp"], r["vdd"],
                        f"{r['hold_snm_mV']:.2f}", f"{r['read_snm_mV']:.2f}",
                        f"{r['write_nm_mV']:.2f}", f"{r['sleep_snm_mV']:.2f}"])

    # Plot 1: 4-panel Butterfly Curves (TT) + PVT Bar Chart
    fig, axes = plt.subplots(2, 2, figsize=(11, 9.5))
    fig.suptitle("6t_sram_thin (W_PD=335n, W_PG=210n, W_PU=150n, L=60n) — Static Noise Margins", fontsize=13, fontweight="bold")

    # Panel A: Hold + Read + Sleep Butterfly (TT)
    ax = axes[0, 0]
    vin = tt_data["vin"]
    ax.plot(vin, tt_data["v_hold"],  "b-",  lw=2, label=f"Hold SNM = {tt_data['hold_snm_mV']:.1f} mV")
    ax.plot(tt_data["v_hold"], vin,  "b-",  lw=2)
    ax.plot(vin, tt_data["v_read"],  "r-",  lw=2, label=f"Read SNM = {tt_data['read_snm_mV']:.1f} mV")
    ax.plot(tt_data["v_read"], vin,  "r-",  lw=2)
    ax.plot(vin, tt_data["v_sleep"], "g--", lw=2, label=f"Sleep Ret. (VVSS=0.35V) = {tt_data['sleep_snm_mV']:.1f} mV")
    ax.plot(tt_data["v_sleep"], vin, "g--", lw=2)
    # Draw inscribed Read SNM square
    x0, y0, s = tt_data["boxes"]["read"]
    ax.add_patch(plt.Rectangle((x0, y0), s, s, fill=False, ec="red", lw=1.5, ls=":"))
    ax.set_xlabel("V(QB) [V]"); ax.set_ylabel("V(Q) [V]")
    ax.set_title("Hold, Read & Sleep Retention Butterfly (TT, 25°C, 1.0V)")
    ax.grid(True, alpha=0.3); ax.legend(fontsize=8.5); ax.set_xlim(0, 1.0); ax.set_ylim(0, 1.0)

    # Panel B: Write Noise Margin Butterfly (TT)
    ax = axes[0, 1]
    ax.plot(vin, tt_data["v_write"], "m-", lw=2, label="Write-0 curve (BL=0, WL=VDD)")
    ax.plot(tt_data["v_read"], vin,  "c-", lw=2, label="Read-1 curve (BLB=VDD, WL=VDD)")
    x0, y0, s = tt_data["boxes"]["write"]
    ax.add_patch(plt.Rectangle((x0, y0), s, s, fill=True, fc="magenta", alpha=0.18, ec="magenta", lw=1.5,
                               label=f"Write Margin = {tt_data['write_nm_mV']:.1f} mV"))
    ax.set_xlabel("V(QB) [V]"); ax.set_ylabel("V(Q) [V]")
    ax.set_title("Write Noise Margin (TT, 25°C, 1.0V)")
    ax.grid(True, alpha=0.3); ax.legend(fontsize=8.5); ax.set_xlim(0, 1.0); ax.set_ylim(0, 1.0)

    # Panel C: Read SNM across all 5 PVT corners
    ax = axes[1, 0]
    for r, col in zip(snm_rows, ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd"]):
        ax.plot(r["vin"], r["v_read"], color=col, lw=1.8, label=f"{r['corner'].upper()} ({r['vdd']}V,{r['temp']}°C): {r['read_snm_mV']:.0f} mV")
        ax.plot(r["v_read"], r["vin"], color=col, lw=1.8)
    ax.set_xlabel("V(QB) [V]"); ax.set_ylabel("V(Q) [V]")
    ax.set_title("Read SNM Across PVT Corners")
    ax.grid(True, alpha=0.3); ax.legend(fontsize=8); ax.set_xlim(0, 1.1); ax.set_ylim(0, 1.1)

    # Panel D: PVT Summary Bar Chart
    ax = axes[1, 1]
    labels = [f"{r['corner'].upper()}\n{r['vdd']}V,{r['temp']}°C" for r in snm_rows]
    x = np.arange(len(labels))
    bw = 0.2
    ax.bar(x - 1.5*bw, [r["hold_snm_mV"] for r in snm_rows],  bw, label="Hold SNM")
    ax.bar(x - 0.5*bw, [r["read_snm_mV"] for r in snm_rows],  bw, label="Read SNM")
    ax.bar(x + 0.5*bw, [r["write_nm_mV"] for r in snm_rows],  bw, label="Write NM")
    ax.bar(x + 1.5*bw, [r["sleep_snm_mV"] for r in snm_rows], bw, label="Sleep Ret. SNM")
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("Noise Margin [mV]"); ax.set_title("Noise Margins Summary Across PVT Corners")
    ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=8)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(os.path.join(OUT_PLT, "snm_butterfly_6t_sram_thin.png"), dpi=180)
    plt.close()

    # Run 200-sample Monte Carlo Write-0 / Write-1 Delay
    mc_res = run_mc_write_delay(200)
    with open(os.path.join(OUT_RES, "mc_write_delay_6t_sram_thin.json"), "w") as f:
        json.dump(mc_res, f, indent=2)

    # Plot 2: Monte Carlo Write Delay Histograms
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    fig.suptitle("6t_sram_thin — 200-Sample Monte Carlo Write Delay (TSMC 65nm stat+mc, TT 25°C, 1.0V)", fontsize=12, fontweight="bold")
    for ax, (pol, title, col) in zip(axes, [("write0", "Write '0' (Q: 1→0)", "#1f77b4"), ("write1", "Write '1' (Q: 0→1)", "#d62728")]):
        d = mc_res[pol]
        vals = np.array(d["values_ps"])
        ax.hist(vals, bins=22, color=col, alpha=0.75, edgecolor="black", lw=0.7)
        ax.axvline(d["mean_ps"], color="black", ls="--", lw=1.5, label=f"Mean = {d['mean_ps']:.1f} ps")
        ax.axvline(d["mean_ps"] + 3*d["std_ps"], color="orange", ls=":", lw=1.8, label=f"μ+3σ = {d['mean_ps']+3*d['std_ps']:.1f} ps")
        ax.set_title(f"{title}  (Pass: {d['n_pass']}/{d['n_samples']}, Max={d['max_ps']:.1f} ps)")
        ax.set_xlabel("WL-to-Q Write Delay [ps]"); ax.set_ylabel("Count")
        ax.grid(True, alpha=0.3); ax.legend(fontsize=9)
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(os.path.join(OUT_PLT, "mc_write_delay_6t_sram_thin.png"), dpi=180)
    plt.close()
    print("SNM_AND_MC_DONE")

if __name__ == "__main__":
    main()
