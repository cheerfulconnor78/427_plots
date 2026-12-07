#!/usr/bin/env python3
"""Steady-state DC leakage characterization of full PEX SPAD_FULL_32:
   Active Standby (sleep=0) vs Virtual-VSS Sleep (sleep=1) across TT 25C, TT 85C, FF 125C."""
import json, os, re, subprocess

ROOT = "/afs/umich.edu/class/eecs427/f26/group2/FINAL"
PEX_DIR = os.path.join(ROOT, "sram_thin_char/pex/spad_full_32")
OUT_RES = os.path.join(ROOT, "sram_thin_char/results")
HSPICE = "/usr/caen/bin/hspice"
MODEL = "/afs/umich.edu/class/eecs427/tsmc65/rf1p9m6x1z1u/models/hspice/crn65gplus_2d5_lk_v1d0.l"

def measure_dc(corner, temp, vdd, sleep_val):
    work = f"/tmp/spad32_leak_{corner}_{temp}_s{sleep_val}"
    os.makedirs(work, exist_ok=True)
    for fn in ["spad_full_32.pex.netlist", "spad_full_32.pex.netlist.pex", "spad_full_32.pex.netlist.SPAD_FULL_32.pxi"]:
        dst = os.path.join(work, fn)
        if not os.path.exists(dst):
            os.symlink(os.path.join(PEX_DIR, fn), dst)

    ports = ["vss", "vdd", "a0", "a1", "a2", "a3", "a4", "clk_in", "en", "we_in", "sleep"]
    for c in range(16):
        ports += [f"q_{c}", f"db_{c}", f"d_{c}"]

    data_srcs = "\n".join([f"Vd_{c} d_{c} 0 0\nVdb_{c} db_{c} 0 {vdd}" for c in range(16)])
    addr_srcs = "\n".join([f"Va{i} a{i} 0 0" for i in range(5)])
    slp_v = vdd if sleep_val else 0.0

    # Initialize all 512 data bitcells + 16 SR latches cleanly to stored 0/1 (avoids symmetric 0.5V DC metastability!)
    ic_cells = []
    for r in range(16):
        for c in range(16):
            ic_cells.append(f".nodeset v(Xdut.N_XBC_{r}_{c}/Q1_Xbc_{r}_{c}/MpdL1_d)=0 v(Xdut.N_XBC_{r}_{c}/QB1_Xbc_{r}_{c}/MpdL1_g)={vdd}")
            ic_cells.append(f".nodeset v(Xdut.N_XBC_{r}_{c}/Q2_Xbc_{r}_{c}/MpdL2_d)={vdd} v(Xdut.N_XBC_{r}_{c}/QB2_Xbc_{r}_{c}/MpdL2_g)=0")
    for c in range(16):
        ic_cells.append(f".nodeset v(Xdut.N_XSR_{c}/Q_INT_Xsr_{c}/Mn1a_d)={vdd} v(Xdut.N_XSR_{c}/QB_Xsr_{c}/MinvN_g)=0")
    nodeset_blk = "\n".join(ic_cells)

    sp = f"""* Steady-state DC leakage on full PEX SPAD_FULL_32 ({corner}, {temp}C, VDD={vdd}, sleep={sleep_val})
.lib "{MODEL}" {corner}
.include "spad_full_32.pex.netlist"
.temp {temp}
.option post=0 nomod ingold=2 numdgt=6

Vdd vdd 0 {vdd}
Vss vss 0 0
Xdut {" ".join(ports)} SPAD_FULL_32
{addr_srcs}
Ven    en     0 0
Vclk   clk_in 0 0
Vwe    we_in  0 0
Vslp   sleep  0 {slp_v}
{data_srcs}
{nodeset_blk}

.op
.print dc v(Xdut.N_VVSS_Mfoot_0_d)
.end
"""
    sp_path = os.path.join(work, "leak.sp")
    lis_path = os.path.join(work, "leak.lis")
    open(sp_path, "w").write(sp)
    subprocess.run([HSPICE, sp_path, "-o", lis_path], cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    txt = open(lis_path).read()
    # Parse total power / i(vdd) and vvss from .op output
    m_pwr = re.search(r"total voltage source power dissipation=\s*([0-9.eE+-]+[a-zA-Z]*)", txt)
    m_vvs = re.search(r"n_vvss_mfoot_0_d\s*=\s*([0-9.eE+-]+[a-zA-Z]*)", txt, re.IGNORECASE)
    def pv(s):
        mult = {"m":1e-3,"u":1e-6,"n":1e-9,"p":1e-12,"f":1e-15,"a":1e-18,"k":1e3}
        if s[-1].lower() in mult and (len(s)<2 or s[-2].lower()!="e"):
            return float(s[:-1]) * mult[s[-1].lower()]
        return float(s)
    p_w = pv(m_pwr.group(1)) if m_pwr else None
    v_v = pv(m_vvs.group(1)) if m_vvs else None
    return p_w, v_v

def main():
    rows = []
    for corner, temp, vdd in [("tt", 25, 1.0), ("tt", 85, 1.0), ("ff", 125, 1.1)]:
        p_stby, v_stby = measure_dc(corner, temp, vdd, 0)
        p_slp,  v_slp  = measure_dc(corner, temp, vdd, 1)
        red = (p_stby / p_slp) if (p_stby and p_slp) else None
        r = {
            "corner": corner.upper(), "temp_C": temp, "vdd_V": vdd,
            "p_stby_uW": round(p_stby * 1e6, 3) if p_stby else None,
            "p_sleep_uW": round(p_slp * 1e6, 3) if p_slp else None,
            "reduction_x": round(red, 2) if red else None,
            "vvss_stby_mV": round(v_stby * 1e3, 2) if v_stby is not None else None,
            "vvss_sleep_mV": round(v_slp * 1e3, 1) if v_slp is not None else None,
        }
        rows.append(r)
        print(f"[LEAK {corner.upper()} {temp:3d}C {vdd}V] stby={r['p_stby_uW']} uW | sleep={r['p_sleep_uW']} uW ({r['reduction_x']}x lower) | VVSS={r['vvss_sleep_mV']} mV")
    with open(os.path.join(OUT_RES, "spad_full_32_sleep_leakage.json"), "w") as f:
        json.dump(rows, f, indent=2)

if __name__ == "__main__":
    main()
