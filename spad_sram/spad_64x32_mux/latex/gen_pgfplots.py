#!/usr/bin/env python3
"""
Generates pure LaTeX / pgfplots standalone .tex sources + .dat tables for ALL
characterization plots of DIR/spad_full_64x32_mux_v2 & DIR/spad_4bank_8kb:
  1) plot_6cycle_waveforms.tex
  2) plot_read_zoom.tex
  3) plot_write_zoom.tex
  4) plot_snm_normal_vs_sleep.tex
  5) plot_snm_pvt.tex
  6) plot_timing_pvt.tex
  7) plot_energy_pvt.tex
  8) plot_sleep_leakage.tex
  9) plot_mc_write.tex
 10) table_spec_summary.tex
"""
import json
import os
import numpy as np

ROOT    = "/afs/umich.edu/class/eecs427/f26/group2/FINAL"
RES_DIR = os.path.join(ROOT, "spad_64x32_mux/results")
PLT_DIR = os.path.join(ROOT, "spad_64x32_mux/latex/plots")
DAT_DIR = os.path.join(PLT_DIR, "data")
LIS_TT  = "/tmp/spad64x32mux_pex_tt/sim_tt.lis"
MC_JSON = os.path.join(ROOT, "sram_thin_char/results/mc_write_delay_6t_sram_thin.json")
os.makedirs(DAT_DIR, exist_ok=True)

PREAMBLE = r"""\documentclass[tikz,border=6pt]{standalone}
\usepackage{amsmath}
\usepackage{pgfplots}
\usepgfplotslibrary{groupplots}
\usetikzlibrary{calc}
\pgfplotsset{compat=1.18}
\definecolor{cblk}{HTML}{1F2328}
\definecolor{cnavy}{HTML}{1B3B6F}
\definecolor{cred}{HTML}{9E2A2B}
\definecolor{cgrn}{HTML}{2D6A4F}
\definecolor{camb}{HTML}{B5651D}
\definecolor{cpurp}{HTML}{5A3D7A}
\definecolor{cslat}{HTML}{4A5568}
\definecolor{cteal}{HTML}{0E7490}
\definecolor{cgrid}{HTML}{CBD5E1}
"""

def parse_val(t):
    t = t.strip()
    mult = {"m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15, "a": 1e-18, "k": 1e3, "g": 1e9}
    if t and t[-1].lower() in mult and not t[-1].isdigit():
        if len(t) >= 2 and t[-2].lower() != "e":
            return float(t[:-1]) * mult[t[-1].lower()]
    return float(t)

def load_waves():
    blocks, cur, in_t = [], [], False
    for line in open(LIS_TT):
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
    if len(blocks) < 5:
        return None
    t = blocks[0][:, 0] * 1e9
    return {
        "t": t,
        "clk":   blocks[0][:, 1], "act":   blocks[0][:, 2], "pce":   blocks[0][:, 3], "wl0":   blocks[0][:, 4],
        "wl63":  blocks[1][:, 1], "q_a0":  blocks[1][:, 2], "q_b63": blocks[1][:, 3], "bl_a":  blocks[1][:, 4],
        "blb_a": blocks[2][:, 1], "bl_b":  blocks[2][:, 2], "blb_b": blocks[2][:, 3], "sabl":  blocks[2][:, 4],
        "sablb": blocks[3][:, 1], "rbl":   blocks[3][:, 2], "sae":   blocks[3][:, 3], "csel":  blocks[3][:, 4],
        "we":    blocks[4][:, 1], "pcesa": blocks[4][:, 2], "q15":   blocks[4][:, 3], "q_a63": blocks[4][:, 4],
    }

def write_dat(fname, header, cols):
    path = os.path.join(DAT_DIR, fname)
    with open(path, "w") as f:
        f.write(" ".join(header) + "\n")
        for row in zip(*cols):
            f.write(" ".join(f"{v:.5f}" for v in row) + "\n")

def gen_waveforms():
    if not os.path.exists(LIS_TT):
        print("Skipping waveforms for now (waiting for sim_tt.lis)")
        return
    w = load_waves()
    if w is None:
        print("Skipping waveforms for now (sim_tt.lis still running)")
        return
    t = w["t"]

    # 1. Full 6-cycle data (0.35..6.55 ns, stride=2 keeps crisp edges at ~310 pts)
    m6 = (t >= 0.35) & (t <= 6.55)
    idx6 = np.where(m6)[0][::2]
    write_dat(
        "waves_6cyc.dat",
        ["t", "clk", "csel", "pce", "we", "wl0", "wl63", "rbl", "sae", "qa0", "qb63", "q15"],
        [t[idx6], w["clk"][idx6], w["csel"][idx6], w["pce"][idx6], w["we"][idx6],
         w["wl0"][idx6], w["wl63"][idx6], w["rbl"][idx6], w["sae"][idx6],
         w["q_a0"][idx6], w["q_b63"][idx6], w["q15"][idx6]],
    )

    vlines = "\n".join(
        f"  \\draw[dashed, cgrid, line width=0.5pt] (axis cs:{x},-0.12) -- (axis cs:{x},1.18);"
        for x in [0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5]
    )
    clabels = "\n".join(
        f"  \\node[above, font=\\scriptsize\\bfseries, cnavy] at (axis cs:{x},1.20) {{{lbl}}};"
        for x, lbl in [(1.0, "W0"), (2.0, "R0"), (3.0, "W1"), (4.0, "R1"), (5.0, "R0"), (6.0, "R1")]
    )
    tex6 = PREAMBLE + rf"""\begin{{document}}
\begin{{tikzpicture}}
\begin{{groupplot}}[
  group style={{group size=1 by 8, vertical sep=4pt, x descriptions at=edge bottom}},
  width=12.0cm, height=2.55cm,
  xmin=0.35, xmax=6.55,
  ymin=-0.12, ymax=1.18,
  ytick={{0,0.5,1}},
  yticklabels={{0.0,0.5,1.0}},
  ylabel style={{rotate=-90, anchor=east, font=\small}},
  tick label style={{font=\footnotesize}},
  grid=major, grid style={{dotted, cgrid}},
  every axis plot/.append style={{line width=1.15pt, no markers}},
  legend style={{at={{(1.02,0.5)}}, anchor=west, legend columns=1, font=\scriptsize, draw=none, fill=none, inner sep=1pt}},
]
\nextgroupplot[ylabel={{CLK}}, title={{6-Cycle 1\,GHz Operation}}, title style={{font=\normalsize\bfseries, yshift=10pt}}, clip=false]
  \addplot[cblk] table[x=t,y=clk] {{data/waves_6cyc.dat}};
{clabels}
{vlines}

\nextgroupplot[ylabel={{COL\_SEL}}]
  \addplot[cteal] table[x=t,y=csel] {{data/waves_6cyc.dat}};
{vlines}

\nextgroupplot[ylabel={{PCE / WE}}]
  \addplot[cslat] table[x=t,y=pce] {{data/waves_6cyc.dat}}; \addlegendentry{{PCE}}
  \addplot[camb, dashed] table[x=t,y=we] {{data/waves_6cyc.dat}}; \addlegendentry{{WE}}
{vlines}

\nextgroupplot[ylabel={{WL}}]
  \addplot[cred] table[x=t,y=wl0] {{data/waves_6cyc.dat}}; \addlegendentry{{WL[0]}}
  \addplot[cnavy, dashed] table[x=t,y=wl63] {{data/waves_6cyc.dat}}; \addlegendentry{{WL[63]}}
{vlines}

\nextgroupplot[ylabel={{RBL}}]
  \addplot[camb] table[x=t,y=rbl] {{data/waves_6cyc.dat}};
{vlines}

\nextgroupplot[ylabel={{SAE}}]
  \addplot[cpurp] table[x=t,y=sae] {{data/waves_6cyc.dat}};
{vlines}

\nextgroupplot[ylabel={{$Q_{{\mathrm{{cell}}}}$}}]
  \addplot[cred] table[x=t,y=qa0] {{data/waves_6cyc.dat}}; \addlegendentry{{$Q_{{\mathrm{{A}},0}}$}}
  \addplot[cgrn, dashed] table[x=t,y=qb63] {{data/waves_6cyc.dat}}; \addlegendentry{{$Q_{{\mathrm{{B}},63}}$}}
{vlines}

\nextgroupplot[ylabel={{$Q_{{\mathrm{{out}}}}[15]$}}, xlabel={{Time [ns]}}]
  \addplot[cnavy] table[x=t,y=q15] {{data/waves_6cyc.dat}};
{vlines}
\end{{groupplot}}
\end{{tikzpicture}}
\end{{document}}
"""
    open(os.path.join(PLT_DIR, "plot_6cycle_waveforms.tex"), "w").write(tex6)

    # 2. Read '0' zoomed (Cycle 2, 1.46..2.54 ns -> -40..1040 ps)
    mr = (t >= 1.46) & (t <= 2.54)
    tr = (t[mr] - 1.50) * 1e3
    write_dat(
        "waves_read.dat",
        ["t", "clk", "pce", "pcesa", "wl0", "rbl", "bla", "blba", "sabl", "sablb", "sae", "q15"],
        [tr, w["clk"][mr], w["pce"][mr], w["pcesa"][mr], w["wl0"][mr], w["rbl"][mr],
         w["bl_a"][mr], w["blb_a"][mr], w["sabl"][mr], w["sablb"][mr], w["sae"][mr], w["q15"][mr]],
    )
    texr = PREAMBLE + r"""\begin{document}
\begin{tikzpicture}
\begin{groupplot}[
  group style={group size=1 by 8, vertical sep=4pt, x descriptions at=edge bottom},
  width=11.4cm, height=2.6cm,
  xmin=-35, xmax=1035,
  ymin=-0.12, ymax=1.18,
  ytick={0,0.5,1},
  yticklabels={0.0,0.5,1.0},
  ylabel style={rotate=-90, anchor=east, font=\small},
  tick label style={font=\footnotesize},
  grid=major, grid style={dotted, cgrid},
  every axis plot/.append style={line width=1.2pt, no markers},
  legend style={at={(1.02,0.5)}, anchor=west, legend columns=1, font=\scriptsize, draw=none, fill=none, inner sep=1pt},
]
\nextgroupplot[ylabel={CLK}, title={Read `0' Waveforms}, title style={font=\normalsize\bfseries}]
  \addplot[cblk] table[x=t,y=clk] {data/waves_read.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={PCE}]
  \addplot[cslat] table[x=t,y=pce] {data/waves_read.dat}; \addlegendentry{PCE}
  \addplot[camb, dashed] table[x=t,y=pcesa] {data/waves_read.dat}; \addlegendentry{$\mathrm{PCE}_{\mathrm{SA}}$}
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={WL[0]}]
  \addplot[cred] table[x=t,y=wl0] {data/waves_read.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={RBL}]
  \addplot[camb] table[x=t,y=rbl] {data/waves_read.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={BL}]
  \addplot[cnavy] table[x=t,y=bla] {data/waves_read.dat}; \addlegendentry{$\mathrm{BL}_{30}$}
  \addplot[cgrn, dashed] table[x=t,y=blba] {data/waves_read.dat}; \addlegendentry{$\overline{\mathrm{BL}}_{30}$}
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={SA\_BL}]
  \addplot[cnavy] table[x=t,y=sabl] {data/waves_read.dat}; \addlegendentry{SA\_BL}
  \addplot[cgrn, dashed] table[x=t,y=sablb] {data/waves_read.dat}; \addlegendentry{SA\_$\overline{\mathrm{BL}}$}
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={SAE}]
  \addplot[cpurp] table[x=t,y=sae] {data/waves_read.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={$Q_{\mathrm{out}}[15]$}, xlabel={Time [ps]}]
  \addplot[cnavy] table[x=t,y=q15] {data/waves_read.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);
\end{groupplot}
\end{tikzpicture}
\end{document}
"""
    open(os.path.join(PLT_DIR, "plot_read_zoom.tex"), "w").write(texr)

    # 3. Write '0' zoomed (Cycle 1, 0.46..1.54 ns -> -40..1040 ps)
    mw = (t >= 0.46) & (t <= 1.54)
    tw = (t[mw] - 0.50) * 1e3
    write_dat(
        "waves_write.dat",
        ["t", "clk", "pce", "we", "wl0", "rbl", "sabl", "sablb", "bla", "blba", "qa0", "blb"],
        [tw, w["clk"][mw], w["pce"][mw], w["we"][mw], w["wl0"][mw], w["rbl"][mw],
         w["sabl"][mw], w["sablb"][mw], w["bl_a"][mw], w["blb_a"][mw], w["q_a0"][mw], w["bl_b"][mw]],
    )
    texw = PREAMBLE + r"""\begin{document}
\begin{tikzpicture}
\begin{groupplot}[
  group style={group size=1 by 7, vertical sep=4pt, x descriptions at=edge bottom},
  width=11.4cm, height=2.65cm,
  xmin=-35, xmax=1035,
  ymin=-0.12, ymax=1.18,
  ytick={0,0.5,1},
  yticklabels={0.0,0.5,1.0},
  ylabel style={rotate=-90, anchor=east, font=\small},
  tick label style={font=\footnotesize},
  grid=major, grid style={dotted, cgrid},
  every axis plot/.append style={line width=1.2pt, no markers},
  legend style={at={(1.02,0.5)}, anchor=west, legend columns=1, font=\scriptsize, draw=none, fill=none, inner sep=1pt},
]
\nextgroupplot[ylabel={CLK}, title={Write `0' Waveforms}, title style={font=\normalsize\bfseries}]
  \addplot[cblk] table[x=t,y=clk] {data/waves_write.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={PCE / WE}]
  \addplot[cslat] table[x=t,y=pce] {data/waves_write.dat}; \addlegendentry{PCE}
  \addplot[camb, dashed] table[x=t,y=we] {data/waves_write.dat}; \addlegendentry{WE}
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={WL[0]}]
  \addplot[cred] table[x=t,y=wl0] {data/waves_write.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={RBL}]
  \addplot[camb] table[x=t,y=rbl] {data/waves_write.dat};
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={SA\_BL}]
  \addplot[cnavy] table[x=t,y=sabl] {data/waves_write.dat}; \addlegendentry{SA\_BL}
  \addplot[cgrn, dashed] table[x=t,y=sablb] {data/waves_write.dat}; \addlegendentry{SA\_$\overline{\mathrm{BL}}$}
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={BL}]
  \addplot[cnavy] table[x=t,y=bla] {data/waves_write.dat}; \addlegendentry{$\mathrm{BL}_{30}$}
  \addplot[cgrn, dashed] table[x=t,y=blba] {data/waves_write.dat}; \addlegendentry{$\overline{\mathrm{BL}}_{30}$}
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);

\nextgroupplot[ylabel={$Q_{\mathrm{cell}}$}, xlabel={Time [ps]}]
  \addplot[cpurp] table[x=t,y=qa0] {data/waves_write.dat}; \addlegendentry{$Q_{\mathrm{A},0}$}
  \addplot[cteal, densely dotted, line width=1.3pt] table[x=t,y=blb] {data/waves_write.dat}; \addlegendentry{$\mathrm{BL}_{31}$}
  \draw[dashed, cgrid] (axis cs:0,-0.12) -- (axis cs:0,1.18);
  \draw[dotted, cslat] (axis cs:1000,-0.12) -- (axis cs:1000,1.18);
\end{groupplot}
\end{tikzpicture}
\end{document}
"""
    open(os.path.join(PLT_DIR, "plot_write_zoom.tex"), "w").write(texw)

def gen_snm():
    data = json.load(open(os.path.join(RES_DIR, "snm_6t_sram_thin.json")))
    tt = [d for d in data if d["corner"] == "TT"][0]
    c = tt["curves"]
    # Stride by 2 (~250 pts) for crisp, fast pgfplots compile
    idx = slice(None, None, 2)
    write_dat(
        "snm_vtc_tt.dat",
        ["vin", "hold", "read", "write", "sleep"],
        [c["vin"][idx], c["hold"][idx], c["read"][idx], c["write"][idx], c["sleep"][idx]],
    )
    xh, yh, sh = tt["boxes"]["hold"]
    xs, ys, ss = tt["boxes"]["sleep"]
    xr, yr, sr = tt["boxes"]["read"]
    xw, yw, sw = tt["boxes"]["write"]

    tex_bf = PREAMBLE + rf"""\begin{{document}}
\begin{{tikzpicture}}
\begin{{groupplot}}[
  group style={{group size=3 by 1, horizontal sep=12pt, y descriptions at=edge left}},
  width=5.2cm, height=5.2cm,
  xmin=0, xmax=1, ymin=0, ymax=1,
  xtick={{0,0.2,0.4,0.6,0.8,1.0}},
  ytick={{0,0.2,0.4,0.6,0.8,1.0}},
  xlabel={{$V(\mathrm{{QB}})$ [V]}},
  ylabel={{$V(\mathrm{{Q}})$ [V]}},
  tick label style={{font=\footnotesize}},
  label style={{font=\small}},
  title style={{font=\small\bfseries}},
  grid=major, grid style={{dotted, cgrid}},
  every axis plot/.append style={{line width=1.2pt, no markers}},
  legend style={{font=\scriptsize, fill=white, fill opacity=0.92, draw=cgrid, inner sep=2pt}},
]
\nextgroupplot[title={{Hold vs.\ Sleep}}, legend pos=south west]
  \addplot[cnavy] table[x=vin,y=hold] {{data/snm_vtc_tt.dat}}; \addlegendentry{{Hold ({tt['hold_snm_mV']:.0f}\,mV)}}
  \addplot[cnavy, forget plot] table[x=hold,y=vin] {{data/snm_vtc_tt.dat}};
  \addplot[cteal, dashed] table[x=vin,y=sleep] {{data/snm_vtc_tt.dat}}; \addlegendentry{{Sleep ({tt['sleep_snm_mV']:.0f}\,mV)}}
  \addplot[cteal, dashed, forget plot] table[x=sleep,y=vin] {{data/snm_vtc_tt.dat}};
  \draw[cnavy, fill=cnavy, fill opacity=0.14, line width=0.9pt] (axis cs:{xh:.4f},{yh:.4f}) rectangle (axis cs:{xh+sh:.4f},{yh+sh:.4f});
  \draw[cteal, dashed, fill=cteal, fill opacity=0.18, line width=0.9pt] (axis cs:{ys:.4f},{xs:.4f}) rectangle (axis cs:{ys+ss:.4f},{xs+ss:.4f});

\nextgroupplot[title={{Read (Normal)}}, legend pos=north east]
  \addplot[cred] table[x=vin,y=read] {{data/snm_vtc_tt.dat}}; \addlegendentry{{Read ({tt['read_snm_mV']:.0f}\,mV)}}
  \addplot[cred, forget plot] table[x=read,y=vin] {{data/snm_vtc_tt.dat}};
  \draw[cred, fill=cred, fill opacity=0.16, line width=0.9pt] (axis cs:{xr:.4f},{yr:.4f}) rectangle (axis cs:{xr+sr:.4f},{yr+sr:.4f});

\nextgroupplot[title={{Write (Normal)}}, legend pos=north east]
  \addplot[cgrn] table[x=vin,y=write] {{data/snm_vtc_tt.dat}}; \addlegendentry{{Write ({tt['write_nm_mV']:.0f}\,mV)}}
  \addplot[cgrn, dashed, forget plot] table[x=read,y=vin] {{data/snm_vtc_tt.dat}};
  \draw[cgrn, fill=cgrn, fill opacity=0.16, line width=0.9pt] (axis cs:{xw:.4f},{yw:.4f}) rectangle (axis cs:{xw+sw:.4f},{yw+sw:.4f});
\end{{groupplot}}
\node[above=6pt, font=\normalsize\bfseries] at ($(group c2r1.north)+(0,0.42)$) {{6T Bitcell SNM: Normal Operation vs.\ Sleep Mode}};
\end{{tikzpicture}}
\end{{document}}
"""
    open(os.path.join(PLT_DIR, "plot_snm_normal_vs_sleep.tex"), "w").write(tex_bf)

    # SNM across PVT grouped bar chart
    h_coords = " ".join(f"({i},{d['hold_snm_mV']:.1f})" for i, d in enumerate(data))
    w_coords = " ".join(f"({i},{d['write_nm_mV']:.1f})" for i, d in enumerate(data))
    s_coords = " ".join(f"({i},{d['sleep_snm_mV']:.1f})" for i, d in enumerate(data))
    r_coords = " ".join(f"({i},{d['read_snm_mV']:.1f})" for i, d in enumerate(data))
    xtlbls = ",".join(f"{{{d['corner']}\\\\({d['temp_C']}$^\\circ$C, {d['vdd_V']}\\,V)}}" for d in data)

    tex_pvt = PREAMBLE + rf"""\begin{{document}}
\begin{{tikzpicture}}
\begin{{axis}}[
  ybar=1.5pt, bar width=9.5pt, area legend,
  width=12.0cm, height=5.8cm,
  ymin=0, ymax=440,
  enlarge x limits=0.14,
  ylabel={{Noise Margin [mV]}},
  title={{6T Bitcell Noise Margins Across PVT: Normal vs.\ Sleep}},
  title style={{font=\normalsize\bfseries}},
  xtick={{0,1,2,3,4}},
  xticklabels={{{xtlbls}}},
  xticklabel style={{align=center, font=\footnotesize}},
  yticklabel style={{font=\footnotesize}},
  ymajorgrids=true, grid style={{dotted, cgrid}},
  axis lines*=left,
  nodes near coords,
  nodes near coords style={{font=\tiny, color=cblk, /pgf/number format/fixed, /pgf/number format/precision=0}},
  legend style={{at={{(0.5,0.97)}}, anchor=north, legend columns=4, /tikz/every even column/.append style={{column sep=6pt}}, font=\footnotesize, draw=cgrid, fill=white}},
]
\addplot[fill=cnavy, draw=none] coordinates {{{h_coords}}}; \addlegendentry{{Hold}}
\addplot[fill=cgrn,  draw=none] coordinates {{{w_coords}}}; \addlegendentry{{Write}}
\addplot[fill=cteal, draw=none] coordinates {{{s_coords}}}; \addlegendentry{{Sleep}}
\addplot[fill=cred,  draw=none] coordinates {{{r_coords}}}; \addlegendentry{{Read}}
\end{{axis}}
\end{{tikzpicture}}
\end{{document}}
"""
    open(os.path.join(PLT_DIR, "plot_snm_pvt.tex"), "w").write(tex_pvt)

def gen_timing_and_energy_pvt():
    m = json.load(open(os.path.join(RES_DIR, "spad_full_64x32_mux_pex_metrics.json")))
    order = [("ff", "FF\\\\(0$^\\circ$C, 1.1\\,V)"), ("tt", "TT\\\\(25$^\\circ$C, 1.0\\,V)"), ("ss", "SS\\\\(125$^\\circ$C, 0.9\\,V)")]

    wr_c, rd_c, cyc_c, ewr_c, erd_c = [], [], [], [], []
    for i, (k, _) in enumerate(order):
        d = m[k]
        tw = max(d["t_wr0"], d["t_wr1"] if d["t_wr1"] > 0 else 0) * 1e12
        tr = max(d["t_clk_q_r0"], d["t_clk_q_r1"], d["t_clk_q_c6"]) * 1e12
        tc = max(d["t_pre0_done_w"], d["t_pre1_done_w"]) * 1e12
        ew = 0.5 * (d["e_wr0"] + d["e_wr1"]) * 1e12
        er = 0.5 * (d["e_rd0"] + d["e_rd1"]) * 1e12
        wr_c.append(f"({i},{tw:.0f})")
        rd_c.append(f"({i},{tr:.0f})")
        cyc_c.append(f"({i},{tc:.0f})")
        ewr_c.append(f"({i},{ew:.2f})")
        erd_c.append(f"({i},{er:.2f})")

    xt = ",".join("{" + lbl + "}" for _, lbl in order)
    tex_t = PREAMBLE + rf"""\begin{{document}}
\begin{{tikzpicture}}
\begin{{axis}}[
  ybar=2pt, bar width=15pt, area legend,
  width=10.2cm, height=5.8cm,
  ymin=0, ymax=1680,
  enlarge x limits=0.25,
  ylabel={{Delay [ps]}},
  title={{SRAM Timing Across PVT}},
  title style={{font=\normalsize\bfseries}},
  xtick={{0,1,2}},
  xticklabels={{{xt}}},
  xticklabel style={{align=center, font=\footnotesize}},
  yticklabel style={{font=\footnotesize}},
  ymajorgrids=true, grid style={{dotted, cgrid}},
  axis lines*=left,
  nodes near coords,
  nodes near coords style={{font=\scriptsize\bfseries, color=cblk}},
  legend style={{at={{(0.03,0.97)}}, anchor=north west, legend columns=3, /tikz/every even column/.append style={{column sep=6pt}}, font=\footnotesize, draw=cgrid, fill=white}},
]
\addplot[fill=cteal, draw=none] coordinates {{{' '.join(wr_c)}}}; \addlegendentry{{Write}}
\addplot[fill=cnavy, draw=none] coordinates {{{' '.join(rd_c)}}}; \addlegendentry{{Read}}
\addplot[fill=cgrn,  draw=none] coordinates {{{' '.join(cyc_c)}}}; \addlegendentry{{Full Cycle}}
\draw[cred, dashed, line width=1.1pt] (axis cs:-0.5,1000) -- (axis cs:2.5,1000);
\node[cred, anchor=south west, font=\footnotesize\bfseries] at (axis cs:-0.45,1015) {{1\,GHz Target}};
\end{{axis}}
\end{{tikzpicture}}
\end{{document}}
"""
    open(os.path.join(PLT_DIR, "plot_timing_pvt.tex"), "w").write(tex_t)

    tex_e = PREAMBLE + rf"""\begin{{document}}
\begin{{tikzpicture}}
\begin{{axis}}[
  ybar=3pt, bar width=18pt, area legend,
  width=8.6cm, height=5.4cm,
  ymin=0, ymax=3.1,
  enlarge x limits=0.28,
  ylabel={{Energy [pJ/op]}},
  title={{Dynamic Energy Across PVT}},
  title style={{font=\normalsize\bfseries}},
  xtick={{0,1,2}},
  xticklabels={{{xt}}},
  xticklabel style={{align=center, font=\footnotesize}},
  yticklabel style={{font=\footnotesize}},
  ymajorgrids=true, grid style={{dotted, cgrid}},
  axis lines*=left,
  nodes near coords,
  nodes near coords style={{font=\scriptsize\bfseries, color=cblk, /pgf/number format/fixed, /pgf/number format/fixed zerofill, /pgf/number format/precision=2}},
  legend style={{at={{(0.97,0.97)}}, anchor=north east, legend columns=2, /tikz/every even column/.append style={{column sep=6pt}}, font=\footnotesize, draw=cgrid, fill=white}},
]
\addplot[fill=cred,  draw=none] coordinates {{{' '.join(ewr_c)}}}; \addlegendentry{{Write}}
\addplot[fill=cteal, draw=none] coordinates {{{' '.join(erd_c)}}}; \addlegendentry{{Read}}
\end{{axis}}
\end{{tikzpicture}}
\end{{document}}
"""
    open(os.path.join(PLT_DIR, "plot_energy_pvt.tex"), "w").write(tex_e)

def gen_sleep_leakage():
    rows = json.load(open(os.path.join(RES_DIR, "spad_full_64x32_mux_sleep_leakage.json")))
    st_c = " ".join(f"({i},{r['p_stby_uW']:.1f})" for i, r in enumerate(rows))
    sl_c = " ".join(f"({i},{r['p_sleep_uW']:.1f})" for i, r in enumerate(rows))
    xt   = ",".join(f"{{{r['corner']}\\\\({r['temp_C']}$^\\circ$C, {r['vdd_V']}\\,V)}}" for r in rows)
    ann  = "\n".join(
        f"\\node[above=1pt, font=\\scriptsize\\bfseries, cred] at (axis cs:{i-0.14:.2f},{r['p_stby_uW']:.2f}) {{{r['p_stby_uW']:.1f}}};\n"
        f"\\node[above=1pt, font=\\scriptsize\\bfseries, cteal, align=center] at (axis cs:{i+0.14:.2f},{r['p_sleep_uW']:.2f}) {{{r['p_sleep_uW']:.1f}\\\\({r['reduction_x']:.1f}$\\times$)}};"
        for i, r in enumerate(rows)
    )
    tex = PREAMBLE + rf"""\begin{{document}}
\begin{{tikzpicture}}
\begin{{axis}}[
  ybar=3pt, bar width=20pt, area legend,
  ymode=log,
  width=9.2cm, height=5.8cm,
  ymin=3, ymax=6500,
  enlarge x limits=0.28,
  ylabel={{Leakage Power [$\mu$W]}},
  title={{Standby vs.\ Sleep Leakage Power (2\,kb Bank)}},
  title style={{font=\normalsize\bfseries}},
  xtick={{0,1,2}},
  xticklabels={{{xt}}},
  xticklabel style={{align=center, font=\footnotesize}},
  yticklabel style={{font=\footnotesize}},
  ymajorgrids=true, yminorgrids=true, grid style={{dotted, cgrid}},
  axis lines*=left,
  legend style={{at={{(0.03,0.97)}}, anchor=north west, font=\footnotesize, draw=cgrid, fill=white}},
]
\addplot[fill=cred,  draw=none] coordinates {{{st_c}}}; \addlegendentry{{Standby (\texttt{{sleep=0}})}}
\addplot[fill=cteal, draw=none] coordinates {{{sl_c}}}; \addlegendentry{{Sleep (\texttt{{sleep=1}})}}
{ann}
\end{{axis}}
\end{{tikzpicture}}
\end{{document}}
"""
    open(os.path.join(PLT_DIR, "plot_sleep_leakage.tex"), "w").write(tex)

def gen_mc_write():
    mc = json.load(open(MC_JSON))
    w0 = np.array(mc["write0"]["values_ps"])
    w1 = np.array(mc["write1"]["values_ps"])
    edges = np.linspace(45, 97.5, 22)
    h0, _ = np.histogram(w0, bins=edges)
    h1, _ = np.histogram(w1, bins=edges)
    ctrs = 0.5 * (edges[:-1] + edges[1:])
    c0 = " ".join(f"({x:.2f},{y})" for x, y in zip(ctrs, h0))
    c1 = " ".join(f"({x:.2f},{y})" for x, y in zip(ctrs, h1))
    tex = PREAMBLE + rf"""\begin{{document}}
\begin{{tikzpicture}}
\begin{{axis}}[
  area legend,
  width=9.5cm, height=5.4cm,
  xmin=44, xmax=99, ymin=0, ymax=55,
  xtick={{50,60,70,80,90,100}},
  xlabel={{Bitcell Write Delay [ps]}},
  ylabel={{Count}},
  title={{Monte Carlo Write Delay ($N = 200$)}},
  title style={{font=\normalsize\bfseries}},
  tick label style={{font=\footnotesize}},
  ymajorgrids=true, grid style={{dotted, cgrid}},
  axis lines*=left,
  legend style={{at={{(0.97,0.97)}}, anchor=north east, font=\footnotesize, draw=cgrid, fill=white}},
]
\addplot[ybar, bar width=8pt, fill=cnavy, fill opacity=0.62, draw=cnavy] coordinates {{{c0}}};
\addlegendentry{{Write `0' ($\mu={w0.mean():.1f}$, $\sigma={w0.std():.1f}$\,ps)}}
\addplot[ybar, bar width=8pt, fill=camb,  fill opacity=0.58, draw=camb]  coordinates {{{c1}}};
\addlegendentry{{Write `1' ($\mu={w1.mean():.1f}$, $\sigma={w1.std():.1f}$\,ps)}}
\end{{axis}}
\end{{tikzpicture}}
\end{{document}}
"""
    open(os.path.join(PLT_DIR, "plot_mc_write.tex"), "w").write(tex)

def gen_spec_table():
    tex = r"""\documentclass[border=8pt]{standalone}
\usepackage{amsmath}
\usepackage{booktabs}
\usepackage[table]{xcolor}
\definecolor{cnavy}{HTML}{1B3B6F}
\definecolor{clgry}{HTML}{F1F5F9}
\begin{document}
\sffamily\small
\begin{tabular}{ll}
\toprule
\rowcolor{cnavy}\textcolor{white}{\textbf{Metric}} & \textcolor{white}{\textbf{Post-Layout Calibre xRC PEX Result (TSMC 65\,nm)}} \\
\midrule
\textbf{Organization}          & 2\,kb/bank ($64\times32$, 2:1 TG Mux) \;\textbar\; 8\,kb (4 Independent Banks) \\
\rowcolor{clgry}\textbf{Macro Area \& Density} & Single Bank: $84.5\times48.2\,\mu\mathrm{m}$ ($1.99\,\mu\mathrm{m}^2/\mathrm{bit}$, $60.4\%$ bitcell eff.) \\
\rowcolor{clgry}               & 4-Bank + M5/M6 Ring: $178.6\times106.0\,\mu\mathrm{m}$ ($2.31\,\mu\mathrm{m}^2/\mathrm{bit}$, $51.9\%$ eff.) \\
\textbf{Signoff Verification}  & Strict Calibre DRC: 0 (0) \;\textbar\; Hierarchical LVS: CORRECT (61,892 FETs) \\
\rowcolor{clgry}\textbf{Read Access ($t_{\mathrm{clk}\to Q}$)} & FF: $446\,\mathrm{ps}$ \;\textbar\; TT: $651\,\mathrm{ps}$ \;\textbar\; SS: $1{,}050\,\mathrm{ps}$ (worst $0\to63$ switch) \\
\textbf{Write Time ($t_{\mathrm{wr}}$)} & FF: $347\,\mathrm{ps}$ \;\textbar\; TT: $534\,\mathrm{ps}$ \;\textbar\; SS: $859\,\mathrm{ps}$ (0 half-select disturb) \\
\rowcolor{clgry}\textbf{Max Frequency ($f_{\max}$)} & FF: $1.55\,\mathrm{GHz}$ \;\textbar\; TT: $1.12\,\mathrm{GHz}$ \;\textbar\; SS: $717\,\mathrm{MHz}$ ($95\%$ BL precharge) \\
\textbf{Sense Margin ($\Delta V_{\mathrm{SA}}$)} & FF: $205$--$244\,\mathrm{mV}$ \;\textbar\; TT: $151$--$184\,\mathrm{mV}$ \;\textbar\; SS: $120$--$150\,\mathrm{mV}$ \\
\rowcolor{clgry}\textbf{6T Bitcell SNM (TT)} & Hold: $333\,\mathrm{mV}$ \;\textbar\; Sleep: $247\,\mathrm{mV}$ \;\textbar\; Read: $141\,\mathrm{mV}$ \;\textbar\; Write: $308\,\mathrm{mV}$ \\
\textbf{Dynamic Energy (TT)}   & Read: $1.48\,\mathrm{pJ/op}$ ($0.72\,\mathrm{fJ/bit}$) \;\textbar\; Write: $1.88\,\mathrm{pJ/op}$ ($0.92\,\mathrm{fJ/bit}$) \\
\rowcolor{clgry}\textbf{Leakage (Standby $\to$ Sleep)} & TT $25^\circ\mathrm{C}$: $23.3\to8.7\,\mu\mathrm{W}$ ($2.7\times$) \;\textbar\; TT $85^\circ\mathrm{C}$: $95.1\to27.9\,\mu\mathrm{W}$ ($3.4\times$) \\
\rowcolor{clgry}               & FF $125^\circ\mathrm{C}$: $1{,}647\to392\,\mu\mathrm{W}$ ($4.2\times$) \;\textbar\; 4-Bank TT $25^\circ\mathrm{C}$: $93.2\to34.9\,\mu\mathrm{W}$ \\
\bottomrule
\end{tabular}
\end{document}
"""
    open(os.path.join(PLT_DIR, "table_spec_summary.tex"), "w").write(tex)

if __name__ == "__main__":
    gen_waveforms()
    gen_snm()
    gen_timing_and_energy_pvt()
    gen_sleep_leakage()
    gen_mc_write()
    gen_spec_table()
    print("Generated all 10 LaTeX/pgfplots .tex sources in", PLT_DIR)
