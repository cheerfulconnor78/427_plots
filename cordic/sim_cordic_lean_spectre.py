#!/usr/bin/env python3
"""
True Cadence Spectre (+aps +mt=8, SPICE-accurate — NOT FastSPICE) Post-PEX Verification
of CORDICLIB/cordic_lean_flat (173.40 x 42.20 um, M6 max / M7=0, 0 DRC, no-VC LVS CORRECT):
  - Single 1.00 GHz (T_CLK = 1.00 ns) synchronous clock with 1-of-3 cycle EN pulse (ZERO CDC!)
  - Tests all 3 modes back-to-back: ROT_45_DEG, VEC_1_1 (double-step gain), SQRT_0_5625 (double-step hyp gain)
  - Measures TT 1.0 V 25 C quiescent leakage (uW), active power (mW), and energy/op (pJ)
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

PDIR    = Path("/tmp/cordic_lean_verify/pex_flat")
OUT_DIR = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/cordic_lean")
PEX_NET = PDIR / "cordic_lean_flat.pex.netlist"
MODELS  = "/afs/umich.edu/class/eecs427/tsmc/tsmc65/rf1p9m6x1z1u/models/spectre/crn65gplus_2d5_lk_v1d0.scs"
SPECTRE = "/usr/caen/spectre-24.10.371/tools/bin/spectre"


def get_ports():
    txt = PEX_NET.read_text()
    m = re.search(r"^\.subckt\s+CORDIC_LEAN_FLAT\s+(.*?)(?=\n[^+])", txt, re.M | re.S | re.I)
    if not m:
        raise RuntimeError("Could not find .subckt CORDIC_LEAN_FLAT in PEX netlist!")
    return re.sub(r"\n\+\s*", " ", m.group(1)).split()


def pwl_str(events, vdd=1.0, tr=0.03):
    pts = []
    prev_v = None
    for t, bit in events:
        v = vdd if bit else 0.0
        if prev_v is None:
            pts.append(f"{t:.4f}n {v:.4f}")
        elif v != prev_v:
            pts.append(f"{max(0.0, t - tr/2):.4f}n {prev_v:.4f}")
            pts.append(f"{t + tr/2:.4f}n {v:.4f}")
        prev_v = v
    return "PWL(" + " ".join(pts) + ")"


def parse_spectre_meas(path):
    """Parse Spectre .measure / .mt0 key=val or tabular output into lowercase dict."""
    txt = path.read_text()
    out = {}
    # Case 1: Spectre native .measure (name = value)
    for m in re.finditer(r"^\s*([A-Za-z0-9_]+)\s*=\s*([+-]?[0-9.eE+-]+)", txt, re.M):
        try:
            out[m.group(1).lower()] = float(m.group(2))
        except ValueError:
            pass
    if out:
        return out
    # Case 2: HSPICE .mt0 tabular format
    lines = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith(("$", "*"))]
    toks = []
    for l in lines:
        if l.upper().startswith(".TITLE"):
            continue
        toks.extend(l.split())
    idx = next((i for i, t in enumerate(toks) if t.lower() == "alter#"), None)
    if idx is not None:
        names = toks[:idx + 1]
        vals = toks[idx + 1:idx + 1 + len(names)]
        for k, v in zip(names, vals):
            try:
                out[k.lower()] = float(v)
            except ValueError:
                out[k.lower()] = v
    return out


def signed16(x):
    return x - 65536 if x >= 32768 else x


def run_spectre(scs_path, tag):
    t0 = time.time()
    cmd = f"cd {PDIR} && {SPECTRE} +aps=moderate +mt=8 -format psfxl -raw {tag}.raw +log {tag}.log {scs_path}"
    r = subprocess.run(["bash", "-lc", cmd], capture_output=True, text=True)
    dt = time.time() - t0
    if r.returncode != 0:
        print(f"  SPECTRE FAILED (rc={r.returncode}, {dt:.1f}s)!")
        logp = PDIR / f"{tag}.log"
        if logp.exists():
            print("\n".join(logp.read_text().splitlines()[-30:]))
        else:
            print(r.stderr[-1000:], r.stdout[-1000:])
        sys.exit(1)
    # Locate measurement file (.measure or .mt0)
    mfile = None
    for cand in [PDIR / f"{scs_path.stem}.measure", PDIR / f"{scs_path.stem}.mt0", PDIR / f"{tag}.raw" / "tran.measure"]:
        if cand.exists():
            mfile = cand
            break
    if mfile is None:
        # Fallback: glob in PDIR
        cands = list(PDIR.glob(f"{scs_path.stem}*.m*"))
        mfile = cands[0] if cands else None
    if mfile is None:
        print("  ERROR: No Spectre measurement file found! Listing PDIR:")
        print([p.name for p in PDIR.iterdir()])
        sys.exit(1)
    return parse_spectre_meas(mfile), dt


def run_leakage(vdd=1.0):
    ports = get_ports()
    in_sigs = ["CLK", "RST", "EN", "VR", "sqrt_mode", "input_valid", "output_ready"] + \
              [f"x_or_z_input<{b}>" for b in range(16)] + [f"y_input<{b}>" for b in range(16)]
    out_sigs = ["IN_READY", "OUT_VALID", "NX_F", "NY_F", "NZ_F"] + \
               [f"X_OUT<{b}>" for b in range(16)] + [f"YZ_OUT<{b}>" for b in range(16)]
    scs_path = PDIR / "tb_flat_spectre_leak.scs"
    lines = [
        "// True Spectre Post-PEX Quiescent Leakage of CORDICLIB/cordic_lean_flat (TT 1.0 V, 25 C)",
        "simulator lang=spectre",
        "global 0",
        f'include "{MODELS}" section=tt',
        f'include "{MODELS}" section=tt_dio',
        "myOpts options temp=25 tnom=25",
        "",
        "simulator lang=spice",
        f'.include "{PEX_NET}"',
        f"VVDD VDD! 0 DC {vdd:.4f}",
        "VVSS VSS! 0 DC 0",
    ]
    for s in in_sigs:
        sname = "V_" + re.sub(r"[^A-Za-z0-9_]", "_", s)
        lines.append(f"{sname} {s} 0 DC 0")
    canon = {"vdd!": "VDD!", "vss!": "VSS!"}
    for k in in_sigs + out_sigs:
        canon[k.lower()] = k
    lines.append("XDUT " + " ".join(canon[p.lower()] for p in ports) + " CORDIC_LEAN_FLAT")
    lines.append(".tran 0.1n 20n")
    lines.append(".meas tran i_leak AVG I(VVDD) FROM=10n TO=20n")
    lines.append(f".meas tran p_leak_uw PARAM='-i_leak*{vdd}*1e6'")
    lines.append(".end")
    scs_path.write_text("\n".join(lines) + "\n")

    print("=== 1. Running True Spectre (+aps +mt=8) Post-PEX Leakage ===", flush=True)
    m, dt = run_spectre(scs_path, "spectre_leak")
    p_uw = m.get("p_leak_uw", 0.0)
    print(f"  Done in {dt:.1f}s! Quiescent Leakage (TT 1.0 V, 25 C) = {p_uw:.3f} uW", flush=True)
    return round(p_uw, 3), round(dt, 1)


def run_1ghz_mc3(vdd=1.0):
    ports = get_ports()
    t_clk = 1.0  # Single 1.00 GHz clock (ZERO CDC!)
    M = 3        # 1-of-3 synchronous EN pulse
    tests = [
        {"name": "ROT_45_DEG",  "launch": 4,   "ticks": 14, "vr": 0, "sqrt": 0, "xz": 0x0C91, "y": 0x0000, "exp_x": 0x0B50, "exp_yz": 0x0B50, "tol": 8},
        {"name": "VEC_1_1",     "launch": 49,  "ticks": 24, "vr": 1, "sqrt": 0, "xz": 0x1000, "y": 0x1000, "exp_x": 0x16A1, "exp_yz": 0x0C91, "tol": 8},
        {"name": "SQRT_0_5625", "launch": 124, "ticks": 28, "vr": 0, "sqrt": 1, "xz": 0x0900, "y": 0x0000, "exp_x": 0x0C00, "exp_yz": 0x0000, "tol": 12},
    ]
    n_cyc = 214
    ev = {k: [(0.0, 0)] for k in ["RST", "EN", "VR", "sqrt_mode", "input_valid", "output_ready"]}
    for b in range(16):
        ev[f"x_or_z_input<{b}>"] = [(0.0, 0)]
        ev[f"y_input<{b}>"] = [(0.0, 0)]

    ev["RST"] = [(0.0, 1), (3.0 * t_clk, 0)]
    for c in range(4, n_cyc, M):
        ev["EN"].append((c * t_clk, 1))
        ev["EN"].append(((c + 1) * t_clk, 0))

    for td in tests:
        c0 = td["launch"]
        ev["VR"].append((c0 * t_clk, td["vr"]))
        ev["sqrt_mode"].append((c0 * t_clk, td["sqrt"]))
        for b in range(16):
            ev[f"x_or_z_input<{b}>"].append((c0 * t_clk, (td["xz"] >> b) & 1))
            ev[f"y_input<{b}>"].append((c0 * t_clk, (td["y"] >> b) & 1))
        ev["input_valid"].append((c0 * t_clk, 1))
        ev["input_valid"].append(((c0 + 1) * t_clk, 0))
        c_done = c0 + (td["ticks"] - 1) * M + 1
        c_acc = c_done + 2
        td["c_sample"] = c_done
        ev["output_ready"].append((c_acc * t_clk, 1))
        ev["output_ready"].append(((c_acc + 1) * t_clk, 0))

    scs_path = PDIR / "tb_flat_spectre_1ghz_mc3.scs"
    lines = [
        "// True Cadence Spectre (+aps +mt=8) Post-PEX Verification of CORDICLIB/cordic_lean_flat",
        "// Single 1.00 GHz clock (T=1.00 ns) with 1-of-3 synchronous EN pulse (ZERO CDC)",
        "simulator lang=spectre",
        "global 0",
        f'include "{MODELS}" section=tt',
        f'include "{MODELS}" section=tt_dio',
        "myOpts options temp=25 tnom=25",
        "",
        "simulator lang=spice",
        f'.include "{PEX_NET}"',
        f"VVDD VDD! 0 DC {vdd:.4f}",
        "VVSS VSS! 0 DC 0",
        f"VCLK CLK 0 PULSE(0 {vdd:.4f} {0.5*t_clk:.4f}n 0.025n 0.025n {0.5*t_clk-0.025:.4f}n {t_clk:.4f}n)",
    ]
    for sig, evlist in ev.items():
        sname = "V_" + re.sub(r"[^A-Za-z0-9_]", "_", sig)
        lines.append(f"{sname} {sig} 0 {pwl_str(evlist, vdd=vdd)}")
    out_sigs = ["IN_READY", "OUT_VALID", "NX_F", "NY_F", "NZ_F"] + \
               [f"X_OUT<{b}>" for b in range(16)] + [f"YZ_OUT<{b}>" for b in range(16)]
    for idx, osig in enumerate(out_sigs):
        lines.append(f"CL_{idx} {osig} 0 10f")
    canon = {"vdd!": "VDD!", "vss!": "VSS!", "clk": "CLK"}
    for k in list(ev.keys()) + out_sigs:
        canon[k.lower()] = k
    lines.append("XDUT " + " ".join(canon[p.lower()] for p in ports) + " CORDIC_LEAN_FLAT")
    lines.append(f".tran 0.02n {n_cyc * t_clk:.3f}n")
    lines.append(".meas tran i_avg_all AVG I(VVDD) FROM=4n TO=210n")
    lines.append(f".meas tran p_avg_mw PARAM='-i_avg_all*{vdd}*1e3'")
    # Per-mode energy measurements
    lines.append(".meas tran i_rot  AVG I(VVDD) FROM=4n   TO=46n")
    lines.append(".meas tran i_vec  AVG I(VVDD) FROM=49n  TO=121n")
    lines.append(".meas tran i_sqrt AVG I(VVDD) FROM=124n TO=208n")
    lines.append(f".meas tran e_rot_pj  PARAM='-i_rot*{vdd}*42e-9*1e12'")
    lines.append(f".meas tran e_vec_pj  PARAM='-i_vec*{vdd}*72e-9*1e12'")
    lines.append(f".meas tran e_sqrt_pj PARAM='-i_sqrt*{vdd}*84e-9*1e12'")
    for ti, td in enumerate(tests):
        t_s = (td["c_sample"] + 0.45) * t_clk
        lines.append(f".meas tran t{ti}_ov FIND V(OUT_VALID) AT={t_s:.4f}n")
        for b in range(16):
            lines.append(f".meas tran t{ti}_x{b}  FIND V(X_OUT<{b}>)  AT={t_s:.4f}n")
            lines.append(f".meas tran t{ti}_yz{b} FIND V(YZ_OUT<{b}>) AT={t_s:.4f}n")
    lines.append(".end")
    scs_path.write_text("\n".join(lines) + "\n")

    print("=== 2. Running True Spectre (+aps +mt=8) Post-PEX 3-Mode @ 1.00 GHz (1-of-3 EN, ZERO CDC) ===", flush=True)
    m, dt = run_spectre(scs_path, "spectre_1ghz_mc3")
    pmw = m.get("p_avg_mw", 0.0)
    print(f"  Done in {dt:.1f}s! Active Power = {pmw:.3f} mW | E_rot = {m.get('e_rot_pj',0):.2f} pJ | E_vec = {m.get('e_vec_pj',0):.2f} pJ | E_sqrt = {m.get('e_sqrt_pj',0):.2f} pJ", flush=True)

    results = []
    all_pass = True
    for ti, td in enumerate(tests):
        ov = m.get(f"t{ti}_ov", -1)
        xv = sum((1 << b) for b in range(16) if m.get(f"t{ti}_x{b}", 0) > 0.5)
        yz = sum((1 << b) for b in range(16) if m.get(f"t{ti}_yz{b}", 0) > 0.5)
        ex = abs(signed16(xv) - signed16(td["exp_x"]))
        eyz = abs(signed16(yz) - signed16(td["exp_yz"]))
        ok = (ov > 0.5) and (ex <= td["tol"]) and (eyz <= td["tol"])
        all_pass = all_pass and ok
        print(f"  [{td['name']:11s}] OV={ov:.3f}V X=0x{xv:04X} (exp 0x{td['exp_x']:04X}, err={ex} LSB) YZ=0x{yz:04X} (exp 0x{td['exp_yz']:04X}, err={eyz} LSB) -> {'PASS' if ok else 'FAIL'}", flush=True)
        results.append({"name": td["name"], "ov_v": round(ov, 4), "x_hex": f"0x{xv:04X}", "yz_hex": f"0x{yz:04X}", "err_x_lsb": ex, "err_yz_lsb": eyz, "pass": ok})

    return {
        "simulator": "Cadence Spectre 24.10 (+aps +mt=8 -errpreset=moderate, true SPICE)",
        "t_clk_ns": 1.0,
        "freq_ghz": 1.0,
        "en_stride": 3,
        "vdd": vdd,
        "runtime_s": round(dt, 1),
        "p_active_mw": round(pmw, 3),
        "e_rot_pj": round(m.get("e_rot_pj", 0.0), 2),
        "e_vec_pj": round(m.get("e_vec_pj", 0.0), 2),
        "e_sqrt_pj": round(m.get("e_sqrt_pj", 0.0), 2),
        "all_pass": all_pass,
        "tests": results,
    }


def main():
    p_leak_uw, leak_dt = run_leakage(1.0)
    res = run_1ghz_mc3(1.0)
    out = {
        "cell": "CORDICLIB/cordic_lean_flat",
        "die_um": [173.4, 42.2],
        "area_um2": 7317.48,
        "max_metal": "M6 (M7=0)",
        "corner": "TT_1p0V_25C",
        "p_leak_uw": p_leak_uw,
        "leak_runtime_s": leak_dt,
        "spectre_1ghz_mc3": res,
    }
    out_path = OUT_DIR / "cordic_lean_flat_spectre_pex_metrics.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
