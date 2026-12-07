#!/usr/bin/env python3
"""Generate 11 clean, single-concept, zero-overlap TT-only LaTeX TikZ/PGFPlots for digCIM/CIM_clean."""
from pathlib import Path

PLOTS = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_clean/latex/plots")

HEADER = r"""\documentclass[tikz,border=6pt]{standalone}
\usepackage{amsmath}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\definecolor{cblk}{HTML}{1F2328}
\definecolor{cnavy}{HTML}{1B3B6F}
\definecolor{cred}{HTML}{9E2A2B}
\definecolor{cgrn}{HTML}{2D6A4F}
\definecolor{camb}{HTML}{B5651D}
\definecolor{cteal}{HTML}{0E7490}
\definecolor{cgray}{HTML}{64748B}
\definecolor{cgrid}{HTML}{CBD5E1}
\begin{document}
\begin{tikzpicture}
"""

FOOTER = r"""\end{tikzpicture}
\end{document}
"""

FILES = {}

# 1. Weight Load (Write-1: 0 -> 1, t = 0.5..3.5 ns)
FILES["plot_cim_write1_load.tex"] = HEADER + r"""\begin{axis}[
  width=10.5cm, height=5.4cm,
  xmin=0.6, xmax=3.4, xtick={0.8,1.2,1.6,2.0,2.4,2.8,3.2},
  ymin=-0.12, ymax=1.22, ytick={0,0.5,1.0},
  xlabel={Time [ns]},
  ylabel={Voltage [V]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={Post-PEX 2-Cycle Weight Load (\texttt{Write-1}: $W_1 = \texttt{0xFFFF}$)},
  title style={font=\small\bfseries, yshift=22pt},
  grid=major, grid style={dotted, cgrid},
  legend style={
    font=\footnotesize, at={(0.5,1.03)}, anchor=south,
    legend columns=4, draw=cgrid, fill=white,
    /tikz/every even column/.append style={column sep=8pt}
  },
  restrict x to domain=0.5:3.5,
]
  \addplot[cnavy, line width=1.4pt] table[x=t_ns, y=wl0] {data/cim_pex_wave.dat};
  \addlegendentry{$\mathrm{WL}\langle 0\rangle$ (LSB)}
  \addplot[cred, line width=1.4pt] table[x=t_ns, y=wl1] {data/cim_pex_wave.dat};
  \addlegendentry{$\mathrm{WL}\langle 1\rangle$ (MSB)}
  \addplot[cteal, dashed, line width=1.2pt] table[x=t_ns, y=blb1] {data/cim_pex_wave.dat};
  \addlegendentry{$\mathrm{BLB}\langle 1\rangle$}
  \addplot[cgrn, line width=1.6pt] table[x=t_ns, y=l1w0] {data/cim_pex_wave.dat};
  \addlegendentry{PEX $W_0$ (Lane 1)}
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:1.75,1.03) {Cycle 1 (LSB)};
  \node[font=\scriptsize\bfseries, cred, anchor=south] at (axis cs:2.75,1.03) {Cycle 2 (MSB)};
\end{axis}
""" + FOOTER

# 2. Weight Overwrite (Write-0: 1 -> 0, t = 17.6..20.4 ns)
FILES["plot_cim_write0_overwrite.tex"] = HEADER + r"""\begin{axis}[
  width=10.5cm, height=5.4cm,
  xmin=17.6, xmax=20.4, xtick={17.8,18.2,18.6,19.0,19.4,19.8,20.2},
  ymin=-0.12, ymax=1.22, ytick={0,0.5,1.0},
  xlabel={Time [ns]},
  ylabel={Voltage [V]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={Post-PEX Weight Overwrite (\texttt{Write-0}: Lane 1 $W_0\ 1{\to}0$, Zero Half-Select Disturb)},
  title style={font=\small\bfseries, yshift=22pt},
  grid=major, grid style={dotted, cgrid},
  legend style={
    font=\footnotesize, at={(0.5,1.03)}, anchor=south,
    legend columns=4, draw=cgrid, fill=white,
    /tikz/every even column/.append style={column sep=8pt}
  },
  restrict x to domain=17.5:20.5,
]
  \addplot[cnavy, line width=1.3pt] table[x=t_ns, y=wl0] {data/cim_pex_wave.dat};
  \addlegendentry{$\mathrm{WL}\langle 0\rangle$}
  \addplot[cteal, dashed, line width=1.2pt] table[x=t_ns, y=bl1] {data/cim_pex_wave.dat};
  \addlegendentry{$\mathrm{BL}\langle 1\rangle$}
  \addplot[cred, line width=1.7pt] table[x=t_ns, y=l1w0] {data/cim_pex_wave.dat};
  \addlegendentry{Lane 1 $W_0$ ($1{\to}0$)}
  \addplot[cgrn, dotted, line width=1.5pt] table[x=t_ns, y=l0w0] {data/cim_pex_wave.dat};
  \addlegendentry{Lane 0 $W_0$ (held $1$)}
  \node[font=\scriptsize\bfseries, cred, align=left, anchor=west] (flp) at (axis cs:19.20,0.46) {Flips $1{\to}0$ on $\mathrm{WL}\langle 0\rangle{\uparrow}$};
  \draw[cred, ->, line width=0.8pt] (flp.west) -- (axis cs:18.62,0.46);
  \node[font=\scriptsize, cgrn, anchor=south] at (axis cs:19.65,1.03) {Unselected bits undisturbed};
\end{axis}
""" + FOOTER

# 3. 8-Lane MAC Compute Output (OUT<6:0>, t = 4.0..30.0 ns)
FILES["plot_cim_compute_mac.tex"] = HEADER + r"""\begin{axis}[
  width=12.0cm, height=5.4cm,
  xmin=4.0, xmax=30.0, xtick={4,6,8,10,12,14,16,18,20,22,24,26,28,30},
  ymin=-6, ymax=92, ytick={0,18,36,54,72},
  xlabel={Time [ns]},
  ylabel={Dot-Product $\mathrm{OUT}\langle 6{:}0\rangle$ [dec]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={Post-PEX 8-Lane $2\mathrm{b}\times 2\mathrm{b}$ MAC Compute Output (13/13 Bit-Exact, $t_{\mathrm{worst}}=680.7\,\mathrm{ps}$, $F_{\max}=1.47\,\mathrm{GHz}$)},
  title style={font=\small\bfseries},
  grid=major, grid style={dotted, cgrid},
  restrict x to domain=3.8:30.2,
]
  \fill[camb!12] (axis cs:18.0,-6) rectangle (axis cs:20.1,92);
  \node[font=\scriptsize\bfseries, camb, anchor=north] at (axis cs:19.05,89) {Reload $W_2$};
  \addplot[cnavy, line width=1.35pt] table[x=t_ns, y=out_dec] {data/cim_pex_wave.dat};
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:5.95,73) {72};
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:7.60,2) {0};
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:9.75,26) {24};
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:11.75,50) {48};
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:13.85,68) {66};
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:15.85,65) {63};
  \node[font=\scriptsize\bfseries, cnavy, anchor=south] at (axis cs:17.40,2) {0};
  \node[font=\scriptsize\bfseries, cgrn, anchor=south] at (axis cs:22.40,38) {36};
  \node[font=\scriptsize\bfseries, cgrn, anchor=south] at (axis cs:24.35,10) {8};
  \node[font=\scriptsize\bfseries, cgrn, anchor=south] at (axis cs:26.35,30) {28};
  \node[font=\scriptsize\bfseries, cgrn, anchor=south] at (axis cs:28.35,18) {16};
  \node[font=\scriptsize\bfseries, cgrn, anchor=south] at (axis cs:29.75,3) {0};
\end{axis}
""" + FOOTER

# 4. Post-PEX Dynamic Supply Current I(VDD!) (t = 4.0..30.0 ns)
FILES["plot_cim_supply_current.tex"] = HEADER + r"""\begin{axis}[
  width=12.0cm, height=4.8cm,
  xmin=4.0, xmax=30.0, xtick={4,6,8,10,12,14,16,18,20,22,24,26,28,30},
  ymin=-0.12, ymax=2.85, ytick={0,0.5,1.0,1.5,2.0,2.5},
  xlabel={Time [ns]},
  ylabel={$I(\mathrm{VDD!})$ [mA]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={Post-PEX Dynamic Supply Current During MAC Compute (Avg $33.6\,\mathrm{fJ/MAC}$, Leakage $1.25\,\mu\mathrm{W}$)},
  title style={font=\small\bfseries},
  grid=major, grid style={dotted, cgrid},
  restrict x to domain=3.8:30.2,
]
  \fill[camb!12] (axis cs:18.0,-0.12) rectangle (axis cs:20.1,2.85);
  \node[font=\scriptsize\bfseries, camb, anchor=north] at (axis cs:19.05,2.75) {Reload $W_2$};
  \addplot[cgrn, line width=1.15pt] table[x=t_ns, y=ivdd_ma] {data/cim_pex_wave.dat};
  \node[font=\scriptsize, cgrn, anchor=west] at (axis cs:6.85,2.45) {Peak $2.6\,\mathrm{mA}$ ($72{\to}0$)};
\end{axis}
""" + FOOTER

# 5. Compute SNM vs. SRAM Read SNM (square butterfly, legend OUTSIDE above!)
FILES["plot_cim_snm_compute.tex"] = HEADER + r"""\begin{axis}[
  width=7.2cm, height=7.2cm,
  xmin=0, xmax=1.0, ymin=0, ymax=1.0,
  xtick={0,0.2,0.4,0.6,0.8,1.0}, ytick={0,0.2,0.4,0.6,0.8,1.0},
  xlabel={$V(\mathrm{QB})$ [V]},
  ylabel={$V(\mathrm{Q})$ [V]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={6T Bitcell Compute SNM vs.\ SRAM Read SNM ($2.37\times$ Gain)},
  title style={font=\small\bfseries, yshift=22pt},
  grid=major, grid style={dotted, cgrid},
  legend style={
    font=\footnotesize, at={(0.5,1.03)}, anchor=south,
    legend columns=2, draw=cgrid, fill=white,
    /tikz/every even column/.append style={column sep=8pt}
  },
]
  \addplot[cnavy, line width=1.5pt] table[x=vin, y=hold] {data/cim_snm_vtc_tt.dat};
  \addlegendentry{CIM Compute ($\mathrm{WL}=0$, $333\,\mathrm{mV}$)}
  \addplot[cred, dashed, line width=1.3pt] table[x=vin, y=read] {data/cim_snm_vtc_tt.dat};
  \addlegendentry{SRAM Read ($141\,\mathrm{mV}$)}
  \addplot[cnavy, line width=1.5pt, forget plot] table[x=hold, y=vin] {data/cim_snm_vtc_tt.dat};
  \addplot[cred, dashed, line width=1.3pt, forget plot] table[x=read, y=vin] {data/cim_snm_vtc_tt.dat};
  % Inscribed SNM squares
  \draw[cnavy, fill=cnavy!15, line width=0.95pt] (axis cs:0.5536,0.0258) rectangle (axis cs:0.8868,0.3590);
  \draw[cred,  fill=cred!22,  line width=0.95pt] (axis cs:0.7664,0.2072) rectangle (axis cs:0.9071,0.3479);
  \node[font=\scriptsize\bfseries, cnavy, anchor=center] at (axis cs:0.720,0.115) {$333\,\mathrm{mV}$};
  \node[font=\scriptsize\bfseries, cred,  anchor=center] at (axis cs:0.837,0.278) {$141$};
\end{axis}
""" + FOOTER

# 6. Weight Write Margin Butterfly (legend OUTSIDE above!)
FILES["plot_cim_snm_write.tex"] = HEADER + r"""\begin{axis}[
  width=7.2cm, height=7.2cm,
  xmin=0, xmax=1.0, ymin=0, ymax=1.0,
  xtick={0,0.2,0.4,0.6,0.8,1.0}, ytick={0,0.2,0.4,0.6,0.8,1.0},
  xlabel={$V(\mathrm{QB})$ [V]},
  ylabel={$V(\mathrm{Q})$ [V]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={6T Bitcell Weight Write Margin (\texttt{Write-0}, $\mathrm{WM}=308\,\mathrm{mV}$)},
  title style={font=\small\bfseries, yshift=22pt},
  grid=major, grid style={dotted, cgrid},
  legend style={
    font=\footnotesize, at={(0.5,1.03)}, anchor=south,
    legend columns=2, draw=cgrid, fill=white,
    /tikz/every even column/.append style={column sep=10pt}
  },
]
  \addplot[cgrn, line width=1.5pt] table[x=vin, y=write] {data/cim_snm_vtc_tt.dat};
  \addlegendentry{Write-0 VTC ($\mathrm{BL}=0$)}
  \addplot[cgrn, dashed, line width=1.5pt] table[x=read, y=vin] {data/cim_snm_vtc_tt.dat};
  \addlegendentry{Read-1 VTC ($\mathrm{BLB}=1$)}
  \draw[cgrn, fill=cgrn!18, line width=0.95pt] (axis cs:0.6510,0.0020) rectangle (axis cs:0.9587,0.3097);
  \node[font=\scriptsize\bfseries, cgrn, anchor=center] at (axis cs:0.805,0.156) {$308\,\mathrm{mV}$};
\end{axis}
""" + FOOTER

# 7. Fmax vs VDD (dedicated clean single-Y plot!)
FILES["plot_cim_vdd_fmax.tex"] = HEADER + r"""\begin{axis}[
  width=8.4cm, height=5.4cm,
  xmin=0.76, xmax=1.14, xtick={0.8,0.9,1.0,1.1},
  ymin=0.70, ymax=1.95, ytick={0.8,1.0,1.2,1.4,1.6,1.8},
  xlabel={Supply Voltage $V_{\mathrm{DD}}$ [V]},
  ylabel={Max Frequency $F_{\max}$ [GHz]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={Post-PEX Maximum Frequency $F_{\max}$ vs.\ Supply Voltage $V_{\mathrm{DD}}$},
  title style={font=\small\bfseries},
  grid=major, grid style={dotted, cgrid},
]
  \addplot[cgray, dashed, line width=0.9pt] coordinates {(0.76,1.0) (1.14,1.0)};
  \node[font=\scriptsize, cgray, anchor=south east] at (axis cs:1.13,1.01) {$1.0\,\mathrm{GHz}$ target};
  \addplot[cnavy, line width=1.6pt, mark=*, mark size=2.6pt] table[x=vdd, y=fmax_ghz] {data/cim_vdd_sweep.dat};
  \node[font=\footnotesize\bfseries, cnavy, anchor=north west] at (axis cs:0.805,0.91) {0.93\,GHz};
  \node[font=\footnotesize\bfseries, cnavy, anchor=south east] at (axis cs:0.895,1.25) {1.22\,GHz};
  \node[font=\footnotesize\bfseries, cnavy, anchor=south east] at (axis cs:0.995,1.50) {1.47\,GHz};
  \node[font=\footnotesize\bfseries, cnavy, anchor=south east] at (axis cs:1.105,1.76) {1.72\,GHz};
\end{axis}
""" + FOOTER

# 8. Efficiency (TOPS/W) vs VDD (dedicated clean single-Y plot!)
FILES["plot_cim_vdd_eff.tex"] = HEADER + r"""\begin{axis}[
  width=8.4cm, height=5.4cm,
  xmin=0.76, xmax=1.14, xtick={0.8,0.9,1.0,1.1},
  ymin=35, ymax=112, ytick={40,60,80,100},
  xlabel={Supply Voltage $V_{\mathrm{DD}}$ [V]},
  ylabel={Energy Efficiency [TOPS/W]},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={Post-PEX Energy Efficiency vs.\ Supply Voltage $V_{\mathrm{DD}}$},
  title style={font=\small\bfseries},
  grid=major, grid style={dotted, cgrid},
]
  \addplot[cgrn, line width=1.6pt, mark=square*, mark size=2.6pt] table[x=vdd, y=tops_w] {data/cim_vdd_sweep.dat};
  \node[font=\footnotesize\bfseries, cgrn, anchor=south west] at (axis cs:0.808,99) {98.0\,TOPS/W};
  \node[font=\footnotesize\bfseries, cgrn, anchor=south west] at (axis cs:0.908,77) {75.8\,TOPS/W};
  \node[font=\footnotesize\bfseries, cgrn, anchor=south west] at (axis cs:1.008,61) {59.5\,TOPS/W};
  \node[font=\footnotesize\bfseries, cgrn, anchor=north east] at (axis cs:1.105,44.5) {47.5\,TOPS/W};
\end{axis}
""" + FOOTER

# 9. Energy Breakdown per Operation (1.0 V)
FILES["plot_cim_energy_bar.tex"] = HEADER + r"""\begin{axis}[
  width=10.0cm, height=5.4cm,
  ybar, bar width=22pt,
  ymin=0, ymax=380, ytick={0,100,200,300},
  ylabel={Energy per Operation [fJ]},
  symbolic x coords={Wr2C,MACAvg,MACMax,PerMAC},
  xtick=data,
  xticklabels={{2-Cycle\\SRAM Write}, {8-Lane\\Avg Compute}, {8-Lane\\Worst ($0{\to}72$)}, {Per 2b$\times$2b\\MAC}},
  xticklabel style={align=center, font=\footnotesize},
  yticklabel style={font=\footnotesize}, label style={font=\small},
  enlarge x limits=0.20,
  title={Post-PEX Energy Breakdown (Leakage $= 1.25\,\mu\mathrm{W}$, $59.5\,\mathrm{TOPS/W}$)},
  title style={font=\small\bfseries},
  grid=major, grid style={dotted, cgrid},
  nodes near coords,
  every node near coord/.append style={font=\footnotesize\bfseries, cblk, yshift=2pt},
]
  \addplot[fill=cteal!80, draw=cteal, line width=0.8pt]
    coordinates {(Wr2C,18.7) (MACAvg,268.8) (MACMax,318.4) (PerMAC,33.6)};
\end{axis}
""" + FOOTER

# 10. Monte Carlo Write-0 (1 -> 0) Delay Histogram
FILES["plot_cim_mc_write0.tex"] = HEADER + r"""\begin{axis}[
  width=8.4cm, height=5.4cm,
  ybar, bar width=10pt,
  xmin=11, xmax=24, xtick={12,14,16,18,20,22,24},
  ymin=0, ymax=105, ytick={0,20,40,60,80,100},
  xlabel={Write Flip Delay $t_{\mathrm{WL}\to Q}$ [ps]},
  ylabel={Sample Count (out of 200)},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={200-Sample Monte Carlo \texttt{Write-0} ($1{\to}0$): 200/200 Pass\\[-1pt]
         {\normalfont\footnotesize $\mu = 17.43\,\mathrm{ps}$, $\sigma = 1.19\,\mathrm{ps}$, $\max = 20.82\,\mathrm{ps}$ (Budget $= 500\,\mathrm{ps}$)}},
  title style={font=\small\bfseries, align=center},
  grid=major, grid style={dotted, cgrid},
]
  \addplot[fill=cnavy!80, draw=cnavy] table[x=bin_c, y=count] {data/cim_mc_write0.dat};
  \draw[cred, dashed, line width=1.2pt] (axis cs:17.43,0) -- (axis cs:17.43,98);
  \node[font=\footnotesize\bfseries, cred, anchor=west] at (axis cs:17.7,94) {$\mu = 17.43\,\mathrm{ps}$};
\end{axis}
""" + FOOTER

# 11. Monte Carlo Write-1 (0 -> 1) Delay Histogram
FILES["plot_cim_mc_write1.tex"] = HEADER + r"""\begin{axis}[
  width=8.4cm, height=5.4cm,
  ybar, bar width=10pt,
  xmin=16, xmax=34, xtick={16,19,22,25,28,31,34},
  ymin=0, ymax=100, ytick={0,20,40,60,80,100},
  xlabel={Write Flip Delay $t_{\mathrm{WL}\to Q}$ [ps]},
  ylabel={Sample Count (out of 200)},
  tick label style={font=\footnotesize}, label style={font=\small},
  title={200-Sample Monte Carlo \texttt{Write-1} ($0{\to}1$): 200/200 Pass\\[-1pt]
         {\normalfont\footnotesize $\mu = 23.77\,\mathrm{ps}$, $\sigma = 1.95\,\mathrm{ps}$, $\max = 30.32\,\mathrm{ps}$ (Budget $= 500\,\mathrm{ps}$)}},
  title style={font=\small\bfseries, align=center},
  grid=major, grid style={dotted, cgrid},
]
  \addplot[fill=cgrn!80, draw=cgrn] table[x=bin_c, y=count] {data/cim_mc_write1.dat};
  \draw[cred, dashed, line width=1.2pt] (axis cs:23.77,0) -- (axis cs:23.77,92);
  \node[font=\footnotesize\bfseries, cred, anchor=west] at (axis cs:24.1,88) {$\mu = 23.77\,\mathrm{ps}$};
\end{axis}
""" + FOOTER

for name, content in FILES.items():
    (PLOTS / name).write_text(content)
print(f"Wrote {len(FILES)} clean standalone TikZ plot files to {PLOTS}")
