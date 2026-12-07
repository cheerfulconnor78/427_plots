import os
import sys
import uuid
import subprocess
import numpy as np
import pandas as pd
import json

sys.stdout.reconfigure(line_buffering=True)

HSPICE_BIN = "/usr/caen/hspice-2025.06-1/hspice/bin/hspice"
MODEL_FILE = "/afs/umich.edu/class/eecs427/tsmc65/rf1p9m6x1z1u/models/hspice/crn65gplus_2d5_lk_v1d0.l"

def run_monte_carlo(cand, n_samples=30, tag="mc"):
    pd_scale = cand["PD_scale"]
    ax_scale = cand["AX_scale"]
    pu_scale = cand["PU_scale"]
    actual_pd_scale = max(1.0, pd_scale)
    actual_ax_scale = max(1.0, ax_scale)
    actual_pu_scale = max(1.0, pu_scale)
    
    w_pd = round(actual_pd_scale * 120e-9, 10)
    w_ax = round(actual_ax_scale * 120e-9, 10)
    w_pu = round(actual_pu_scale * 120e-9, 10)
    l_min = 60e-9
    
    uid = uuid.uuid4().hex[:8]
    work_dir = f"/tmp/sram_mc_{tag}_{pd_scale}_{ax_scale}_{pu_scale}_{uid}"
    os.makedirs(work_dir, exist_ok=True)
    
    mc_sp = f"""* Monte Carlo Simulation for Mismatch
.lib "{MODEL_FILE}" stat
.lib "{MODEL_FILE}" mc
.temp 25
.param vdd_val=1.0
.param w_pd={w_pd}
.param w_ax={w_ax}
.param w_pu={w_pu}
.param l_min={l_min}
.param c_bl_val=50f

Vdd vdd 0 'vdd_val'
Vss vss 0 0

* 1. Read differential bitcell
Vdd_r0 vdd_r0 0 'vdd_val'
M_PD_L_r0 q_r0 qb_r0 vss vss nch L='l_min' W='w_pd'
M_PU_L_r0 q_r0 qb_r0 vdd_r0 vdd_r0 pch L='l_min' W='w_pu'
M_PD_R_r0 qb_r0 q_r0 vss vss nch L='l_min' W='w_pd'
M_PU_R_r0 qb_r0 q_r0 vdd_r0 vdd_r0 pch L='l_min' W='w_pu'
M_AX_L_r0 bl_r0 wl_r0 q_r0 vss nch L='l_min' W='w_ax'
M_AX_R_r0 blb_r0 wl_r0 qb_r0 vss nch L='l_min' W='w_ax'
C_bl_r0 bl_r0 0 'c_bl_val'
C_blb_r0 blb_r0 0 'c_bl_val'
Vwl_r0 wl_r0 0 pulse(0 'vdd_val' 100p 20p 20p 800p 2n)
.ic v(q_r0)=0.0 v(qb_r0)='vdd_val' v(bl_r0)='vdd_val' v(blb_r0)='vdd_val'
Ediff_r0 diff_r0 0 VOL='v(blb_r0) - v(bl_r0)'

* 2. Write margin bitcell
M_PD_L_wm q_wm qb_wm vss vss nch L='l_min' W='w_pd'
M_PU_L_wm q_wm qb_wm vdd vdd pch L='l_min' W='w_pu'
M_PD_R_wm qb_wm q_wm vss vss nch L='l_min' W='w_pd'
M_PU_R_wm qb_wm q_wm vdd vdd pch L='l_min' W='w_pu'
M_AX_L_wm bl_wm wl_wm q_wm vss nch L='l_min' W='w_ax'
M_AX_R_wm blb_wm wl_wm qb_wm vss nch L='l_min' W='w_ax'
Vwl_wm wl_wm 0 'vdd_val'
Vblb_wm blb_wm 0 'vdd_val'
Vbl_wm bl_wm 0 pwl(0 'vdd_val' 2n 0.0)
.ic v(q_wm)='vdd_val' v(qb_wm)=0.0
Eqdiff_wm qdiff_wm 0 VOL='v(q_wm) - v(qb_wm)'

.tran 2p 2n sweep MONTE={n_samples}
.measure tran read0_100mV trig v(wl_r0) val=0.5 rise=1 targ v(diff_r0) val=0.100 rise=1
.measure tran write_margin find v(bl_wm) when v(qdiff_wm)=0 cross=1

.end
"""
    with open(f"{work_dir}/mc.sp", "w") as f:
        f.write(mc_sp)
    subprocess.run([HSPICE_BIN, f"{work_dir}/mc.sp", "-o", f"{work_dir}/mc.lis"],
                   capture_output=True, text=True)
                   
    r_delays, w_margins = [], []
    mt0_file = f"{work_dir}/mc.mt0"
    if os.path.exists(mt0_file):
        with open(mt0_file) as f:
            lines = f.readlines()
        data_started = False
        col_names = []
        for line in lines:
            line_s = line.strip()
            if line_s.startswith("index "):
                col_names = line_s.split()
                data_started = True
                continue
            if data_started and line_s:
                parts = line_s.split()
                if len(parts) >= len(col_names):
                    try:
                        r_idx = col_names.index("read0_100mv")
                        w_idx = col_names.index("write_margin")
                        r_delays.append(float(parts[r_idx]))
                        w_margins.append(float(parts[w_idx]))
                    except (ValueError, IndexError):
                        pass

    # Clean up
    for fname in os.listdir(work_dir):
        try:
            os.remove(os.path.join(work_dir, fname))
        except:
            pass
    try:
        os.rmdir(work_dir)
    except:
        pass

    r_arr = np.array(r_delays)
    w_arr = np.array(w_margins)
    
    return {
        "candidate": f"PD_{pd_scale}_AX_{ax_scale}_PU_{pu_scale}",
        "n_samples": len(r_arr),
        "read_delay": {
            "mean": float(np.mean(r_arr)) if len(r_arr)>0 else 0.0,
            "std": float(np.std(r_arr)) if len(r_arr)>0 else 0.0,
            "min": float(np.min(r_arr)) if len(r_arr)>0 else 0.0,
            "max": float(np.max(r_arr)) if len(r_arr)>0 else 0.0,
            "worst_3sigma": float(np.mean(r_arr) + 3*np.std(r_arr)) if len(r_arr)>0 else 0.0,
        },
        "write_margin": {
            "mean": float(np.mean(w_arr)) if len(w_arr)>0 else 0.0,
            "std": float(np.std(w_arr)) if len(w_arr)>0 else 0.0,
            "min": float(np.min(w_arr)) if len(w_arr)>0 else 0.0,
            "max": float(np.max(w_arr)) if len(w_arr)>0 else 0.0,
            "worst_3sigma": float(np.mean(w_arr) - 3*np.std(w_arr)) if len(w_arr)>0 else 0.0,
        }
    }

def main():
    coarse_df = pd.read_csv("/afs/umich.edu/class/eecs427/f26/group2/FINAL/02_6T_ALL_RESULTS.csv")
    fine_df = pd.read_csv("/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_opt/fine_sweep_results.csv")
    
    all_valid = pd.concat([coarse_df[coarse_df["validity_status"]=="VALID"], fine_df[fine_df["validity_status"]=="VALID"]], ignore_index=True)
    all_valid.drop_duplicates(subset=["PD_scale", "AX_scale", "PU_scale"], inplace=True)
    
    fastest_valid = all_valid.sort_values("read0_100mV").iloc[0]
    smallest_valid = all_valid.sort_values("estimated_area").iloc[0]
    balanced_pool = all_valid[(all_valid["read_SNM"] >= 0.140) & (all_valid["write_margin_0"] >= 0.300)]
    if len(balanced_pool) > 0:
        best_balanced = balanced_pool.sort_values("score").iloc[0]
    else:
        best_balanced = all_valid.sort_values("score").iloc[0]

    highlighted = [fastest_valid, best_balanced, smallest_valid]
    cand_labels = ["Fastest_Valid", "Best_Balanced", "Smallest_Valid"]

    print("==================================================")
    print("RUNNING MONTE CARLO MISMATCH STUDY (TOP 3)")
    print("==================================================")
    mc_results = {}
    for label, cand in zip(cand_labels, highlighted):
        print(f"Running Monte Carlo mismatch on {label}...")
        mc_res = run_monte_carlo(cand, n_samples=30, tag=label)
        mc_results[label] = mc_res
        print(f"  {label} Read Delay: mean={mc_res['read_delay']['mean']*1e12:.1f} ps, std={mc_res['read_delay']['std']*1e12:.1f} ps, worst={mc_res['read_delay']['worst_3sigma']*1e12:.1f} ps")
        print(f"  {label} Write Margin: mean={mc_res['write_margin']['mean']*1e3:.1f} mV, std={mc_res['write_margin']['std']*1e3:.1f} mV, worst={mc_res['write_margin']['worst_3sigma']*1e3:.1f} mV")

    with open("/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_opt/mc_results.json", "w") as f:
        json.dump(mc_results, f, indent=2)
    print("Saved Monte Carlo mismatch results.")

    summary = {
        "fastest_valid": fastest_valid.to_dict(),
        "best_balanced": best_balanced.to_dict(),
        "smallest_valid": smallest_valid.to_dict(),
    }
    with open("/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_opt/summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print("Saved summary.json.")

if __name__ == "__main__":
    main()
