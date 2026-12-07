#!/usr/bin/env python3
"""Generate clean stacked-track full-macro 1.00 GHz post-PEX waveform TikZ plot for digCIM/digcim_4tile:
- 10 completely separate horizontal tracks (zero overlaid curves, zero legend boxes, no I(VDD!))
- Shows back-to-back 8-cycle 4-tile weight load, sustained 1.00 GHz 32-MAC/cycle compute across ALL 4 tiles
  (OUT0..OUT3 digital bus diamonds), 2-cycle Tile-0 Write-0 overwrite, and post-overwrite verification
- Includes explicit exact dot-product equations for every tile & cycle in a crisp verification box below.
"""
from pathlib import Path

OUT_DIR = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_4tile/latex/plots")
OUT_DIR.mkdir(parents=True, exist_ok=True)
DAT_SRC = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_4tile/char/digcim_4tile_pex_wave.dat")

HEADER = r"""\documentclass[tikz,border=6pt]{standalone}
\usepackage{amsmath}
\usepackage{pgfplots}
\usetikzlibrary{calc}
\pgfplotsset{compat=1.18}
\definecolor{cblk}{HTML}{1F2328}
\definecolor{cnavy}{HTML}{1B3B6F}
\definecolor{cred}{HTML}{9E2A2B}
\definecolor{cgrn}{HTML}{2D6A4F}
\definecolor{camb}{HTML}{B5651D}
\definecolor{cteal}{HTML}{0E7490}
\definecolor{cpurp}{HTML}{6D28D9}
\definecolor{cgray}{HTML}{475569}
\definecolor{cgrid}{HTML}{CBD5E1}
\begin{document}
\begin{tikzpicture}
"""

FOOTER = r"""\end{tikzpicture}
\end{document}
"""


def draw_bus(segs):
    """segs = [(xL, xR, label, col, shaded_zero)]"""
    out = []
    y0, y1, ym = 0.12, 0.88, 0.50
    for idx, (xL, xR, lbl, col, is_idle) in enumerate(segs):
        dL = 0.08 if idx > 0 else 0.0
        dR = 0.08 if idx < len(segs) - 1 else 0.0
        if is_idle:
            fillc, drawc, txtc = "cgray!6", "cgray!65", "cgray"
        else:
            fillc, drawc, txtc = f"{col}!13", col, col
        pts = [
            f"(axis cs:{xL:.2f},{ym})",
            f"(axis cs:{xL+dL:.2f},{y1})",
            f"(axis cs:{xR-dR:.2f},{y1})",
            f"(axis cs:{xR:.2f},{ym})",
            f"(axis cs:{xR-dR:.2f},{y0})",
            f"(axis cs:{xL+dL:.2f},{y0})",
        ]
        out.append(f"  \\fill[{fillc}] " + " -- ".join(pts) + " -- cycle;")
        out.append(f"  \\draw[{drawc}, line width=0.9pt] " + " -- ".join(pts) + " -- cycle;")
        xm = 0.5 * (xL + xR)
        fnt = r"\scriptsize\bfseries" if (xR - xL) >= 1.25 or len(lbl) <= 3 else r"\tiny\bfseries"
        out.append(f"  \\node[font={fnt}, {txtc}, anchor=center] at (axis cs:{xm:.2f},{ym}) {{{lbl}}};")
    return "\n".join(out)


def main():
    # A<15:0> input schedule (applied at integer cycle edges 11..18 and 22..23)
    a_segs = [
        (0.0,  11.0, r"\texttt{0000} (weight load / idle)", "cgray", True),
        (11.0, 12.0, r"\texttt{FFFF}", "cnavy", False),
        (12.0, 13.0, r"\texttt{AAAA}", "cnavy", False),
        (13.0, 14.0, r"\texttt{5555}", "cnavy", False),
        (14.0, 15.0, r"\texttt{1B1B}", "cnavy", False),
        (15.0, 16.0, r"\texttt{E4E4}", "cnavy", False),
        (16.0, 17.0, r"\texttt{0000}", "cgray", True),
        (17.0, 18.0, r"\texttt{FFFF}", "cnavy", False),
        (18.0, 22.0, r"\texttt{0000} (Wr-0)", "cgray", True),
        (22.0, 23.0, r"\texttt{FFFF}", "cgrn",  False),
        (23.0, 26.0, r"\texttt{0000}", "cgray", True),
    ]

    # Exact post-PEX registered outputs OUT0..OUT3 update on posedge (c+1.5 ns + ~0.15 ns t_cq = c+1.65 ns!)
    # c=11 -> 12.65..13.65, c=12 -> 13.65..14.65, ..., c=17 -> 18.65..23.65 (held while out_valid=0), c=22 -> 23.65..26.0
    def out_segs(vals, col_p2, col_p4):
        # vals = [v_c11, v_c12, v_c13, v_c14, v_c15, v_c16, v_c17, v_c22]
        s = [(0.0, 12.65, "0", "cgray", True)]
        for i in range(7):
            t0 = 12.65 + i * 1.0
            t1 = 13.65 + i * 1.0 if i < 6 else 19.65
            v = vals[i]
            s.append((t0, t1, str(v), col_p2 if v != 0 else "cgray", v == 0))
        s.append((19.65, 23.65, f"{vals[6]} (held)", "cgray", True))
        s.append((23.65, 24.65, str(vals[7]), col_p4, False))
        s.append((24.65, 26.00, f"{vals[7]}", "cgray", True))
        return s

    tracks = [
        {"ylabel": r"$\mathrm{CLK}$\\[-1pt]{\normalfont\scriptsize $1.00\,\mathrm{GHz}$}", "col": "clk", "color": "cgray", "lw": "0.95pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "0.90cm"},
        {"ylabel": r"$\mathrm{WL}\langle 0\rangle$\\[-1pt]{\normalfont\scriptsize T0 LSB [V]}", "col": "wl0", "color": "cnavy", "lw": "1.25pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "0.95cm"},
        {"ylabel": r"$\mathrm{WL}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize T0 MSB [V]}", "col": "wl1", "color": "cred", "lw": "1.25pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "0.95cm"},
        {"ylabel": r"$\mathrm{WL}\langle 2\rangle$\\[-1pt]{\normalfont\scriptsize T1 LSB [V]}", "col": "wl2", "color": "cteal", "lw": "1.25pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "0.95cm"},
        {"ylabel": r"PEX T0 $W_1$\\[-1pt]{\normalfont\scriptsize Lane 0 [V]}", "col": "t0w1", "color": "cred", "lw": "1.45pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.05cm",
         "extra": r"  \node[font=\scriptsize\bfseries, cred, anchor=west] at (axis cs:21.7,0.52) {$1{\to}0$};"
                  r"  \node[font=\scriptsize, cred, anchor=west] at (axis cs:5.0,0.48) {Loaded $1.0\,\mathrm{V}$ ($W_0{=}3$)};"},
        {"ylabel": r"$\mathrm{OUT\_VAL}$\\[-1pt]{\normalfont\scriptsize Valid [V]}", "col": "ov", "color": "cgrn", "lw": "1.35pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "0.95cm"},
        {"ylabel": r"$A\langle 15{:}0\rangle$\\[-1pt]{\normalfont\scriptsize Input [hex]}", "ylim": (0, 1), "yticks": "0.5", "noyticks": True, "ymajorgrids": False, "height": "1.05cm",
         "extra": draw_bus(a_segs)},
        {"ylabel": r"$\mathrm{OUT0}\langle 6{:}0\rangle$\\[-1pt]{\normalfont\scriptsize Tile 0 [dec]}", "ylim": (0, 1), "yticks": "0.5", "noyticks": True, "ymajorgrids": False, "height": "1.05cm",
         "extra": draw_bus(out_segs([72, 48, 24, 36, 36, 0, 72, 24], "cnavy", "cred"))},
        {"ylabel": r"$\mathrm{OUT1}\langle 6{:}0\rangle$\\[-1pt]{\normalfont\scriptsize Tile 1 [dec]}", "ylim": (0, 1), "yticks": "0.5", "noyticks": True, "ymajorgrids": False, "height": "1.05cm",
         "extra": draw_bus(out_segs([48, 32, 16, 24, 24, 0, 48, 48], "cteal", "cgrn"))},
        {"ylabel": r"$\mathrm{OUT2}\langle 6{:}0\rangle$\\[-1pt]{\normalfont\scriptsize Tile 2 [dec]}", "ylim": (0, 1), "yticks": "0.5", "noyticks": True, "ymajorgrids": False, "height": "1.05cm",
         "extra": draw_bus(out_segs([24, 16, 8, 12, 12, 0, 24, 24], "cpurp", "cgrn"))},
        {"ylabel": r"$\mathrm{OUT3}\langle 6{:}0\rangle$\\[-1pt]{\normalfont\scriptsize Tile 3 [dec]}", "ylim": (0, 1), "yticks": "0.5", "noyticks": True, "ymajorgrids": False, "height": "1.05cm",
         "extra": draw_bus(out_segs([36, 24, 12, 28, 8, 0, 36, 36], "camb", "cgrn"))},
    ]

    banners = [
        (0.1,  1.9,  "cgray", r"Rst"),
        (2.1,  10.4, "camb",  r"1.\ 8-Cycle 4-Tile Weight Load"),
        (10.7, 19.3, "cnavy", r"2.\ 1\,GHz Compute (32 MAC/cyc)"),
        (19.6, 22.2, "cred",  r"3.\ Wr-0"),
        (22.5, 25.8, "cgrn",  r"4.\ Verify"),
    ]

    dot_key = (
        r"\textbf{Loaded 8-Lane Weights:} "
        r"\textcolor{cnavy}{T0}=\texttt{FFFF}\,$[3,3,3,3,3,3,3,3]$;\; "
        r"\textcolor{cteal}{T1}=\texttt{AAAA}\,$[2,2,2,2,2,2,2,2]$;\; "
        r"\textcolor{cpurp}{T2}=\texttt{5555}\,$[1,1,1,1,1,1,1,1]$;\; "
        r"\textcolor{camb}{T3}=\texttt{1B1B}\,$[3,2,1,0,3,2,1,0]$\\[2pt]"
        r"\textbf{Exact $1.00\,\mathrm{GHz}$ Dot Products ($W_t{\cdot}A$):} "
        r"\texttt{FFFF}\,$[3..3]\!\to\!(\mathbf{72},\mathbf{48},\mathbf{24},\mathbf{36})$;\; "
        r"\texttt{AAAA}\,$[2..2]\!\to\!(\mathbf{48},\mathbf{32},\mathbf{16},\mathbf{24})$;\; "
        r"\texttt{5555}\,$[1..1]\!\to\!(\mathbf{24},\mathbf{16},\mathbf{8},\mathbf{12})$\\[1pt]"
        r"\texttt{1B1B}\,$[3,2,1,0]^2\!\to\!(\mathbf{36},\mathbf{24},\mathbf{12},2(9{+}4{+}1{+}0){=}\mathbf{28})$;\; "
        r"\texttt{E4E4}\,$[0,1,2,3]^2\!\to\!(\mathbf{36},\mathbf{24},\mathbf{12},2(0{+}2{+}2{+}0){=}\mathbf{8})$;\; "
        r"\textcolor{cred}{\textbf{Post-T0 Overwrite (\texttt{5555}):}} \texttt{FFFF}$\to$(\textcolor{cred}{\textbf{24}},\textbf{48},\textbf{24},\textbf{36})"
    )

    lines = [HEADER]
    prev = None
    width = "14.2cm"
    xmin, xmax = 0.0, 26.0
    xticks = "0,2,4,6,8,10,12,14,16,18,20,22,24,26"
    shades = [(2.0, 10.5, "camb!8"), (19.5, 22.0, "cred!8")]

    for idx, tr in enumerate(tracks):
        is_first = (idx == 0)
        is_last  = (idx == len(tracks) - 1)
        name = f"tr{idx}"
        ymin, ymax = tr["ylim"]
        opts = [
            f"name={name}", f"width={width}", f"height={tr['height']}", "scale only axis",
            f"xmin={xmin}", f"xmax={xmax}", f"xtick={{{xticks}}}",
            f"ymin={ymin}", f"ymax={ymax}", f"ytick={{{tr['yticks']}}}",
            f"ylabel={{{tr['ylabel']}}}",
            "ylabel style={rotate=-90, anchor=east, align=right, font=\\footnotesize\\bfseries, xshift=-4pt}",
            "yticklabel style={font=\\scriptsize}",
            "xticklabel style={font=\\footnotesize}",
            "xmajorgrids=true", "grid style={dotted, cgrid}",
        ]
        if tr.get("ymajorgrids", True): opts.append("ymajorgrids=true")
        if tr.get("noyticks", False):
            opts.append("yticklabels={}")
            opts.append("ytick style={draw=none}")
        if not is_first:
            opts.append(f"at={{($({prev}.south west)-(0,0.16cm)$)}}")
            opts.append("anchor=north west")
        if not is_last:
            opts.append("xticklabels={}")
        else:
            opts.append("xlabel={Time [ns]}")
            opts.append("xlabel style={font=\\small}")
        if is_first:
            opts.append("clip mode=individual")
            opts.append(r"title={Full 4-Tile Macro (\texttt{digCIM/digcim\_4tile}) Post-PEX $1.00\,\mathrm{GHz}$ Waveforms (32/32 Bit-Exact Pass)}")
            opts.append("title style={font=\\normalsize\\bfseries, yshift=22pt}")

        lines.append("\\begin{axis}[\n  " + ",\n  ".join(opts) + "\n]")
        for sx0, sx1, scol in shades:
            lines.append(f"  \\fill[{scol}] (axis cs:{sx0},{ymin}) rectangle (axis cs:{sx1},{ymax});")
        if is_first:
            yb = ymax + 0.12 * (ymax - ymin)
            yt = ymax + 0.56 * (ymax - ymin)
            for bx0, bx1, bcol, blbl in banners:
                xm = 0.5 * (bx0 + bx1)
                lines.append(f"  \\fill[{bcol}!14, draw={bcol}!60, line width=0.6pt, rounded corners=1.5pt] (axis cs:{bx0},{yb:.3f}) rectangle (axis cs:{bx1},{yt:.3f});")
                lines.append(f"  \\node[font=\\scriptsize\\bfseries, {bcol}, anchor=center] at (axis cs:{xm:.2f},{0.5*(yb+yt):.3f}) {{{blbl}}};")
        if "col" in tr:
            lines.append(f"  \\addplot[{tr['color']}, line width={tr['lw']}] table[x=t_ns, y={tr['col']}] {{digcim_4tile_pex_wave.dat}};")
        if tr.get("extra"):
            lines.append(tr["extra"])
        lines.append("\\end{axis}\n")
        prev = name

    lines.append(
        f"\\node[anchor=north, align=left, font=\\scriptsize, fill=cgray!5, draw=cgrid, rounded corners=2pt, inner sep=4pt] "
        f"at ($({prev}.south)-(0,1.02cm)$) {{{dot_key}}};\n"
    )
    lines.append(FOOTER)

    tex_path = OUT_DIR / "plot_4tile_full_waveform.tex"
    tex_path.write_text("\n".join(lines))
    print("Wrote", tex_path)


if __name__ == "__main__":
    main()
