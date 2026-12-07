# EECS 427 Group 2 — Final Project Plot & Characterization Data

Complete characterization datasets, waveform `.dat`/`.csv` files, metrics `.json` files, plotting scripts, and publication plots (`.png`/`.pdf`/`.tex`) across every module of the EECS 427 final project (TSMC 65 nm, TT 1.0 V / 25 °C & PVT corners).

## Directory Structure

- **`cim/`** — Digital Compute-in-Memory (`digcim_4tile` 4-tile 32-MAC/cyc macro & `digcim_clean` 1-tile reference):
  - `4tile/char/`: `digcim_4tile_char.json`, `digcim_4tile_pex_wave.dat`
  - `4tile/latex/`: combined IEEE plots (`plot_cim_snm_combined`, `plot_cim_mc_write_combined`, `plot_cim_timing_breakdown`), 4-tile summary plots (`plot_4tile_full_waveform`, `plot_4tile_fmax_sweep`, `plot_4tile_energy_bar`), MATLAB script (`plot_4tile_full_waveform.m`), Python generators
  - `1tile_clean/`: full characterization JSONs, `.dat` datasets (SNM VTC/corners, Monte Carlo write0/write1, VDD sweep, PEX waveform), and individual plots
- **`cordic/`** — Pure-control lean CORDIC (`CORDICLIB/cordic_lean_flat`, `173.4 × 42.2 µm`, M6 max / M7=0):
  - `cordic_lean_flat_spectre_pex_metrics.json` & `.mt0` measurements (true Cadence Spectre 24.10 post-PEX @ 1.00 GHz 1-of-3 synchronous `EN`: `11.77 µW` leakage, `1.103 mW` active, 3/3 PASS: ROT `42.24 pJ`, VEC `82.33 pJ`, SQRT `99.50 pJ`)
  - `cordic_lean_top_pex_metrics.json`, `cordic_top_clean_pex_metrics.json`
- **`mac/`** — 16×16 Signed Pipelined Custom MAC (`DIR/mac_custom_opt_v6`, Booth + CSA4:2 + Han-Carlson 32b):
  - `latex/plots/` & `latex/plots/data/`: post-PEX 32-bit waveforms, stage breakdown, PVT margins, functional bus plots, PPA table
  - `latex/circuits/`: architecture & circuit schematics (`.tex`/`.pdf`/`.png`)
  - `hc32/`, `postpex_delay/`, `accel_timing/`, `characterization/`, `power/`, `bench/` (streaming vs. before-streaming DMA/MAC benchmarks)
- **`spad_sram/`** — 8 KB 4-Bank Scratchpad SRAM (`DIR/spad_4bank_8kb`, 6T bitcell + self-timed StrongARM SA + sleep mode):
  - `spad_64x32_mux/`: full 64×32 muxed bank post-PEX metrics, SNM/PVT/sleep-leakage/MC-write plots, waveform `.dat` files, circuit diagrams
  - `spad_64x32/`, `spad_32x64/`, `sram_thin_char/`, `sram_opt/`, `spad_current_characterization/`, `bitcell_and_sa/` (6T sizing & sense-amp optimization CSVs)
- **`cpu_soc/`** — CPU & SoC system-level characterization:
  - `clock_model/`, `area_compare/`, `predictor_comparison/`, `dff_sizing/`, `cdc_review_record.json`
