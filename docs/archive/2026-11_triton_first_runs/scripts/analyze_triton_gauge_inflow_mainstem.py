"""
Check the Cahaba main-stem TRITON runs (domains D1-D6) for one case.

Inputs
  results (downloaded from <TRITON_HPC_DIR>, extracted unchanged):
    docs/archive/2026-11_triton_first_runs/triton_outputs/<case>/
      build/output/cahaba_ms_<D>_<run>/{asc/MH_xx_00.out, series/*_at_Xsec.txt}
      (<run> = case name, or e.g. RP010_all_huv for the runs that also wrote QX/QY)
      logs_cahaba_ms/*.out|*.err
  inputs: gauge_inflow_mainstem/setup/{centerline,gauges_snapped,domains_proposal}.csv,
          gauge_inflow_mainstem_6domains/hpc_inputs/{sections.csv, input/cahaba_ms_<D>/...}
  HMS hydrographs (same case)

Checks
  1. Run end: last simulated time in each log.
  2. Section discharge Q(t) = 10 m * sum over section points of the unit
     discharge normal to the section (row section: -QY, column: QX; sign
     from the channel direction). Compared with
       - HMS at gauges (CahabaHts, Hoover, Acton, Helena, Centreville),
       - the inflow of the next domain at nesting points (72.0, 105.9 km),
       - the domain's own inflow 1 km below the inflow point (inflow_check).
     Peak ratio, peak time difference, 10 % arrival difference.
  3. Seams: maximum water level (DEM + max depth) along the main stem in the
     overlap of consecutive domains; difference upstream-domain minus
     downstream-domain at the seam point (gauge / nesting point) and over
     the overlap.
  4. Domain edges: wet cells (max depth > 5 cm) on the closed rectangle edges
     (outlet segment excluded). Wet edge cells mean the flood reached the
     domain edge (principle 3: the extent must fit inside).

Writes .../gauge_inflow_mainstem/<case>/review/
  section_flows.csv, flow_check.csv, seams.csv, edges.csv, review.png, summary.txt
"""

import argparse
import glob
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

MS = "docs/archive/2026-11_triton_first_runs/triton_inputs"
INP = os.path.join(MS, "hpc_inputs")
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
RES = "docs/archive/2026-11_triton_first_runs/triton_outputs"
HMS = "data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/{case}/USGS_{g}_simulated_streamflow.csv"
DOMS = ["D1", "D2", "D3", "D4", "D5", "D6"]
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def read_grid_hdr(path):
    hdr = {}
    with open(path) as f:
        for _ in range(6):
            k, v = f.readline().split()
            hdr[k.lower()] = float(v)
    return hdr


def rd(path, skip=0):
    return pd.read_csv(path, sep=r"\s+", header=None, skiprows=skip, dtype=np.float32).to_numpy()


def arrival(t, q, frac=0.1):
    q = np.asarray(q)
    return t[np.argmax(q >= q[0] + frac * (np.nanmax(q) - q[0]))]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--case", default="RP100_all")
    ap.add_argument("--run", default=None, help="run name on the HPC (default = case, e.g. RP010_all_huv)")
    ap.add_argument("--wet-m", type=float, default=0.05)
    a = ap.parse_args()
    run = a.run or a.case
    base = os.path.join(RES, a.case)
    out = os.path.join(base, "review")
    os.makedirs(out, exist_ok=True)
    lines = []
    say = lambda m="": (print(m), lines.append(m))  # noqa: E731

    cl = pd.read_csv(os.path.join(SETUP, "centerline.csv"))
    gs = pd.read_csv(os.path.join(SETUP, "gauges_snapped.csv"), dtype={"gage_id": str}).set_index("name")
    dom = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv").set_index("domain")
    sec = pd.read_csv(os.path.join(INP, "sections.csv"))

    # 1. run end ------------------------------------------------------------
    say(f"== {a.case} (run {run}): run end (simulated seconds; full run = 345600)")
    for f in sorted(glob.glob(os.path.join(base, "logs_cahaba_ms", "*.out"))):
        txt = ANSI.sub("", open(f, errors="ignore").read())
        m = re.search(r"DOM=(\S+) RUN=(\S+)", txt)
        e = ANSI.sub("", open(f.replace(".out", ".err"), errors="ignore").read()) if os.path.exists(f.replace(".out", ".err")) else ""
        tt = re.findall(r"Time:\s*([0-9.]+)", e)
        ex = re.search(r"RUN EXIT: (\d+)", txt)
        say(f"  {os.path.basename(f)}  {m.group(1) if m else '?'} {m.group(2) if m else ''}  "
            f"last Time {tt[-1] if tt else '?'}  exit {ex.group(1) if ex else '?'}  "
            f"{'[OK] Simulation ends' in e}")

    # 2. section discharge ----------------------------------------------------
    qrows, chk = [], []
    hyg_in = {}
    for D in DOMS:
        h = np.loadtxt(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}_{a.case}.hyg"),
                       delimiter=",", comments="%")
        hyg_in[D] = h
    for D in DOMS:
        sd = os.path.join(base, "build", "output", f"cahaba_ms_{D}_{run}", "series")
        if not os.path.isdir(sd):
            say(f"  {D}: no series folder")
            continue
        if not os.path.exists(os.path.join(sd, "QX_at_Xsec.txt")):
            say(f"  {D}: no QX/QY series (run used print_option=h) - section discharge skipped")
            continue
        qx = pd.read_csv(os.path.join(sd, "QX_at_Xsec.txt"))
        qy = pd.read_csv(os.path.join(sd, "QY_at_Xsec.txt"))
        t = qx.iloc[:, 0].to_numpy() / 3600
        for r in sec[sec.domain == D].itertuples():
            cols = list(range(r.obs_first, r.obs_last + 1))           # column k = point k
            if r.orientation.startswith("row"):
                q = -qy.iloc[:, cols].sum(1).to_numpy() * 10.0
            else:
                q = qx.iloc[:, cols].sum(1).to_numpy() * 10.0
            q *= r.flow_sign_hint
            for tt, qq in zip(t, q):
                qrows.append({"domain": D, "section": r.section, "t_h": round(tt, 3), "Q_m3s": qq})
            # reference
            if r.section in gs.index:
                d = pd.read_csv(HMS.format(case=a.case, g=gs.gage_id[r.section]))
                tr, qr, ref = np.arange(1, len(d) + 1, dtype=float), d.iloc[:, 1].to_numpy(), "HMS gauge"  # col 2 = flow in both HMS formats
            elif r.section.startswith("nest@"):
                nxt = DOMS[DOMS.index(D) + 1]
                tr, qr, ref = hyg_in[nxt][:, 0], hyg_in[nxt][:, 1], f"inflow of {nxt}"
            else:
                tr, qr, ref = hyg_in[D][:, 0], hyg_in[D][:, 1], f"{D} own inflow"
            chk.append({"domain": D, "section": r.section, "s_km": r.s_km, "reference": ref,
                        "peak_triton_m3s": round(np.nanmax(q), 1), "peak_ref_m3s": round(np.nanmax(qr), 1),
                        "peak_ratio": round(np.nanmax(q) / np.nanmax(qr), 3),
                        "peak_time_triton_h": round(t[np.nanargmax(q)], 2), "peak_time_ref_h": tr[np.nanargmax(qr)],
                        "arrival10_triton_h": round(arrival(t, q), 2), "arrival10_ref_h": arrival(tr, qr),
                        "min_Q_m3s": round(np.nanmin(q), 1)})
    qdf = pd.DataFrame(qrows)
    qdf.to_csv(os.path.join(out, "section_flows.csv"), index=False)
    chk = pd.DataFrame(chk)
    if len(chk):
        chk["peak_lag_h"] = chk.peak_time_triton_h - chk.peak_time_ref_h
        chk.to_csv(os.path.join(out, "flow_check.csv"), index=False)
        say("\n== section discharge vs reference")
        say(chk.drop(columns=["reference"]).to_string(index=False))

    # 3. seams + 4. edges -------------------------------------------------------
    wse = {}
    edges = []
    for D in DOMS:
        ad = os.path.join(base, "build", "output", f"cahaba_ms_{D}_{run}", "asc")
        mh = sorted(glob.glob(os.path.join(ad, "MH_*_00.out")))
        if not mh:
            continue
        hdr = read_grid_hdr(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.dem"))
        z = rd(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.dem"), skip=6)
        H = rd(mh[-1])
        nr, nc = z.shape
        x0, top = hdr["xllcorner"], hdr["yllcorner"] + nr * hdr["cellsize"]
        r = ((top - cl.y) // 10).astype(int).to_numpy()
        c = ((cl.x - x0) // 10).astype(int).to_numpy()
        ok = (r >= 0) & (r < nr) & (c >= 0) & (c < nc)
        w = np.full(len(cl), np.nan)
        w[ok] = z[r[ok], c[ok]] + H[r[ok], c[ok]]
        w[ok & (H[np.clip(r, 0, nr - 1), np.clip(c, 0, nc - 1)] <= 0)] = np.nan
        wse[D] = w
        ext = np.zeros(z.shape, bool)
        ext[0, :] = ext[-1, :] = ext[:, 0] = ext[:, -1] = True
        bc = np.loadtxt(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.extbc"), delimiter=",",
                        comments="%")
        ob = np.zeros(z.shape, bool)
        if bc[2] == bc[4]:                                   # horizontal outlet segment
            rr = 0 if abs(bc[2] - top) < 1 else nr - 1
            ob[rr, int((bc[1] - x0) // 10):int((bc[3] - x0) // 10)] = True
        else:
            cc = 0 if abs(bc[1] - x0) < 1 else nc - 1
            ob[int((top - bc[4]) // 10):int((top - bc[2]) // 10), cc] = True
        wet_edge = ext & ~ob & (H > a.wet_m)
        edges.append({"domain": D, "MH_file": os.path.basename(mh[-1]), "wet_edge_cells": int(wet_edge.sum()),
                      "max_depth_on_edge_m": round(float(H[ext & ~ob].max()), 3),
                      "max_depth_domain_m": round(float(H.max()), 2),
                      "wet_cells_M": round(float((H > a.wet_m).sum()) / 1e6, 3)})
    edges = pd.DataFrame(edges)
    edges.to_csv(os.path.join(out, "edges.csv"), index=False)
    say("\n== flood reaching the closed domain edges (max depth > %.2f m, outlet excluded)" % a.wet_m)
    say(edges.to_string(index=False))

    seams = []
    s = cl.s_km.to_numpy()
    for D1, D2 in zip(DOMS[:-1], DOMS[1:]):
        if D1 not in wse or D2 not in wse:
            continue
        s0 = dom.loc[D2, "s_from_km"]
        s1 = dom.loc[D1, "s_to_km"] + dom.loc[D1, "end_beyond_map_km"]
        m = (s >= s0) & (s <= s1)
        dif = wse[D1][m] - wse[D2][m]
        k = int(np.argmin(np.abs(s - s0)))
        near = (s >= s0 + 0.5) & (s <= s0 + 1.5)
        seams.append({"seam": f"{D1}|{D2}", "s_seam_km": s0,
                      "dWSE_at_seam_m": round(float(np.nanmean((wse[D1] - wse[D2])[np.abs(s - s0) <= 0.1])), 3),
                      "dWSE_0.5-1.5km_below_m": round(float(np.nanmean((wse[D1] - wse[D2])[near])), 3),
                      "dWSE_overlap_median_m": round(float(np.nanmedian(dif)), 3),
                      "dWSE_overlap_p95_abs_m": round(float(np.nanpercentile(np.abs(dif), 95)), 3),
                      "overlap_km": round(s1 - s0, 1)})
    seams = pd.DataFrame(seams)
    seams.to_csv(os.path.join(out, "seams.csv"), index=False)
    say("\n== seams: max water level, upstream domain minus downstream domain")
    say(seams.to_string(index=False))

    # figure -----------------------------------------------------------------------
    fig, ax = plt.subplots(2, 1, figsize=(15, 11))
    for D, w in wse.items():
        ax[0].plot(s, w, lw=0.8, label=D)
    ax[0].plot(s, cl.bed_m, "k", lw=0.5, label="bed")
    for g, r_ in gs.iterrows():
        ax[0].axvline(r_.s_km, color="0.6", ls=":")
        ax[0].text(r_.s_km, ax[0].get_ylim()[1], g, rotation=90, va="top", fontsize=8)
    ax[0].set(xlabel="distance along main stem [km]", ylabel="max water level [m]", xlim=(0, s.max()),
              title=f"{a.case}: maximum water level along the main stem, by domain")
    ax[0].legend(ncol=7, fontsize=8)
    for (D, nm), g_ in (qdf.groupby(["domain", "section"]) if len(qdf) else []):
        if nm == "inflow_check":
            continue
        ax[1].plot(g_.t_h, g_.Q_m3s, lw=1, label=f"{D} {nm}")
    for g in ["CahabaHts", "Hoover", "Acton", "Helena", "Centreville"]:
        d = pd.read_csv(HMS.format(case=a.case, g=gs.gage_id[g]))
        ax[1].plot(np.arange(1, len(d) + 1), d.iloc[:, 1], "k--", lw=0.7)
    ax[1].set(xlim=(0, 96), xlabel="hour", ylabel="m$^3$/s",
              title="section discharge (solid) vs HMS at gauges (dashed)")
    ax[1].legend(fontsize=8, ncol=4)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "review.png"), dpi=100)
    with open(os.path.join(out, "summary.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
