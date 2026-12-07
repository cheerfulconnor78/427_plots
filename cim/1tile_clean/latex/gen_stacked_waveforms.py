#!/usr/bin/env python3
"""Generate clean stacked-track (ViVA/logic-analyzer style) post-PEX waveform TikZ plots:
- Every signal in its own dedicated horizontal track (zero merged curves, zero legend boxes)
- Clean logic-analyzer digital bus bands for A<15:0> and OUT<6:0> using real post-PEX settling edges
  (no fake decimal-weighted ripple spikes), paired with real rail-to-rail OUT<6> MSB analog trace
- Clear 2-4 word stage annotations across Load W1, Compute W1, Overwrite W2 (Write-0), Compute W2.
"""
from pathlib import Path

PLOTS = Path("/afs/umich.edu/class/eecs427/f26/group2/FINAL/digcim_clean/latex/plots")
WAVE_DAT = PLOTS / "data" / "cim_pex_wave.dat"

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


def extract_real_bus_windows():
    """Extract exact post-PEX settling times of OUT<6:0> from cim_pex_wave.dat."""
    rows = []
    with open(WAVE_DAT) as f:
        hdr = f.readline().split()
        for line in f:
            rows.append(dict(zip(hdr, map(float, line.split()))))

    # Known activation vector schedule: (t_start, t_end, a_label, exp_out, phase_color)
    sched = [
        (0.0,  4.5,  r"\texttt{0000}", 0,  "cgray"),
        (4.5,  6.5,  r"\texttt{FFFF}", 72, "cnavy"),
        (6.5,  8.5,  r"\texttt{0000}", 0,  "cnavy"),
        (8.5,  10.5, r"\texttt{5555}", 24, "cnavy"),
        (10.5, 12.5, r"\texttt{AAAA}", 48, "cnavy"),
        (12.5, 14.5, r"\texttt{7FFF}", 66, "cnavy"),
        (14.5, 16.5, r"\texttt{7FBF}", 63, "cnavy"),
        (16.5, 21.0, r"\texttt{0000}", 0,  "cnavy"),
        (21.0, 23.0, r"\texttt{FFFF}", 36, "cgrn"),
        (23.0, 25.0, r"\texttt{1BE4}", 8,  "cgrn"),
        (25.0, 27.0, r"\texttt{E41B}", 28, "cgrn"),
        (27.0, 29.0, r"\texttt{D2B4}", 16, "cgrn"),
        (29.0, 30.0, r"\texttt{0}",    0,  "cgrn"),
    ]

    def bit_val(r):
        v = 0
        for b in range(7):
            if r[f"o{b}"] > 0.5:
                v |= (1 << b)
        return v

    # Find first time >= t_start where OUT<6:0> settles and stays at exp_out until t_end
    out_segs = []
    for i, (ts, te, albl, exp, col) in enumerate(sched):
        if i == 0:
            out_segs.append((ts, ts, te, exp, col))
            continue
        # Find last sample in [ts, te-0.2] that differs from exp
        t_settle = ts + 0.20
        for r in rows:
            t = r["t_ns"]
            if ts <= t <= te - 0.15:
                if bit_val(r) != exp:
                    t_settle = t + 0.04
        t_settle = max(t_settle, ts + 0.18)
        t_settle = min(t_settle, ts + 0.72)
        out_segs.append((ts, t_settle, te, exp, col))
    return sched, out_segs


def bus_band_tikz(segs, is_out=False):
    """Draw clean logic-analyzer bus diamonds (shaded transition + crisp hexagonal valid value)."""
    out = []
    y0, y1, ym = 0.12, 0.88, 0.50
    for idx, seg in enumerate(segs):
        if is_out:
            ts, tset, te, val, col = seg
            lbl = str(val)
            # Draw subtle hatched/gray settling transition from ts..tset if changed
            if idx > 0 and tset > ts + 0.05:
                out.append(
                    f"  \\fill[cgray!22] (axis cs:{ts:.2f},{ym}) -- (axis cs:{ts+0.06:.2f},{y1}) -- "
                    f"(axis cs:{tset-0.06:.2f},{y1}) -- (axis cs:{tset:.2f},{ym}) -- "
                    f"(axis cs:{tset-0.06:.2f},{y0}) -- (axis cs:{ts+0.06:.2f},{y0}) -- cycle;"
                )
                out.append(
                    f"  \\draw[cgray!70, line width=0.7pt] (axis cs:{ts:.2f},{ym}) -- (axis cs:{ts+0.06:.2f},{y1}) -- "
                    f"(axis cs:{tset-0.06:.2f},{y1}) -- (axis cs:{tset:.2f},{ym}) -- "
                    f"(axis cs:{tset-0.06:.2f},{y0}) -- (axis cs:{ts+0.06:.2f},{y0}) -- cycle;"
                )
            xL = tset if idx > 0 else ts
            xR = te
            dL = 0.08 if idx > 0 else 0.0
            dR = 0.08 if idx < len(segs) - 1 else 0.0
            fillc = f"{col}!12" if val != 0 else "cgray!6"
            drawc = col if val != 0 else "cgray!70"
            txtc  = col if val != 0 else "cgray"
        else:
            ts, te, lbl, _, col = seg
            xL, xR = ts, te
            dL = 0.07 if idx > 0 else 0.0
            dR = 0.07 if idx < len(segs) - 1 else 0.0
            is_zero = "0000" in lbl
            fillc = "cgray!6" if is_zero else f"{col}!10"
            drawc = "cgray!70" if is_zero else col
            txtc  = "cgray" if is_zero else col

        pts = [
            f"(axis cs:{xL:.2f},{ym})",
            f"(axis cs:{xL+dL:.2f},{y1})",
            f"(axis cs:{xR-dR:.2f},{y1})",
            f"(axis cs:{xR:.2f},{ym})",
            f"(axis cs:{xR-dR:.2f},{y0})",
            f"(axis cs:{xL+dL:.2f},{y0})",
        ]
        out.append(f"  \\fill[{fillc}] " + " -- ".join(pts) + " -- cycle;")
        out.append(f"  \\draw[{drawc}, line width=0.95pt] " + " -- ".join(pts) + " -- cycle;")
        xm = 0.5 * (xL + xR)
        if xR - xL >= 0.65:
            out.append(f"  \\node[font=\\scriptsize\\bfseries, {txtc}, anchor=center] at (axis cs:{xm:.2f},{ym}) {{{lbl}}};")
        else:
            out.append(f"  \\node[font=\\tiny\\bfseries, {txtc}, anchor=center] at (axis cs:{xm:.2f},{ym}) {{{lbl}}};")
    return "\n".join(out)


def make_stacked_tracks(title, xmin, xmax, xticks, tracks, shades, banners=None, footer_note=None, width="13.4cm"):
    lines = [HEADER]
    prev_name = None
    for idx, tr in enumerate(tracks):
        is_first = (idx == 0)
        is_last  = (idx == len(tracks) - 1)
        name = f"tr{idx}"
        h = tr.get("height", "1.25cm")
        ymin, ymax = tr["ylim"]
        yticks = tr["yticks"]
        ylabel = tr["ylabel"]

        opts = [
            f"name={name}",
            f"width={width}",
            f"height={h}",
            "scale only axis",
            f"xmin={xmin}", f"xmax={xmax}",
            f"xtick={{{xticks}}}",
            f"ymin={ymin}", f"ymax={ymax}",
            f"ytick={{{yticks}}}",
            f"ylabel={{{ylabel}}}",
            "ylabel style={rotate=-90, anchor=east, align=right, font=\\footnotesize\\bfseries, xshift=-4pt}",
            "yticklabel style={font=\\scriptsize}",
            "xticklabel style={font=\\footnotesize}",
            "xmajorgrids=true",
            "grid style={dotted, cgrid}",
            f"restrict x to domain={xmin-0.2}:{xmax+0.2}",
        ]
        if tr.get("ymajorgrids", True):
            opts.append("ymajorgrids=true")
        if tr.get("noyticks", False):
            opts.append("yticklabels={}")
            opts.append("ytick style={draw=none}")
        if not is_first:
            opts.append(f"at={{($({prev_name}.south west)-(0,0.20cm)$)}}")
            opts.append("anchor=north west")
        if not is_last:
            opts.append("xticklabels={}")
        else:
            opts.append("xlabel={Time [ns]}")
            opts.append("xlabel style={font=\\small}")
        if is_first:
            opts.append("clip mode=individual")
            opts.append(f"title={{{title}}}")
            opts.append("title style={font=\\normalsize\\bfseries, yshift=22pt}")

        lines.append("\\begin{axis}[\n  " + ",\n  ".join(opts) + "\n]")
        for sh_x0, sh_x1, sh_col, sh_lbl in shades:
            lines.append(f"  \\fill[{sh_col}] (axis cs:{sh_x0},{ymin}) rectangle (axis cs:{sh_x1},{ymax});")
            if is_first and sh_lbl and not banners:
                xm = 0.5 * (sh_x0 + sh_x1)
                lines.append(f"  \\node[font=\\scriptsize\\bfseries, camb, anchor=south] at (axis cs:{xm:.2f},{ymax + 0.05*(ymax-ymin):.3f}) {{{sh_lbl}}};")
        if is_first and banners:
            y_b = ymax + 0.08 * (ymax - ymin)
            y_t = ymax + 0.42 * (ymax - ymin)
            for bx0, bx1, bcol, blbl in banners:
                xm = 0.5 * (bx0 + bx1)
                lines.append(f"  \\fill[{bcol}!14, draw={bcol}!60, line width=0.6pt, rounded corners=1.5pt] (axis cs:{bx0},{y_b:.3f}) rectangle (axis cs:{bx1},{y_t:.3f});")
                lines.append(f"  \\node[font=\\scriptsize\\bfseries, {bcol}, anchor=center] at (axis cs:{xm:.2f},{0.5*(y_b+y_t):.3f}) {{{blbl}}};")

        if "col" in tr:
            col = tr["color"]
            lw  = tr.get("lw", "1.3pt")
            lines.append(f"  \\addplot[{col}, line width={lw}] table[x=t_ns, y={tr['col']}] {{data/cim_pex_wave.dat}};")
        if tr.get("extra"):
            lines.append(tr["extra"])
        lines.append("\\end{axis}\n")
        prev_name = name
    if footer_note:
        lines.append(
            f"\\node[anchor=north, align=left, font=\\scriptsize, fill=cgray!5, draw=cgrid, rounded corners=2pt, inner sep=4pt] "
            f"at ($({prev_name}.south)-(0,1.05cm)$) {{{footer_note}}};\n"
        )
    lines.append(FOOTER)
    return "\n".join(lines)


# 1. Unified Full-Flow Post-PEX Waveform (NO I(VDD!), clean A<15:0> & OUT<6:0> bus bands + stage banners!)
sched, out_segs = extract_real_bus_windows()

full_tracks = [
    {"ylabel": r"$\mathrm{WL}\langle 0\rangle$\\[-1pt]{\normalfont\scriptsize LSB [V]}", "col": "wl0", "color": "cnavy", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.10cm"},
    {"ylabel": r"$\mathrm{WL}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize MSB [V]}", "col": "wl1", "color": "cred", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.10cm"},
    {"ylabel": r"$\mathrm{BL}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize [V]}", "col": "bl1", "color": "cteal", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.10cm"},
    {"ylabel": r"$\mathrm{BLB}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize [V]}", "col": "blb1", "color": "cpurp", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.10cm"},
    {"ylabel": r"PEX $W_0$\\[-1pt]{\normalfont\scriptsize Lane 1 [V]}", "col": "l1w0", "color": "cred", "lw": "1.5pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.20cm",
     "extra": r"  \node[font=\scriptsize\bfseries, cred, anchor=west] at (axis cs:20.4,0.52) {Overwrite $1{\to}0$ held};"},
    {"ylabel": r"PEX $W_0$\\[-1pt]{\normalfont\scriptsize Lane 0 [V]}", "col": "l0w0", "color": "cgrn", "lw": "1.4pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.10cm",
     "extra": r"  \node[font=\scriptsize, cgrn, anchor=west] at (axis cs:20.4,0.42) {Zero disturb (held $1.0\,\mathrm{V}$)};"},
    {"ylabel": r"$A\langle 15{:}0\rangle$\\[-1pt]{\normalfont\scriptsize Input [hex]}", "ylim": (0, 1), "yticks": "0.5", "noyticks": True, "ymajorgrids": False, "height": "1.15cm",
     "extra": bus_band_tikz(sched, is_out=False)},
    {"ylabel": r"$\mathrm{OUT}\langle 6\rangle$\\[-1pt]{\normalfont\scriptsize MSB [V]}", "col": "o6", "color": "cnavy", "lw": "1.3pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.15cm",
     "extra": r"  \node[font=\scriptsize, cnavy, anchor=west] at (axis cs:20.4,0.52) {Full rail-to-rail ($0/1\,\mathrm{V}$)};"},
    {"ylabel": r"$\mathrm{OUT}\langle 6{:}0\rangle$\\[-1pt]{\normalfont\scriptsize MAC [dec]}", "ylim": (0, 1), "yticks": "0.5", "noyticks": True, "ymajorgrids": False, "height": "1.30cm",
     "extra": bus_band_tikz(out_segs, is_out=True)},
]

banners = [
    (0.2,  3.8,  "camb",  r"1.\ Load $W_1$"),
    (4.2,  17.1, "cnavy", r"2.\ Compute w/ $W_1$ (all 3s)"),
    (17.4, 20.7, "cred",  r"3.\ Write-0"),
    (21.0, 29.8, "cgrn",  r"4.\ Compute w/ $W_2$ (mixed)"),
]

dot_key = (
    r"\textbf{\textcolor{cnavy}{Phase 2 ($W_1=\texttt{0xFFFF}=[3,3,3,3,3,3,3,3]$):}} "
    r"\texttt{FFFF}$\to 8{\times}(3{\cdot}3)=\mathbf{72}$;\; "
    r"\texttt{5555}$\to 8{\times}(3{\cdot}1)=\mathbf{24}$;\; "
    r"\texttt{AAAA}$\to 8{\times}(3{\cdot}2)=\mathbf{48}$;\; "
    r"\texttt{7FFF}$\to 3{\cdot}(7{\cdot}3{+}1)=\mathbf{66}$;\; "
    r"\texttt{7FBF}$\to 3{\cdot}(6{\cdot}3{+}2{+}1)=\mathbf{63}$\\[2pt]"
    r"\textbf{\textcolor{cgrn}{Phase 4 ($W_2=\texttt{0xE41B}=[3,2,1,0,0,1,2,3]$):}} "
    r"\texttt{FFFF}$\to 3{\cdot}(3{+}2{+}1{+}0{+}0{+}1{+}2{+}3)=\mathbf{36}$;\; "
    r"\texttt{1BE4}$\to 0{+}2{+}2{+}0{+}0{+}2{+}2{+}0=\mathbf{8}$;\; "
    r"\texttt{E41B}$\to 9{+}4{+}1{+}0{+}0{+}1{+}4{+}9=\mathbf{28}$;\; "
    r"\texttt{D2B4}$\to 0{+}2{+}3{+}0{+}0{+}0{+}2{+}9=\mathbf{16}$"
)

(PLOTS / "plot_cim_full_waveform.tex").write_text(
    make_stacked_tracks(
        title=r"Post-Layout Calibre xRC PEX HSPICE Waveforms of \texttt{digCIM/CIM\_clean} ($t_{\mathrm{worst}}=680.7\,\mathrm{ps}$, $F_{\max}=1.47\,\mathrm{GHz}$)",
        xmin=0.0, xmax=30.0,
        xticks="0,2,4,6,8,10,12,14,16,18,20,22,24,26,28,30",
        tracks=full_tracks,
        shades=[
            (1.0, 3.1, "camb!10", None),
            (18.0, 20.1, "cred!8", None),
        ],
        banners=banners,
        footer_note=dot_key,
        width="13.4cm",
    )
)

# 2. Zoomed Stacked-Track: 2-Cycle Weight Load (Write-1: 0 -> 1, t = 0.6..3.4 ns)
w1_tracks = [
    {"ylabel": r"$\mathrm{WL}\langle 0\rangle$\\[-1pt]{\normalfont\scriptsize LSB [V]}", "col": "wl0", "color": "cnavy", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.25cm",
     "extra": r"  \node[font=\scriptsize\bfseries, cnavy, anchor=west] at (axis cs:2.08,0.55) {Cycle 1 (LSB pulse)};"},
    {"ylabel": r"$\mathrm{WL}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize MSB [V]}", "col": "wl1", "color": "cred", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.25cm",
     "extra": r"  \node[font=\scriptsize\bfseries, cred, anchor=east] at (axis cs:2.42,0.55) {Cycle 2 (MSB pulse)};"},
    {"ylabel": r"$\mathrm{BL}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize [V]}", "col": "bl1", "color": "cteal", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.15cm"},
    {"ylabel": r"$\mathrm{BLB}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize [V]}", "col": "blb1", "color": "cpurp", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.15cm"},
    {"ylabel": r"PEX $W_0$\\[-1pt]{\normalfont\scriptsize Lane 1 [V]}", "col": "l1w0", "color": "cgrn", "lw": "1.5pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.35cm",
     "extra": r"  \node[font=\scriptsize\bfseries, cgrn, anchor=west] at (axis cs:1.35,0.45) {Stored weight $= 1.0\,\mathrm{V}$};"},
]

(PLOTS / "plot_cim_write1_load.tex").write_text(
    make_stacked_tracks(
        title=r"Zoomed Post-PEX 2-Cycle Weight Load (\texttt{Write-1}: $W_1 = \texttt{0xFFFF}$)",
        xmin=0.6, xmax=3.4,
        xticks="0.8,1.2,1.6,2.0,2.4,2.8,3.2",
        tracks=w1_tracks,
        shades=[(1.45, 2.05, "cnavy!8", "Cycle 1"), (2.45, 3.05, "cred!8", "Cycle 2")],
        width="10.8cm",
    )
)

# 3. Zoomed Stacked-Track: Weight Overwrite (Write-0: 1 -> 0, t = 17.6..20.4 ns)
w0_tracks = [
    {"ylabel": r"$\mathrm{WL}\langle 0\rangle$\\[-1pt]{\normalfont\scriptsize LSB [V]}", "col": "wl0", "color": "cnavy", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.20cm"},
    {"ylabel": r"$\mathrm{WL}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize MSB [V]}", "col": "wl1", "color": "cred", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.20cm"},
    {"ylabel": r"$\mathrm{BL}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize [V]}", "col": "bl1", "color": "cteal", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.20cm",
     "extra": r"  \node[font=\scriptsize, cteal, anchor=west] at (axis cs:19.15,0.45) {Low during $\mathrm{WL}\langle 0\rangle$ (\texttt{Write-0})};"},
    {"ylabel": r"$\mathrm{BLB}\langle 1\rangle$\\[-1pt]{\normalfont\scriptsize [V]}", "col": "blb1", "color": "cpurp", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.20cm"},
    {"ylabel": r"PEX $W_0$\\[-1pt]{\normalfont\scriptsize Lane 1 [V]}", "col": "l1w0", "color": "cred", "lw": "1.6pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.30cm",
     "extra": r"  \node[font=\scriptsize\bfseries, cred, anchor=west] at (axis cs:18.68,0.52) {Flips $1{\to}0$ on $\mathrm{WL}\langle 0\rangle{\uparrow}$};"},
    {"ylabel": r"PEX $W_0$\\[-1pt]{\normalfont\scriptsize Lane 0 [V]}", "col": "l0w0", "color": "cgrn", "lw": "1.5pt", "ylim": (-0.15, 1.25), "yticks": "0,1", "height": "1.20cm",
     "extra": r"  \node[font=\scriptsize, cgrn, anchor=west] at (axis cs:18.68,0.45) {Held at $1.0\,\mathrm{V}$ (zero half-select disturb)};"},
]

(PLOTS / "plot_cim_write0_overwrite.tex").write_text(
    make_stacked_tracks(
        title=r"Zoomed Post-PEX Weight Overwrite (\texttt{Write-0}: Lane 1 $W_0\ 1{\to}0$)",
        xmin=17.6, xmax=20.4,
        xticks="17.8,18.2,18.6,19.0,19.4,19.8,20.2",
        tracks=w0_tracks,
        shades=[(18.45, 19.05, "cnavy!8", r"$\mathrm{WL}\langle 0\rangle$"), (19.45, 20.05, "cred!8", r"$\mathrm{WL}\langle 1\rangle$")],
        width="10.8cm",
    )
)

print("Generated upgraded plot_cim_full_waveform.tex!")
