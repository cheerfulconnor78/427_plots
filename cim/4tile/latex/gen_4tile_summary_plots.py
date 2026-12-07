#!/usr/bin/env python3
"""Generate clean, separate, zero-overlap TT-only TikZ plots for full 4-tile macro digCIM/digcim_4tile."""
from pathlib import Path

OUT = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_4tile/latex/plots")
OUT.mkdir(parents=True, exist_ok=True)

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

# 1. Full-Macro Post-PEX Energy Breakdown (1.00 GHz, 1.0 V, all 4 tiles active)
(OUT / "plot_4tile_energy_bar.tex").write_text(HEADER + r"""\begin{axis}[
  width=11.0cm, height=5.4cm,
  ybar, bar width=24pt,
  ymin=0, ymax=13.2, ytick={0,3,6,9,12},
  ylabel={Macro Energy [pJ]},
  symbolic x coords={Load4,OW1,CompAvg,CompMax},
  xtick=data,
  xticklabels={{4-Tile Load\\(8 cyc, 64$\times$2b)}, {Single-Tile\\Write-0 (2 cyc)}, {32-MAC Avg\\Compute Cyc}, {32-MAC Worst\\($0{\to}72/48/24/36$)}},
  xticklabel style={align=center, font=\footnotesize},
  yticklabel style={font=\footnotesize}, label style={font=\small},
  enlarge x limits=0.20,
  title={Full 4-Tile Macro (\texttt{digcim\_4tile}) Post-PEX Energy Breakdown\\[-1pt]
         {\normalfont\footnotesize Active Power $= 2.24\,\mathrm{mW}$ @ $1.00\,\mathrm{GHz}$ \;$|$\; $69.8\,\mathrm{fJ/MAC}$ ($28.6\,\mathrm{TOPS/W}$) \;$|$\; Leakage $= 15.0\,\mu\mathrm{W}$}},
  title style={font=\small\bfseries, align=center},
  grid=major, grid style={dotted, cgrid},
  nodes near coords,
  every node near coord/.append style={font=\footnotesize\bfseries, cblk, yshift=2pt},
]
  \addplot[fill=cnavy!78, draw=cnavy, line width=0.8pt]
    coordinates {(Load4,10.87) (OW1,3.13) (CompAvg,2.23) (CompMax,2.43)};
\end{axis}
""" + FOOTER)

# 2. Full-Macro Post-PEX Clock Frequency Sweep (TT 1.0 V: PASS up to 1.25 GHz!)
(OUT / "plot_4tile_fmax_sweep.tex").write_text(HEADER + r"""\begin{axis}[
  width=10.2cm, height=5.2cm,
  ybar, bar width=24pt,
  ymin=0, ymax=122, ytick={0,25,50,75,100},
  ylabel={Bit-Exact Pass Rate [\%]},
  symbolic x coords={F100,F111,F118,F125,F133},
  xtick={F100,F111,F118,F125,F133},
  xticklabels={{$1.00\,\mathrm{GHz}$\\($1.00\,\mathrm{ns}$)}, {$1.11\,\mathrm{GHz}$\\($0.90\,\mathrm{ns}$)}, {$1.18\,\mathrm{GHz}$\\($0.85\,\mathrm{ns}$)}, {$1.25\,\mathrm{GHz}$\\($0.80\,\mathrm{ns}$)}, {$1.33\,\mathrm{GHz}$\\($0.75\,\mathrm{ns}$)}},
  xticklabel style={align=center, font=\footnotesize},
  yticklabel style={font=\footnotesize}, label style={font=\small},
  enlarge x limits=0.16,
  title={Full 4-Tile Macro Post-PEX Frequency Sweep ($F_{\max} = 1.25\,\mathrm{GHz}$, $+25\%$ Margin over $1\,\mathrm{GHz}$)},
  title style={font=\small\bfseries, yshift=18pt},
  grid=major, grid style={dotted, cgrid},
  legend style={
    font=\footnotesize, at={(0.5,1.03)}, anchor=south,
    legend columns=2, draw=cgrid, fill=white,
    /tikz/every even column/.append style={column sep=12pt}
  },
]
  \addplot[fill=cgrn!80, draw=cgrn, line width=0.8pt, bar shift=0pt]
    coordinates {(F100,100) (F111,100) (F118,100) (F125,100)};
  \addlegendentry{100\% Bit-Exact Pass}
  \addplot[fill=cred!78, draw=cred, line width=0.8pt, bar shift=0pt]
    coordinates {(F133,50)};
  \addlegendentry{Setup Limit Exceeded}
  \node[font=\footnotesize\bfseries, cgrn, anchor=south] at (axis cs:F100,102) {PASS};
  \node[font=\footnotesize\bfseries, cgrn, anchor=south] at (axis cs:F111,102) {PASS};
  \node[font=\footnotesize\bfseries, cgrn, anchor=south] at (axis cs:F118,102) {PASS};
  \node[font=\footnotesize\bfseries, cgrn, anchor=south] at (axis cs:F125,102) {$F_{\max}$};
  \node[font=\footnotesize\bfseries, cred, anchor=south] at (axis cs:F133,52) {50\% (Fail)};
\end{axis}
""" + FOOTER)

print("Wrote plot_4tile_energy_bar.tex and plot_4tile_fmax_sweep.tex")
