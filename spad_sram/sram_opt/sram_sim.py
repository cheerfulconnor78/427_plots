import os
import sys
import subprocess
import numpy as np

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
    # check if curves cross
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

def run_point(pd_scale, ax_scale, pu_scale, c_bl=50e-15, corner="tt", temp=25, vdd=1.0, tag="run"):
    # Clamping
    actual_pd_scale = max(1.0, pd_scale)
    actual_ax_scale = max(1.0, ax_scale)
    actual_pu_scale = max(1.0, pu_scale)
    
    w_pd = round(actual_pd_scale * 120e-9, 10)
    w_ax = round(actual_ax_scale * 120e-9, 10)
    w_pu = round(actual_pu_scale * 120e-9, 10)
    l_min = 60e-9
    
    width_sum = round(2 * (w_pd + w_ax + w_pu) * 1e6, 4) # in um
    
    # Area proxy (in um^2)
    # TSMC 65nm thin cell baseline: W=1.08um, H=0.50um
    w_cell = 1.08
    if w_pd > 180e-9:
        w_cell += 1.25 * (w_pd - 180e-9) * 1e6
    if w_ax > 180e-9:
        w_cell += 0.80 * (w_ax - 180e-9) * 1e6
    h_cell = 0.50
    if w_pu > 120e-9:
        h_cell += 1.50 * (w_pu - 120e-9) * 1e6
    estimated_area = round(w_cell * h_cell, 4)
    
    work_dir = f"/tmp/sram_work_{tag}_{os.getpid()}"
    os.makedirs(work_dir, exist_ok=True)
    sp_path = f"{work_dir}/sim.sp"
    lis_path = f"{work_dir}/sim.lis"
    
    # Unified deck containing DC VTC (Hold & Read), Transient Read (0 & 1), Transient Write (0 & 1), Write Margin Ramp (0 & 1), Leakage
    deck = f"""* Unified 6T SRAM Characterization
.lib "{MODEL_FILE}" {corner}
.temp {temp}
.param vdd_val={vdd}
.param w_pd={w_pd}
.param w_ax={w_ax}
.param w_pu={w_pu}
.param l_min={l_min}
.param c_bl_val={c_bl}

Vdd vdd 0 'vdd_val'
Vss vss 0 0

* 1. DC HOLD VTC
Vin_h in_h 0 0.0
M_PD_h out_h in_h vss vss nch L='l_min' W='w_pd'
M_PU_h out_h in_h vdd vdd pch L='l_min' W='w_pu'

* 2. DC READ VTC
Vin_r in_r 0 0.0
M_PD_r out_r in_r vss vss nch L='l_min' W='w_pd'
M_PU_r out_r in_r vdd vdd pch L='l_min' W='w_pu'
M_AX_r bl_r wl_r out_r vss nch L='l_min' W='w_ax'
Vbl_r bl_r 0 'vdd_val'
Vwl_r wl_r 0 'vdd_val'

.dc Vin_h 0 'vdd_val' 0.001 sweep Vin_r 0 'vdd_val' 0.001
.print dc v(out_h) v(out_r)

.end
"""
    # Note: to ensure HSPICE runs DC and transient cleanly without sweep conflicts, we separate DC and Transient
    # DC deck:
    dc_sp = f"""* DC Characterization
.lib "{MODEL_FILE}" {corner}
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

* Leakage bitcell
M_PD_L_lk q_lk qb_lk vss vss nch L='l_min' W='w_pd'
M_PU_L_lk q_lk qb_lk vdd_lk vdd_lk pch L='l_min' W='w_pu'
M_PD_R_lk qb_lk q_lk vss vss nch L='l_min' W='w_pd'
M_PU_R_lk qb_lk q_lk vdd_lk vdd_lk pch L='l_min' W='w_pu'
M_AX_L_lk bl_lk 0 q_lk vss nch L='l_min' W='w_ax'
M_AX_R_lk blb_lk 0 qb_lk vss nch L='l_min' W='w_ax'
Vdd_lk vdd_lk 0 'vdd_val'
Vbl_lk bl_lk 0 'vdd_val'
Vblb_lk blb_lk 0 'vdd_val'
.ic v(q_lk)=0.0 v(qb_lk)='vdd_val'

.dc Vin 0 'vdd_val' 0.001
.print dc v(out_h) v(out_r)

.op
.print op i(Vdd_lk)
.end
"""
    with open(f"{work_dir}/dc.sp", "w") as f:
        f.write(dc_sp)
    subprocess.run([HSPICE_BIN, f"{work_dir}/dc.sp", "-o", f"{work_dir}/dc.lis"],
                   capture_output=True, text=True)
    
    # Parse DC
    vins, vh, vr = [], [], []
    leakage = 0.0
    with open(f"{work_dir}/dc.lis") as f:
        lines = f.readlines()
    start = False
    for line in lines:
        if "vdd_lk" in line and ("=" in line or "i(" in line):
            parts = line.replace('=', ' ').split()
            for i, p in enumerate(parts):
                if "vdd_lk" in p and i + 1 < len(parts):
                    try:
                        leakage = abs(parse_val(parts[i+1])) * vdd
                    except:
                        pass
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
    
    # Transient deck: Read 0, Read 1, Write 0, Write 1, Write Margin
    tran_sp = f"""* Transient Characterization
.lib "{MODEL_FILE}" {corner}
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
                        "write0_delay", "write1_delay", "write_energy", "write_margin"]:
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
    write_margin_1 = write_margin_0 # symmetric
    read_energy = abs(meas.get("read_energy", 0.0))
    write_energy = abs(meas.get("write_energy", 0.0))
    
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

if __name__ == "__main__":
    test_res = run_point(1.5, 1.0, 1.0, tag="test")
    for k, v in test_res.items():
        print(f"  {k}: {v}")
