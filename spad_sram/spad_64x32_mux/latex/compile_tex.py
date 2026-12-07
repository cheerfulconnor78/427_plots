#!/usr/bin/env python3
"""
Fast local-SSD LaTeX compiler + Ghostscript exact tight-crop PDF + 300 DPI PNG renderer.
Usage: python3 compile_tex.py <file1.tex> [file2.tex ...]
"""
import os
import re
import shutil
import subprocess
import sys

def compile_one(tex_path, margin_pt=8):
    tex_path = os.path.abspath(tex_path)
    src_dir = os.path.dirname(tex_path)
    base = os.path.splitext(os.path.basename(tex_path))[0]

    # Work in /tmp for instant SSD I/O; symlink data/ if present
    work = f"/tmp/tex_build_{base}"
    if os.path.exists(work):
        shutil.rmtree(work)
    os.makedirs(work)
    shutil.copy2(tex_path, os.path.join(work, f"{base}.tex"))
    data_dir = os.path.join(src_dir, "data")
    if os.path.isdir(data_dir):
        os.symlink(data_dir, os.path.join(work, "data"))

    env = os.environ.copy()
    env["TEXMFHOME"] = "/tmp/tex_root"
    r = subprocess.run(
        ["pdflatex", "-interaction=nonstopmode", f"{base}.tex"],
        cwd=work, env=env, capture_output=True, text=True,
    )
    raw_pdf = os.path.join(work, f"{base}.pdf")
    if r.returncode != 0 or not os.path.exists(raw_pdf):
        print(f"FAIL {base}:")
        for line in r.stdout.splitlines():
            if line.startswith("!") or "Error" in line:
                print("  ", line)
        return False

    # Measure exact bounding box via Ghostscript
    bb = subprocess.run(
        ["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=bbox", raw_pdf],
        capture_output=True, text=True,
    )
    m = re.search(r"%%HiResBoundingBox:\s*([0-9.\-]+)\s+([0-9.\-]+)\s+([0-9.\-]+)\s+([0-9.\-]+)", bb.stderr)
    out_pdf = os.path.join(src_dir, f"{base}.pdf")
    if m:
        llx, lly, urx, ury = [float(x) for x in m.groups()]
        llx -= margin_pt; lly -= margin_pt; urx += margin_pt; ury += margin_pt
        w_pt, h_pt = urx - llx, ury - lly
        crop_pdf = os.path.join(work, f"{base}_crop.pdf")
        subprocess.run([
            "gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite",
            f"-sOutputFile={crop_pdf}",
            f"-dDEVICEWIDTHPOINTS={w_pt:.2f}",
            f"-dDEVICEHEIGHTPOINTS={h_pt:.2f}",
            "-dFIXEDMEDIA",
            "-c", f"<</PageOffset [{-llx:.2f} {-lly:.2f}]>> setpagedevice",
            "-f", raw_pdf,
        ], check=True)
        shutil.copy2(crop_pdf, out_pdf)
    else:
        shutil.copy2(raw_pdf, out_pdf)

    # Render 300 DPI PNG
    subprocess.run(
        ["pdftoppm", "-png", "-r", "300", "-singlefile", out_pdf, os.path.join(src_dir, base)],
        check=True,
    )
    print(f"  OK {base} ({os.path.getsize(out_pdf)//1024} KB PDF)", flush=True)
    return True

if __name__ == "__main__":
    ok = True
    for p in sys.argv[1:]:
        if not compile_one(p):
            ok = False
    sys.exit(0 if ok else 1)
