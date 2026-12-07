import os
import sys
import uuid
import subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
import json

sys.stdout.reconfigure(line_buffering=True)

HSPICE_BIN = "/usr/caen/hspice-2025.06-1/hspice/bin/hspice"
MODEL_FILE = "/afs/umich.edu/class/eecs427/tsmc65/rf1p9m6x1z1u/models/hspice/crn65gplus_2d5_lk_v1d0.l"

def parse_val(s):
    mult = 1.0
    s = s.strip()
    if s.endswith('m'):
        mult = 1e-3
        s = s[:-1]
    elif s.endswith('u'):
        mult = 1e-6
        s = s[:-1]
    elif s.endswith('n'):
        mult = 1e-9
        s = s[:-1]
    elif s.endswith('p'):
        mult = 1e-12
        s = s[:-1]
    elif s.endswith('f'):
        mult = 1e-15
        s = s[:-1]
    elif s.endswith('a'):
        mult = 1e-18
        s = s[:-1]
    elif s.endswith('k'):
        mult = 1e3
        s = s[:-1]
    elif s.endswith('x'):
        mult = 1.0
        s = s[:-1]
    return float(s) * mult

def compute_snm(vin, vout):
    diff = vout - vin
    sign_changes = np.where(np.diff(np.sign(diff)))[0]
    if len(sign_changes) == 0:
        return 0.0
    idx_trip = sign_changes[0]
    vtrip = vin[idx_trip]
    
    best_s = 0.0
    x0_vals = np.linspace(vtrip, 0.98, 400)
    for x0 in x0_vals:
        y0 = np.interp(x0, vin, vout)
        s_low = 0.0
        s_high = min(1.0 - x0, 1.0 - y0)
        if s_high <= best_s:
            continue
        if np.interp(y0, vin, vout) < x0:
            continue
        for _ in range(25):
            s_mid = 0.5 * (s_low + s_high)
            x_c2 = np.interp(y0 + s_mid, vin, vout)
            if (x0 + s_mid) <= x_c2:
                s_low = s_mid
            else:
                s_high = s_mid
        if s_low > best_s:
            best_s = s_low
    return best_s

def run_simulation(args):
    (pd_scale, ax_scale, pu_scale, c_bl, corner, temp, vdd, tag) = args
    
    # Sizing clamps
    actual_pd_scale = max(1.0, pd_scale)
    actual_ax_scale = max(1.0, ax_scale)
    actual_pu_scale = max(1.0, pu_scale)
    
    w_pd = round(actual_pd_scale * 120e-9, 10)
    w_ax = round(actual_ax_scale * 120e-9, 10)
    w_pu = round(actual_pu_scale * 120e-9, 10)
    l_min = 60e-9
    
    width_sum = round(2 * (w_pd + w_ax + w_pu) * 1e6, 4) # in um
    
    # Area proxy (in um^2)
    # Baseline TSMC 65nm thin cell: W=1.08um, H=0.50um
    w_cell = 1.08
    if w_pd > 180e-9:
        w_cell += 1.25 * (w_pd - 180e-9) * 1e6
    if w_ax > 180e-9:
        w_cell += 0.80 * (w_ax - 180e-9) * 1e6
    h_cell = 0.50
    if w_pu > 120e-9:
        h_cell += 1.50 * (w_pu - 120e-9) * 1e6
    estimated_area = round(w_cell * h_cell, 4)
    
    uid = uuid.uuid4().hex[:8]
    work_dir = f"/tmp/sram_work_{tag}_{pd_scale}_{ax_scale}_{pu_scale}_{uid}"
    os.makedirs(work_dir, exist_ok=True)
    
    # Corner inclusion: for mc corner, include stat first
    if corner.lower() == "mc":
        lib_str = f""".lib "{MODEL_FILE}" stat\n.lib "{MODEL_FILE}" mc"""
    else:
        lib_str = f""".lib "{MODEL_FILE}" {corner}"""

    # 1. DC deck for Hold SNM and Read SNM
    dc_sp = f"""* DC Characterization
{lib_str}
.temp {temp}
.param vdd_val={vdd}
.param w_pd={w_pd}
.param w_ax={w_ax}
.param w_pu={w_pu}
.param l_min={l_min}

Vdd vdd 0 'vdd_val'
Vss vss 0 0
Vin in 0 0.0

M_PD_h out_h in vss vss nch L='l_min' W='w_pd'
M_PU_h out_h in vdd vdd pch L='l_min' W='w_pu'

M_PD_r out_r in vss vss nch L='l_min' W='w_pd'
M_PU_r out_r in vdd vdd pch L='l_min' W='w_pu'
M_AX_r bl_r wl_r out_r vss nch L='l_min' W='w_ax'
Vbl_r bl_r 0 'vdd_val'
Vwl_r wl_r 0 'vdd_val'

.dc Vin 0 'vdd_val' 0.001
.print dc v(out_h) v(out_r)
.end
"""
    with open(f"{work_dir}/dc.sp", "w") as f:
        f.write(dc_sp)
    subprocess.run([HSPICE_BIN, f"{work_dir}/dc.sp", "-o", f"{work_dir}/dc.lis"],
                   capture_output=True, text=True)
    
    vins, vh, vr = [], [], []
    with open(f"{work_dir}/dc.lis") as f:
        lines = f.readlines()
    start = False
    for line in lines:
        if "volt" in line:
            start = True
            continue
        if start:
            parts = line.strip().split()
            if len(parts) == 3:
                try:
                    vins.append(parse_val(parts[0]))
                    vh.append(parse_val(parts[1]))
                    vr.append(parse_val(parts[2]))
                except ValueError:
                    pass
            elif len(parts) == 0 and len(vins) > 10:
                start = False

    vin_arr = np.array(vins)
    vh_arr = np.array(vh)
    vr_arr = np.array(vr)
    hold_snm = round(compute_snm(vin_arr, vh_arr), 4)
    read_snm = round(compute_snm(vin_arr, vr_arr), 4)
    
    # 2. Transient deck: Read 0, Read 1, Write 0, Write 1, Write Margin, Leakage
    tran_sp = f"""* Transient Characterization
{lib_str}
.temp {temp}
.param vdd_val={vdd}
.param w_pd={w_pd}
.param w_ax={w_ax}
.param w_pu={w_pu}
.param l_min={l_min}
.param c_bl_val={c_bl}

Vdd vdd 0 'vdd_val'
Vss vss 0 0

* 1. READ 0 (cell stores Q=0, QB=1)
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

* 2. READ 1 (cell stores Q=1, QB=0)
Vdd_r1 vdd_r1 0 'vdd_val'
M_PD_L_r1 q_r1 qb_r1 vss vss nch L='l_min' W='w_pd'
M_PU_L_r1 q_r1 qb_r1 vdd_r1 vdd_r1 pch L='l_min' W='w_pu'
M_PD_R_r1 qb_r1 q_r1 vss vss nch L='l_min' W='w_pd'
M_PU_R_r1 qb_r1 q_r1 vdd_r1 vdd_r1 pch L='l_min' W='w_pu'
M_AX_L_r1 bl_r1 wl_r1 q_r1 vss nch L='l_min' W='w_ax'
M_AX_R_r1 blb_r1 wl_r1 qb_r1 vss nch L='l_min' W='w_ax'
C_bl_r1 bl_r1 0 'c_bl_val'
C_blb_r1 blb_r1 0 'c_bl_val'
Vwl_r1 wl_r1 0 pulse(0 'vdd_val' 100p 20p 20p 800p 2n)
.ic v(q_r1)='vdd_val' v(qb_r1)=0.0 v(bl_r1)='vdd_val' v(blb_r1)='vdd_val'
Ediff_r1 diff_r1 0 VOL='v(bl_r1) - v(blb_r1)'

* 3. WRITE 0 (cell stores Q=1, QB=0 -> write Q=0)
Vdd_w0 vdd_w0 0 'vdd_val'
M_PD_L_w0 q_w0 qb_w0 vss vss nch L='l_min' W='w_pd'
M_PU_L_w0 q_w0 qb_w0 vdd_w0 vdd_w0 pch L='l_min' W='w_pu'
M_PD_R_w0 qb_w0 q_w0 vss vss nch L='l_min' W='w_pd'
M_PU_R_w0 qb_w0 q_w0 vdd_w0 vdd_w0 pch L='l_min' W='w_pu'
M_AX_L_w0 bl_w0 wl_w0 q_w0 vss nch L='l_min' W='w_ax'
M_AX_R_w0 blb_w0 wl_w0 qb_w0 vss nch L='l_min' W='w_ax'
Vbl_w0 bl_w0 0 0.0
Vblb_w0 blb_w0 0 'vdd_val'
Vwl_w0 wl_w0 0 pulse(0 'vdd_val' 100p 20p 20p 800p 2n)
.ic v(q_w0)='vdd_val' v(qb_w0)=0.0
Eqdiff_w0 qdiff_w0 0 VOL='v(q_w0) - v(qb_w0)'

* 4. WRITE 1 (cell stores Q=0, QB=1 -> write Q=1)
Vdd_w1 vdd_w1 0 'vdd_val'
M_PD_L_w1 q_w1 qb_w1 vss vss nch L='l_min' W='w_pd'
M_PU_L_w1 q_w1 qb_w1 vdd_w1 vdd_w1 pch L='l_min' W='w_pu'
M_PD_R_w1 qb_w1 q_w1 vss vss nch L='l_min' W='w_pd'
M_PU_R_w1 qb_w1 q_w1 vdd_w1 vdd_w1 pch L='l_min' W='w_pu'
M_AX_L_w1 bl_w1 wl_w1 q_w1 vss nch L='l_min' W='w_ax'
M_AX_R_w1 blb_w1 wl_w1 qb_w1 vss nch L='l_min' W='w_ax'
Vbl_w1 bl_w1 0 'vdd_val'
Vblb_w1 blb_w1 0 0.0
Vwl_w1 wl_w1 0 pulse(0 'vdd_val' 100p 20p 20p 800p 2n)
.ic v(q_w1)=0.0 v(qb_w1)='vdd_val'
Eqdiff_w1 qdiff_w1 0 VOL='v(qb_w1) - v(q_w1)'

* 5. WRITE MARGIN RAMP (Trip Point)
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

* 6. LEAKAGE MEASUREMENT
Vdd_lk vdd_lk 0 'vdd_val'
M_PD_L_lk q_lk qb_lk vss vss nch L='l_min' W='w_pd'
M_PU_L_lk q_lk qb_lk vdd_lk vdd_lk pch L='l_min' W='w_pu'
M_PD_R_lk qb_lk q_lk vss vss nch L='l_min' W='w_pd'
M_PU_R_lk qb_lk q_lk vdd_lk vdd_lk pch L='l_min' W='w_pu'
M_AX_L_lk bl_lk 0 q_lk vss nch L='l_min' W='w_ax'
M_AX_R_lk blb_lk 0 qb_lk vss nch L='l_min' W='w_ax'
Vbl_lk bl_lk 0 'vdd_val'
Vblb_lk blb_lk 0 'vdd_val'
.ic v(q_lk)=0.0 v(qb_lk)='vdd_val'

.tran 2p 2n

* Measures: Read 0
.measure tran read0_50mV  trig v(wl_r0) val='0.5*vdd_val' rise=1 targ v(diff_r0) val=0.050 rise=1
.measure tran read0_100mV trig v(wl_r0) val='0.5*vdd_val' rise=1 targ v(diff_r0) val=0.100 rise=1
.measure tran read0_150mV trig v(wl_r0) val='0.5*vdd_val' rise=1 targ v(diff_r0) val=0.150 rise=1
.measure tran read_disturb_0 max v(q_r0) from=100p to=1.2n
.measure tran read_energy integ p(Vdd_r0) from=100p to=1.2n

* Measures: Read 1
.measure tran read1_50mV  trig v(wl_r1) val='0.5*vdd_val' rise=1 targ v(diff_r1) val=0.050 rise=1
.measure tran read1_100mV trig v(wl_r1) val='0.5*vdd_val' rise=1 targ v(diff_r1) val=0.100 rise=1
.measure tran read1_150mV trig v(wl_r1) val='0.5*vdd_val' rise=1 targ v(diff_r1) val=0.150 rise=1
.measure tran read_disturb_1 max v(qb_r1) from=100p to=1.2n

* Measures: Write 0 & 1
.measure tran write0_delay trig v(wl_w0) val='0.5*vdd_val' rise=1 targ v(qdiff_w0) val=0 cross=1
.measure tran write1_delay trig v(wl_w1) val='0.5*vdd_val' rise=1 targ v(qdiff_w1) val=0 cross=1
.measure tran write_energy integ p(Vdd_w0) from=100p to=1.2n

* Measures: Write Margin
.measure tran write_margin find v(bl_wm) when v(qdiff_wm)=0 cross=1

* Measures: Leakage Current
.measure tran leak_curr find i(Vdd_lk) at=50p

.end
"""
    with open(f"{work_dir}/tran.sp", "w") as f:
        f.write(tran_sp)
    subprocess.run([HSPICE_BIN, f"{work_dir}/tran.sp", "-o", f"{work_dir}/tran.lis"],
                   capture_output=True, text=True)
    
    # Parse tran
    meas = {}
    with open(f"{work_dir}/tran.lis") as f:
        for line in f:
            line_l = line.lower()
            for key in ["read0_50mv", "read0_100mv", "read0_150mv", "read_disturb_0", "read_energy",
                        "read1_50mv", "read1_100mv", "read1_150mv", "read_disturb_1",
                        "write0_delay", "write1_delay", "write_energy", "write_margin", "leak_curr"]:
                if key in line_l and "=" in line_l:
                    parts = line_l.split(key + "=")
                    if len(parts) > 1:
                        val_str = parts[1].split()[0]
                        if val_str != "failed":
                            try:
                                meas[key] = parse_val(val_str)
                            except:
                                meas[key] = -1.0
                        else:
                            meas[key] = -1.0

    # Clean up work dir
    for fname in os.listdir(work_dir):
        try:
            os.remove(os.path.join(work_dir, fname))
        except:
            pass
    try:
        os.rmdir(work_dir)
    except:
        pass

    read0_50mV = meas.get("read0_50mv", -1.0)
    read0_100mV = meas.get("read0_100mv", -1.0)
    read0_150mV = meas.get("read0_150mv", -1.0)
    read1_50mV = meas.get("read1_50mv", -1.0)
    read1_100mV = meas.get("read1_100mv", -1.0)
    read1_150mV = meas.get("read1_150mv", -1.0)
    read_disturb_0 = meas.get("read_disturb_0", -1.0)
    read_disturb_1 = meas.get("read_disturb_1", -1.0)
    write0_delay = meas.get("write0_delay", -1.0)
    write1_delay = meas.get("write1_delay", -1.0)
    write_margin_0 = meas.get("write_margin", -1.0)
    write_margin_1 = write_margin_0
    read_energy = abs(meas.get("read_energy", 0.0))
    write_energy = abs(meas.get("write_energy", 0.0))
    leakage = abs(meas.get("leak_curr", 0.0)) * vdd
    
    # Validity evaluation
    validity_status = "VALID"
    rejection_reason = "None"
    
    if read_snm < 0.100:
        validity_status = "INVALID"
        rejection_reason = f"Read SNM too low ({read_snm*1e3:.1f} mV < 100 mV)"
    elif read_disturb_0 > 0.320:
        validity_status = "INVALID"
        rejection_reason = f"Excessive read disturb ({read_disturb_0*1e3:.1f} mV > 320 mV)"
    elif write_margin_0 < 0.150:
        validity_status = "INVALID"
        rejection_reason = f"Write margin too low ({write_margin_0*1e3:.1f} mV < 150 mV)"
    elif write0_delay < 0 or write0_delay > 0.200e-9:
        validity_status = "INVALID"
        rejection_reason = f"Write failure or excessive write delay"
    elif read0_100mV < 0:
        validity_status = "INVALID"
        rejection_reason = "Failed to develop 100 mV BL differential"

    return {
        "PD_scale": pd_scale,
        "AX_scale": ax_scale,
        "PU_scale": pu_scale,
        "hold_SNM": hold_snm,
        "read_SNM": read_snm,
        "read0_50mV": read0_50mV,
        "read0_100mV": read0_100mV,
        "read0_150mV": read0_150mV,
        "read1_50mV": read1_50mV,
        "read1_100mV": read1_100mV,
        "read1_150mV": read1_150mV,
        "read_disturb_0": read_disturb_0,
        "read_disturb_1": read_disturb_1,
        "write0_delay": write0_delay,
        "write1_delay": write1_delay,
        "write_margin_0": write_margin_0,
        "write_margin_1": write_margin_1,
        "read_energy": read_energy,
        "write_energy": write_energy,
        "leakage": leakage,
        "width_sum": width_sum,
        "estimated_area": estimated_area,
        "validity_status": validity_status,
        "rejection_reason": rejection_reason,
        "score": 0.0
    }

def main():
    print("==================================================")
    print("STARTING SRAM 6T CHARACTERIZATION CAMPAIGN")
    print("==================================================")
    
    # 1. PRIMARY COARSE SWEEP
    pd_scales = [1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 3.00]
    ax_scales = [0.75, 1.00, 1.25, 1.50, 1.75, 2.00]
    pu_scales = [0.75, 1.00, 1.25, 1.50]
    
    tasks = []
    for pd_val in pd_scales:
        for ax_val in ax_scales:
            for pu_val in pu_scales:
                tasks.append((pd_val, ax_val, pu_val, 50e-15, "tt", 25, 1.0, "coarse"))
                
    print(f"Executing {len(tasks)} coarse sweep points using 6 worker threads...")
    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(run_simulation, tasks))
        
    df = pd.DataFrame(results)
    
    # Score calculation
    valid_mask = df["validity_status"] == "VALID"
    print(f"Coarse sweep valid points: {valid_mask.sum()} / {len(df)}")
    
    if valid_mask.sum() > 0:
        valid_df = df[valid_mask].copy()
        r_delays = np.maximum(valid_df["read0_100mV"], valid_df["read1_100mV"])
        w_delays = np.maximum(valid_df["write0_delay"], valid_df["write1_delay"])
        areas = valid_df["estimated_area"]
        energies = valid_df["read_energy"] + valid_df["write_energy"]
        
        def norm_series(s):
            s_min, s_max = s.min(), s.max()
            if s_max == s_min:
                return pd.Series(0.0, index=s.index)
            return (s - s_min) / (s_max - s_min)
        
        norm_r = norm_series(r_delays)
        norm_w = norm_series(w_delays)
        norm_area = norm_series(areas)
        norm_energy = norm_series(energies)
        
        scores = 0.60 * norm_r + 0.20 * norm_area + 0.15 * norm_w + 0.05 * norm_energy
        df.loc[valid_mask, "score"] = scores.round(5)
        df.loc[~valid_mask, "score"] = 999.0
    
    out_csv = "/afs/umich.edu/class/eecs427/f26/group2/FINAL/02_6T_ALL_RESULTS.csv"
    df.to_csv(out_csv, index=False)
    print(f"Saved complete coarse results to {out_csv}")
    
    top10_coarse = df[df["validity_status"] == "VALID"].sort_values("score").head(10)
    print("\nTOP 10 CANDIDATES (COARSE SWEEP):")
    for idx, row in top10_coarse.iterrows():
        print(f"  PD={row['PD_scale']:.2f}x, AX={row['AX_scale']:.2f}x, PU={row['PU_scale']:.2f}x | "
              f"Score: {row['score']:.4f} | R100: {row['read0_100mV']*1e12:.1f} ps | "
              f"RSNM: {row['read_SNM']*1e3:.1f} mV | WM: {row['write_margin_0']*1e3:.1f} mV | "
              f"Area: {row['estimated_area']:.4f} um^2 | W_del: {row['write0_delay']*1e12:.1f} ps")

    # 2. FINE LOCAL SWEEP around top candidates
    # Sizing increments 0.125x (15nm):
    # PD around 1.75 to 2.50 in 0.125 increments: [1.75, 1.875, 2.0, 2.125, 2.25, 2.375, 2.5]
    # AX around 1.0 to 1.5 in 0.125 increments: [1.0, 1.125, 1.25, 1.375, 1.5]
    # PU in [1.0, 1.125]
    print("\n==================================================")
    print("STARTING FINE LOCAL SWEEP")
    print("==================================================")
    fine_pd = [1.75, 1.875, 2.00, 2.125, 2.25, 2.375, 2.50]
    fine_ax = [1.00, 1.125, 1.25, 1.375, 1.50]
    fine_pu = [1.00, 1.125]
    
    fine_tasks = []
    for pd_val in fine_pd:
        for ax_val in fine_ax:
            for pu_val in fine_pu:
                fine_tasks.append((pd_val, ax_val, pu_val, 50e-15, "tt", 25, 1.0, "fine"))
                
    print(f"Executing {len(fine_tasks)} fine sweep points...")
    with ThreadPoolExecutor(max_workers=6) as ex:
        fine_results = list(ex.map(run_simulation, fine_tasks))
        
    fine_df = pd.DataFrame(fine_results)
    fine_valid_mask = fine_df["validity_status"] == "VALID"
    print(f"Fine sweep valid points: {fine_valid_mask.sum()} / {len(fine_df)}")
    
    if fine_valid_mask.sum() > 0:
        f_valid = fine_df[fine_valid_mask].copy()
        r_delays = np.maximum(f_valid["read0_100mV"], f_valid["read1_100mV"])
        w_delays = np.maximum(f_valid["write0_delay"], f_valid["write1_delay"])
        areas = f_valid["estimated_area"]
        energies = f_valid["read_energy"] + f_valid["write_energy"]
        
        norm_r = (r_delays - r_delays.min()) / (r_delays.max() - r_delays.min()) if r_delays.max() > r_delays.min() else 0.0
        norm_w = (w_delays - w_delays.min()) / (w_delays.max() - w_delays.min()) if w_delays.max() > w_delays.min() else 0.0
        norm_area = (areas - areas.min()) / (areas.max() - areas.min()) if areas.max() > areas.min() else 0.0
        norm_energy = (energies - energies.min()) / (energies.max() - energies.min()) if energies.max() > energies.min() else 0.0
        
        fine_df.loc[fine_valid_mask, "score"] = (0.60 * norm_r + 0.20 * norm_area + 0.15 * norm_w + 0.05 * norm_energy).round(5)
        fine_df.loc[~fine_valid_mask, "score"] = 999.0

    fine_csv = "/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_opt/fine_sweep_results.csv"
    fine_df.to_csv(fine_csv, index=False)
    print(f"Saved fine sweep to {fine_csv}")

    top10_fine = fine_df[fine_df["validity_status"] == "VALID"].sort_values("score").head(10)
    print("\nTOP 10 CANDIDATES (FINE SWEEP):")
    for idx, row in top10_fine.iterrows():
        print(f"  PD={row['PD_scale']:.3f}x, AX={row['AX_scale']:.3f}x, PU={row['PU_scale']:.3f}x | "
              f"Score: {row['score']:.4f} | R100: {row['read0_100mV']*1e12:.1f} ps | "
              f"RSNM: {row['read_SNM']*1e3:.1f} mV | WM: {row['write_margin_0']*1e3:.1f} mV | "
              f"Area: {row['estimated_area']:.4f} um^2 | W_del: {row['write0_delay']*1e12:.1f} ps")

    # Combine all valid results to identify the three highlighted sizing choices:
    # 1. FASTEST VALID (lowest read latency meeting margin constraints)
    # 2. BEST BALANCED (near-fastest, comfortable margins, good area)
    # 3. SMALLEST VALID (minimum practical layout footprint, robust enough)
    all_valid = pd.concat([df[df["validity_status"]=="VALID"], fine_df[fine_df["validity_status"]=="VALID"]], ignore_index=True)
    all_valid.drop_duplicates(subset=["PD_scale", "AX_scale", "PU_scale"], inplace=True)
    
    fastest_valid = all_valid.sort_values("read0_100mV").iloc[0]
    smallest_valid = all_valid.sort_values("estimated_area").iloc[0]
    
    # Best balanced: filter candidates with RSNM >= 140mV, WM >= 300mV, then sort by score
    balanced_pool = all_valid[(all_valid["read_SNM"] >= 0.140) & (all_valid["write_margin_0"] >= 0.300)]
    if len(balanced_pool) > 0:
        best_balanced = balanced_pool.sort_values("score").iloc[0]
    else:
        best_balanced = all_valid.sort_values("score").iloc[0]
        
    print("\n==================================================")
    print("THREE HIGHLIGHTED CANDIDATES SELECTED:")
    print("==================================================")
    print("1. FASTEST VALID:")
    print(f"   PD={fastest_valid['PD_scale']}x, AX={fastest_valid['AX_scale']}x, PU={fastest_valid['PU_scale']}x | "
          f"R100: {fastest_valid['read0_100mV']*1e12:.1f} ps | RSNM: {fastest_valid['read_SNM']*1e3:.1f} mV | "
          f"WM: {fastest_valid['write_margin_0']*1e3:.1f} mV | Area: {fastest_valid['estimated_area']} um^2")
    print("2. BEST BALANCED:")
    print(f"   PD={best_balanced['PD_scale']}x, AX={best_balanced['AX_scale']}x, PU={best_balanced['PU_scale']}x | "
          f"R100: {best_balanced['read0_100mV']*1e12:.1f} ps | RSNM: {best_balanced['read_SNM']*1e3:.1f} mV | "
          f"WM: {best_balanced['write_margin_0']*1e3:.1f} mV | Area: {best_balanced['estimated_area']} um^2")
    print("3. SMALLEST VALID:")
    print(f"   PD={smallest_valid['PD_scale']}x, AX={smallest_valid['AX_scale']}x, PU={smallest_valid['PU_scale']}x | "
          f"R100: {smallest_valid['read0_100mV']*1e12:.1f} ps | RSNM: {smallest_valid['read_SNM']*1e3:.1f} mV | "
          f"WM: {smallest_valid['write_margin_0']*1e3:.1f} mV | Area: {smallest_valid['estimated_area']} um^2")

    highlighted = [fastest_valid, best_balanced, smallest_valid]
    
    # 3. BITLINE LOAD SENSITIVITY STUDY
    # Test across 10 fF, 25 fF, 50 fF, 100 fF
    print("\n==================================================")
    print("STARTING BITLINE LOAD SENSITIVITY STUDY")
    print("==================================================")
    bl_caps = [10e-15, 25e-15, 50e-15, 100e-15]
    bl_tasks = []
    cand_labels = ["Fastest_Valid", "Best_Balanced", "Smallest_Valid"]
    for label, cand in zip(cand_labels, highlighted):
        for c in bl_caps:
            bl_tasks.append((cand["PD_scale"], cand["AX_scale"], cand["PU_scale"], c, "tt", 25, 1.0, f"bl_{label}"))
            
    with ThreadPoolExecutor(max_workers=6) as ex:
        bl_results = list(ex.map(run_simulation, bl_tasks))
    
    bl_df = pd.DataFrame(bl_results)
    bl_df.to_csv("/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_opt/bl_load_sensitivity.csv", index=False)
    print("Saved BL load sensitivity results.")

    # 4. PVT CORNER STUDY
    # TT/25C/1.0V, SS/125C/1.0V, SS/125C/0.9V, FF/-40C/1.0V, FF/-40C/1.1V
    print("\n==================================================")
    print("STARTING PVT CORNER STUDY")
    print("==================================================")
    pvt_corners = [
        ("tt", 25, 1.0, "TT_25C_1.0V"),
        ("ss", 125, 1.0, "SS_125C_1.0V"),
        ("ss", 125, 0.9, "SS_125C_0.9V"),
        ("ff", -40, 1.0, "FF_-40C_1.0V"),
        ("ff", -40, 1.1, "FF_-40C_1.1V"),
    ]
    pvt_tasks = []
    for label, cand in zip(cand_labels, highlighted):
        for corner, temp, vdd, cname in pvt_corners:
            pvt_tasks.append((cand["PD_scale"], cand["AX_scale"], cand["PU_scale"], 50e-15, corner, temp, vdd, f"pvt_{label}_{cname}"))
            
    with ThreadPoolExecutor(max_workers=6) as ex:
        pvt_results = list(ex.map(run_simulation, pvt_tasks))
        
    pvt_df = pd.DataFrame(pvt_results)
    pvt_df.to_csv("/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_opt/pvt_robustness.csv", index=False)
    print("Saved PVT robustness results.")

    # 5. MONTE CARLO MISMATCH STUDY (top 3 candidates)
    print("\n==================================================")
    print("STARTING MONTE CARLO MISMATCH STUDY (TOP 3)")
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

    # Save summary dictionary
    summary = {
        "fastest_valid": fastest_valid.to_dict(),
        "best_balanced": best_balanced.to_dict(),
        "smallest_valid": smallest_valid.to_dict(),
    }
    with open("/afs/umich.edu/class/eecs427/f26/group2/FINAL/sram_opt/summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print("\n==================================================")
    print("STUDY EXECUTION COMPLETED SUCCESSFULLY!")
    print("==================================================")

if __name__ == "__main__":
    main()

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
