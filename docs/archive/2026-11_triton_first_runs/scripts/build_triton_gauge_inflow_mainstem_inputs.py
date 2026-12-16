"""
TRITON inputs for the Cahaba main stem, gauge-driven (gauge inflow), all domains
of gauge_inflow_mainstem/setup/domains_proposal.csv (D1-D6).

Inputs (read only)
  gauge_inflow_mainstem/setup/{domains_proposal,centerline,gauges_snapped,junctions}.csv
    (scripts/04_triton_input/build_triton_gauge_inflow_mainstem_setup.py, *_tributaries.py)
  HMS hydrographs: data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/<case>/
  USGS daily flows: data/raw/usgs_nwis/<gage>_dv_00060.rdb
  DEM: 10 m HUC8-masked 03150202_masked.tif (same as the pilot)

Flows (all derived from the HMS gauge hydrographs; nothing is calibrated)
  - Incremental-flow reaches: MtnBrook->CahabaHts, CahabaHts->Acton (Hoover
    is a check point only; in HMS the Hoover->Acton reach delays the peak
    by ~2 h over 3.5 km, which a translation cannot reproduce),
    Acton->Helena, Helena->Centreville.
  - Celerity c per case: inverse slope of a linear fit of HMS peak time vs
    main-stem distance at the five gauges MtnBrook..Helena (Centreville is
    excluded: its peak is earlier than Helena's because of local inflow).
  - Local flow of a reach (as it arrives at the downstream gauge):
      dQ(t) = Q_dn(t) - Q_up(t - L_reach / c); negative values set to 0
      (the added volume is reported).
  - Junction j (junctions.csv, drainage-area weight w_j in its reach):
      q_j(t) = w_j * dQ(t)   (drainage-area-ratio transfer, no time shift; a
      shift back by the junction->gauge travel time would start tributaries
      before the storm in the 79 km Helena->Centreville reach). Effect: local
      flow from distant junctions may reach the downstream gauge late; checked
      against HMS at the gauges.
  - Domain inflow at a gauge: Q_HMS(t). At a nesting point n (no gauge):
      Q_n(t) = Q_up(t - (s_n - s_up)/c) + sum_{j upstream of n} q_j(t - (s_n - s_j)/c)
    i.e. the same translation rule; nested domains do not depend on each
    other and can run in parallel.
  - No base flow and no spin-up (decided 2026-11-18). The DEM has no
    bathymetry: the channel "bed" is the water surface at the survey, so the
    normal river is already in the terrain. Adding base flow would count it
    twice. The HMS hydrographs carry practically storm runoff only (first
    values 0.05-0.1 m3/s), which matches the bathymetry-free approach of
    Chone et al. (2018, E3S Web Conf. 40, 06005: design discharge minus the
    discharge at the DEM survey). Runs start from the dry DEM.
  - Time: HMS series start at 01:00; a t = 0 h row repeats the first value.

Geometry per domain
  - DEM window = domain rectangle; NoData (outside HUC8) -> wall (max + 100 m).
  - Upstream wall: the valley floor upstream of the inflow is closed. Cells
    lower than inflow bed + --wall-rise-m whose nearest main-stem cell lies
    more than --wall-offset-m upstream of the inflow cell become wall
    (max + 100 m), so the gauge (or nesting point) is the upstream boundary.
    Leak check: no upstream main-stem cell may stay connected to the inflow
    below that level.
  - Outlet: extbc type 2 (normal slope = local 5 km centreline bed slope)
    on the edge where the main stem leaves the rectangle, over the
    contiguous edge cells lower than exit bed + --outlet-rise-m.
  - Manning n constant --n (pilot value; calibration against USGS ratings
    is a later step).
  - Observation points: stage points at the gauges in the domain, plus
    cross-sections (one domain row or column through the main stem, ending
    at ground --section-rise-m above the bed) at every gauge / nesting point
    downstream of the inflow, for section discharge (sum of q * 10 m).

Writes docs/archive/2026-11_triton_first_runs/triton_inputs/hpc_inputs/
  input/cahaba_ms_<D>/  dem, mann, src, obs, extbc, hyg + cfg per run
  run_cahaba_ms.sbatch, submit_cahaba_ms.sh
  domain_inputs.csv, sources.csv, sections.csv, flows_summary.csv, domain_checks.png
  upload/cahaba_ms_upload.tar.gz
"""

import argparse
import os
import sys
import tarfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
from rasterio.windows import from_bounds  # noqa: E402

sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../scripts', d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis", "../docs/archive/2026-11_triton_first_runs/scripts")]
from triton_common import flood_connected, lowest_path  # noqa: E402

DEM = ("<DEM_ROOT>/"
       "bil_03150202/03150202_Dem/03150202_masked.tif")
MS = "docs/archive/2026-11_triton_first_runs/triton_inputs"
ROOT = os.path.join(MS, "hpc_inputs")
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
HMS = "data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/{case}/USGS_{g}_simulated_streamflow.csv"
NWIS = "data/raw/usgs_nwis/{g}_dv_00060.rdb"
NAME = "cahaba_ms"
HPC_TRITON = "<TRITON_HPC_DIR>"
CASES = ["RP010_all", "RP100_all", "RP500_all", "RP100_Q1", "RP100_Q4"]
FIT_GAUGES = ["MtnBrook", "CahabaHts", "Hoover", "Acton", "Helena"]
REACHES = [("MtnBrook", "CahabaHts"), ("CahabaHts", "Acton"), ("Acton", "Helena"), ("Helena", "Centreville")]

CFG = """#---------------------------------------------------------------------------
# TRITON config - Cahaba main stem, gauge-driven (gauge inflow), domain {dom}, run {run}
# Generated by docs/archive/2026-11_triton_first_runs/scripts/build_triton_gauge_inflow_mainstem_inputs.py
# Format as input/cahaba_pilot_v2 (TRITON d531ddc)
#---------------------------------------------------------------------------
dem_filename="input/{name}_{dom}/{name}_{dom}.dem"
output_folder="output/{name}_{dom}_{run}"
#---------------------------------------------------------------------------
input_format=ASC
outfile_pattern="%s/%s/%s_%02d_%02d"
output_format=ASC
output_option=SEQ

#---------------------------------------------------------------------------
# Sources: inflow (gauge or nesting point) + tributary junctions
#---------------------------------------------------------------------------
num_sources={nsrc}
hydrograph_filename="input/{name}_{dom}/{name}_{dom}_{run}.hyg"
src_loc_file="input/{name}_{dom}/{name}_{dom}.src"

#---------------------------------------------------------------------------
# Manning (constant, pilot value)
#---------------------------------------------------------------------------
n_infile="input/{name}_{dom}/{name}_{dom}.mann"

#---------------------------------------------------------------------------
# External boundary: outlet, normal slope
#---------------------------------------------------------------------------
num_extbc=1
extbc_dir="input/{name}_{dom}/"
extbc_file="input/{name}_{dom}/{name}_{dom}.extbc"

#---------------------------------------------------------------------------
# Observation points: gauge stage points + cross-sections (sections.csv)
#---------------------------------------------------------------------------
time_series_flag=1
observation_loc_file="input/{name}_{dom}/{name}_{dom}.obs"

#---------------------------------------------------------------------------
# Output
#---------------------------------------------------------------------------
print_option=h
max_value_print_option=h
sim_start_time=0
sim_duration={sim_s}
checkpoint_id=0
time_increment_fixed=0
time_step=0.01
print_interval={print_s}
print_observation=600
it_print=5000

#---------------------------------------------------------------------------
# Initial depth: {h_note}
#---------------------------------------------------------------------------
h_infile="{h_infile}"
qx_infile=""
qy_infile=""

#---------------------------------------------------------------------------
# Other parameters (as the pilot)
#---------------------------------------------------------------------------
it_count=0
courant=0.5
hextra=0.001
gpu_direct_flag=0
domain_decomposition=static
factor_interval_domain_decomposition=2
open_boundaries=0
"""

SBATCH = """#!/bin/bash
# Cahaba main stem (gauge inflow). Usage (from {triton}):
#   sbatch run_{name}.sbatch <D1..D6> <RP010_all|RP100_all|RP500_all|RP100_Q1|RP100_Q4>
# or use submit_{name}.sh. Same partition, modules, env and launcher as the pilot.
#SBATCH -J triton_{name}
#SBATCH -p amd
#SBATCH -N 1
#SBATCH -n 8
#SBATCH -c 4
#SBATCH -t 10:00:00
#SBATCH -o {triton}/logs_{name}/{name}_%j.out
#SBATCH -e {triton}/logs_{name}/{name}_%j.err

DOM=${{1:?usage: sbatch run_{name}.sbatch <D1..D6> <case>}}
RUN=${{2:?usage: sbatch run_{name}.sbatch <D1..D6> <case>}}

cd {triton}/build

module purge
module load Anaconda3/2025.06-1
source $(conda info --base)/etc/profile.d/conda.sh
conda activate Triton

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OMP_PROC_BIND=spread
export OMP_PLACES=threads

mkdir -p output/{name}_${{DOM}}_${{RUN}}
echo "DOM=$DOM RUN=$RUN  start: $(date)"
./triton_run.sh ./input/{name}_${{DOM}}/{name}_${{DOM}}_${{RUN}}.cfg "mpirun -n 8"
echo "RUN EXIT: $?  end: $(date)"
"""

SUBMIT = """#!/bin/bash
# Submit <case> for the given domains, in N parallel chains (no spin-up; dry start).
# Each job uses 32 CPUs (8 MPI x 4 threads), so at most N*32 CPUs at a time.
# Usage (from {triton}):  bash submit_{name}.sh <case> <N chains> <domains...>
#   e.g. bash submit_{name}.sh RP100_all 2 D1 D2 D3 D4 D5 D6
CASE=${{1:?case}}; N=${{2:?number of parallel chains}}; shift 2
DOMS=("$@")
mkdir -p {triton}/logs_{name}
cd {triton}
declare -a LAST
i=0
for D in "${{DOMS[@]}}"; do
  k=$(( i % N ))
  DEP=""
  [ -n "${{LAST[$k]}}" ] && DEP="--dependency=afterany:${{LAST[$k]}}"
  j=$(sbatch --parsable $DEP run_{name}.sbatch $D $CASE)
  echo "$D: $CASE $j (chain $k)"
  LAST[$k]=$j
  i=$((i+1))
done
squeue -u $USER
"""


def usgs_median(g, since):
    d = pd.read_csv(NWIS.format(g=g), sep="\t", comment="#", dtype=str).iloc[1:]
    c = [x for x in d.columns if x.endswith("_00060_00003")][0]
    q = pd.to_numeric(d[c], errors="coerce") * 0.0283168
    return float(q[pd.to_datetime(d.datetime) >= since].dropna().median())


def read_hms(case, g):
    q = pd.read_csv(HMS.format(case=case, g=g)).Simulated_Streamflow.to_numpy()
    return np.r_[q[0], q]                      # t = 0..168 h


def shift(q, t, dt):
    """q(t - dt) on the hourly grid t (linear interpolation, end values held)"""
    return np.interp(t - dt, t, q, left=q[0], right=q[-1])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=float, default=0.035)
    ap.add_argument("--wall-offset-m", type=float, default=50.0)
    ap.add_argument("--wall-rise-m", type=float, default=25.0)
    ap.add_argument("--outlet-rise-m", type=float, default=15.0)
    ap.add_argument("--section-rise-m", type=float, default=15.0)
    ap.add_argument("--sim-hours", type=float, default=96.0)
    ap.add_argument("--print-hours", type=float, default=6.0)
    a = ap.parse_args()

    dom = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv")
    cl = pd.read_csv(os.path.join(SETUP, "centerline.csv"))
    gs = pd.read_csv(os.path.join(SETUP, "gauges_snapped.csv"), dtype={"gage_id": str}).set_index("name")
    jn = pd.read_csv(os.path.join(SETUP, "junctions.csv"))
    s_cl = cl.s_km.to_numpy()
    gid = gs.gage_id.to_dict()
    s_g = gs.s_km.to_dict()

    # incremental-flow reach of each junction (Hoover merged into CahabaHts->Acton)
    jn["reach_from"] = jn.reach_from.replace({"Hoover": "CahabaHts"})
    jn["reach_to"] = jn.reach_to.replace({"Hoover": "Acton"})
    jn["w"] = jn.A_total_km2 / jn.groupby(["reach_from", "reach_to"]).A_total_km2.transform("sum")


    t = np.arange(0, 169, dtype=float)
    flows, fsum = {}, []
    for case in CASES:
        Q = {k: read_hms(case, gid[k]) for k in gs.index}
        tp = np.array([t[np.argmax(Q[k])] for k in FIT_GAUGES])
        sp = np.array([s_g[k] for k in FIT_GAUGES])
        kfit = np.polyfit(sp, tp, 1)[0]                      # h per km
        c_kmh = 1.0 / kfit
        dq = {}
        for up, dn in REACHES:
            d = Q[dn] - shift(Q[up], t, (s_g[dn] - s_g[up]) / c_kmh)
            neg = -d[d < 0].sum()
            dq[(up, dn)] = np.maximum(d, 0.0)
            fsum.append({"case": case, "celerity_ms": round(c_kmh / 3.6, 3),
                         "fit_r": round(np.corrcoef(sp, tp)[0, 1], 3), "reach": f"{up}->{dn}",
                         "lag_h": round((s_g[dn] - s_g[up]) / c_kmh, 2),
                         "dQ_peak_m3s": round(d.max(), 1),
                         "clipped_volume_pct_of_dQ": round(neg / d[d > 0].sum() * 100, 1),
                         "clipped_volume_pct_of_Qdn": round(neg / Q[dn].sum() * 100, 2)})
        qj = {}
        for r in jn.itertuples():
            # drainage-area-ratio transfer, no time shift (shifting back by the junction ->
            # gauge travel time put Centreville-time flows into tributaries near Helena at
            # t = 0, i.e. before the storm, and cut volume before t = 0)
            qj[r.junction] = r.w * dq[(r.reach_from, r.reach_to)]
        flows[case] = dict(Q=Q, qj=qj, c=c_kmh)
    fsum = pd.DataFrame(fsum)

    with rasterio.open(DEM) as src_:
        tif_tf = src_.transform
    out_root = os.path.join(ROOT, "input")
    os.makedirs(out_root, exist_ok=True)
    rows_info, rows_src, rows_sec = [], [], []
    fig, axs = plt.subplots(2, 3, figsize=(18, 12))

    for di, d in dom.iterrows():
        D = d.domain
        with rasterio.open(DEM) as src_:
            win = from_bounds(d.x_min, d.y_min, d.x_max, d.y_max, transform=tif_tf).round_offsets().round_lengths()
            zm = src_.read(1, window=win, masked=True).astype("float64")
            tf = src_.window_transform(win)
        valid = ~np.ma.getmaskarray(zm)
        z0 = zm.filled(np.nan)
        nr, nc = z0.shape
        x0, y0, res = tf.c, tf.f, tf.a
        assert abs(x0 - d.x_min) < 1e-6 and abs(y0 - d.y_max) < 1e-6
        wall_z = float(np.nanmax(z0)) + 100.0
        z = np.where(valid, z0, wall_z)
        rc = lambda x, y: (int((y0 - y) // res), int((x - x0) // res))  # noqa: E731
        xy = lambda r, c: (x0 + (c + 0.5) * res, y0 - (r + 0.5) * res)  # noqa: E731
        inside = lambda r, c: 0 <= r < nr and 0 <= c < nc  # noqa: E731

        i_a = int(np.argmin(np.abs(s_cl - d.s_from_km)))
        i_m = int(np.argmin(np.abs(s_cl - d.s_to_km)))
        s_end = d.s_to_km + d.end_beyond_map_km
        i_b = int(np.argmin(np.abs(s_cl - s_end)))
        cr = [rc(x, y) for x, y in zip(cl.x, cl.y)]          # centreline in domain row/col
        src_rc = cr[i_a]
        bed = z[src_rc]

        # --- upstream wall ------------------------------------------------
        if i_a > 0:                                           # upstream main stem known
            up = [cr[k] for k in range(i_a, -1, -1) if inside(*cr[k])]
        else:                                                 # D1: path to the lowest edge cell away from the exit
            edge = np.zeros(z.shape, bool)
            edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
            ex_r, ex_c = cr[i_b]
            far = np.hypot(*np.mgrid[0:nr, 0:nc] - np.array([ex_r, ex_c])[:, None, None]) * res > 5000
            cand = edge & far & valid
            ent = np.unravel_index(np.argmin(np.where(cand, z, np.inf)), z.shape)
            gm = np.zeros(z.shape, bool)
            gm[src_rc] = True
            up = lowest_path(z, ent, gm)[::-1]                # searched upward from the entry, reversed
        su = np.r_[0, np.cumsum(res * np.hypot(*np.diff(np.array(up), axis=0).T))]
        # wall = the whole valley floor upstream of the inflow: cells lower than inflow bed +
        # wall_rise whose nearest main-stem cell (upstream path or downstream centreline in the
        # domain) lies more than wall_offset upstream of the inflow cell. A straight wall across
        # the valley leaked where the upstream river leaves the domain close to the inflow (D3).
        down = [cr[k] for k in range(i_a, len(cr)) if inside(*cr[k])]
        pts = np.array(up + down)
        is_up = np.r_[su > a.wall_offset_m, np.zeros(len(down), bool)]
        lab_ = np.zeros(z.shape, np.int64)
        lab_[pts[:, 0], pts[:, 1]] = np.arange(1, len(pts) + 1)
        from scipy import ndimage
        _, (ir, ic) = ndimage.distance_transform_edt(lab_ == 0, return_indices=True)
        near = lab_[ir, ic] - 1
        wmask = valid & (z < bed + a.wall_rise_m) & is_up[near]
        wall_cells = set(map(tuple, np.argwhere(wmask)))
        z[wmask] = wall_z
        k = int(np.searchsorted(su, a.wall_offset_m))
        reach = flood_connected(z < bed + a.wall_rise_m, src_rc)
        beyond = [p_ for p_ in up[k + 5:] if inside(*p_)]
        leak = any(reach[p_] for p_ in beyond)
        if leak:
            raise RuntimeError(f"{D}: wall leaks - inflow region connects to the upstream main stem")

        # --- outlet ---------------------------------------------------------
        k_ex = next(k for k in range(i_b, len(cr)) if not inside(*cr[k]))
        r_e, c_e = cr[k_ex - 1]
        r_e, c_e = min(max(r_e, 0), nr - 1), min(max(c_e, 0), nc - 1)
        dist_e = {"N": r_e, "S": nr - 1 - r_e, "W": c_e, "E": nc - 1 - c_e}
        side = min(dist_e, key=dist_e.get)
        line = {"N": z[0, :], "S": z[-1, :], "W": z[:, 0], "E": z[:, -1]}[side]
        pos = c_e if side in "NS" else r_e
        zex = line[pos]
        lo = pos
        while lo > 0 and line[lo - 1] <= zex + a.outlet_rise_m:
            lo -= 1
        hi = pos
        while hi < len(line) - 1 and line[hi + 1] <= zex + a.outlet_rise_m:
            hi += 1
        yb, yt = y0 - nr * res, y0
        if side in "NS":
            yy = yt if side == "N" else yb
            seg = (x0 + lo * res, yy, x0 + (hi + 1) * res, yy)
        else:
            xx = x0 if side == "W" else x0 + nc * res
            seg = (xx, yt - (hi + 1) * res, xx, yt - lo * res)
        slope_out = float(cl.bed_slope_5km.iloc[k_ex - 1])

        # --- sources ----------------------------------------------------------
        jd = jn[(jn.s_km > d.s_from_km) & (jn.s_km <= s_end)]
        start = d["from"]
        is_gauge = start in gs.index
        srcs = [("inflow_" + start, *xy(*src_rc))] + [(r.junction, *xy(*rc(r.x, r.y))) for r in jd.itertuples()]

        def inflow(case):
            F = flows[case]
            if is_gauge:
                return F["Q"][start].copy()
            up_g, dn_g = "Helena", "Centreville"            # nesting points lie in this reach
            q = shift(F["Q"][up_g], t, (d.s_from_km - s_g[up_g]) / F["c"])
            for r in jn[(jn.reach_from == up_g) & (jn.s_km < d.s_from_km)].itertuples():
                q += shift(F["qj"][r.junction], t, (d.s_from_km - r.s_km) / F["c"])
            return q


        # --- observation points: stage at gauges + sections -------------------
        obs, kind = [], []
        g_in = [g for g in gs.index if d.s_from_km - 1e-6 <= s_g[g] <= s_end and inside(*rc(gs.x_snap[g], gs.y_snap[g]))]
        for g in g_in:
            obs.append(rc(gs.x_snap[g], gs.y_snap[g]))
            kind.append(("stage", g))
        sec_targets = [(g, s_g[g]) for g in g_in if s_g[g] > d.s_from_km + 0.5]
        if not is_gauge:
            pass
        if d.map_to not in gs.index:
            sec_targets.append((d.map_to, d.s_to_km))
        sec_targets.append(("inflow_check", d.s_from_km + 1.0))
        for nm, s_t in sec_targets:
            kk = int(np.argmin(np.abs(s_cl - s_t)))
            r0, c0 = cr[kk]
            dr = cr[min(kk + 10, len(cr) - 1)][0] - cr[max(kk - 10, 0)][0]
            dc = cr[min(kk + 10, len(cr) - 1)][1] - cr[max(kk - 10, 0)][1]
            horiz = abs(dr) >= abs(dc)                       # flow mostly N-S -> a row segment
            zb = z[r0, c0]
            cells = [(r0, c0)]
            for sgn in (1, -1):
                st = 1
                while True:
                    r, c = (r0, c0 + sgn * st) if horiz else (r0 + sgn * st, c0)
                    if not inside(r, c) or z[r, c] > zb + a.section_rise_m:
                        break
                    cells.append((r, c))
                    st += 1
            cells.sort()
            i0 = len(obs)
            obs += cells
            kind += [("section", nm)] * len(cells)
            rows_sec.append({"domain": D, "section": nm, "s_km": round(s_cl[kk], 2),
                             "orientation": "row (sum -QY*dx, southward +)" if horiz else "column (sum QX*dy, eastward +)",
                             "flow_sign_hint": int(np.sign(dr if horiz else dc)) if (dr if horiz else dc) != 0 else 1,
                             "obs_first": i0 + 1, "obs_last": len(obs), "n_points": len(cells),
                             "width_m": len(cells) * res})

        # --- write --------------------------------------------------------------
        od = os.path.join(out_root, f"{NAME}_{D}")
        os.makedirs(od, exist_ok=True)
        p = lambda fn: os.path.join(od, f"{NAME}_{D}{fn}")  # noqa: E731
        with open(p(".dem"), "w") as f:
            f.write(f"ncols         {nc}\nnrows         {nr}\nxllcorner     {x0:.3f}\n"
                    f"yllcorner     {y0 - nr * res:.3f}\ncellsize      {res:g}\nNODATA_value  -9999\n")
            np.savetxt(f, z, fmt="%.3f")
        with open(p(".mann"), "w") as f:
            np.savetxt(f, np.full(z.shape, a.n), fmt="%.4f")
        with open(p(".src"), "w") as f:
            f.write("%X-Location,Y-Location  (order = hyg columns; see sources.csv)\n")
            for _, x_, y_ in srcs:
                f.write(f"{x_:.3f},{y_:.3f}\n")
        with open(p(".obs"), "w") as f:
            f.write("%X-Location,Y-Location  (stage points, then sections; see sections.csv)\n")
            for r, c in obs:
                f.write("{:.3f},{:.3f}\n".format(*xy(r, c)))
        with open(p(".extbc"), "w") as f:
            f.write("% BC Type, X1, Y1, X2, Y2, BC\n")
            f.write(f"2,{seg[0]:.3f},{seg[1]:.3f},{seg[2]:.3f},{seg[3]:.3f},{slope_out:.6f}\n")
        hdr = "% time_h " + " ".join(n for n, _, _ in srcs)
        for case in CASES:
            F = flows[case]
            cols = [inflow(case)] + [F["qj"][j] for j in jd.junction]
            M = np.column_stack([t] + cols)
            with open(p(f"_{case}.hyg"), "w") as f:
                f.write(f"% {D} {case}: HMS-derived inflow + junction local flows [m3/s], no base flow\n{hdr}\n")
                np.savetxt(f, M, fmt="%.4f", delimiter=",")
            with open(p(f"_{case}.cfg"), "w") as f:
                f.write(CFG.format(dom=D, run=case, name=NAME, nsrc=len(srcs), sim_s=int(a.sim_hours * 3600),
                                   print_s=int(a.print_hours * 3600),
                                   h_note="dry DEM (DEM water surface = normal river; no base flow)",
                                   h_infile=""))
            if case == "RP100_all":
                for (nm, x_, y_), col in zip(srcs, cols):
                    rows_src.append({"domain": D, "source": nm, "x": round(x_, 1), "y": round(y_, 1),
                                     "RP100_all_peak_m3s": round(col.max(), 1),
                                     "RP100_all_peak_h": t[np.argmax(col)]})
        rows_info.append({"domain": D, "from": d["from"], "map_to": d.map_to, "rows": nr, "cols": nc,
                          "cells_M": round(nr * nc / 1e6, 2), "n_sources": len(srcs), "n_obs": len(obs),
                          "wall_cells": len(wall_cells), "outlet_side": side,
                          "outlet_width_m": (hi - lo + 1) * res, "outlet_slope": round(slope_out, 6),
                          "nodata_fraction": round(1 - valid.mean(), 2)})

        ax = axs.ravel()[di]
        ext = [x0, x0 + nc * res, y0 - nr * res, y0]
        ax.imshow(np.ma.masked_where(z >= wall_z, z), extent=ext, cmap="terrain")
        wc = np.array([xy(r, c) for r, c in wall_cells])
        ax.plot(wc[:, 0], wc[:, 1], "k.", ms=1)
        ax.plot([seg[0], seg[2]], [seg[1], seg[3]], "r", lw=4)
        sx = np.array([s_[1:] for s_ in srcs])
        ax.plot(sx[0, 0], sx[0, 1], "b^", ms=9)
        ax.plot(sx[1:, 0], sx[1:, 1], "mo", ms=5)
        ob = np.array([xy(r, c) for (r, c), kd in zip(obs, kind) if kd[0] == "section"])
        if len(ob):
            ax.plot(ob[:, 0], ob[:, 1], "y.", ms=1)
        ax.set_title(f"{D}: {d['from']} -> {d.map_to}  ({nr}x{nc})", fontsize=10)

    info = pd.DataFrame(rows_info)
    info.to_csv(os.path.join(ROOT, "domain_inputs.csv"), index=False)
    pd.DataFrame(rows_src).to_csv(os.path.join(ROOT, "sources.csv"), index=False)
    pd.DataFrame(rows_sec).to_csv(os.path.join(ROOT, "sections.csv"), index=False)
    fsum.to_csv(os.path.join(ROOT, "flows_summary.csv"), index=False)
    fig.suptitle("blue ^ inflow, magenta o junctions, black wall, red outlet, yellow sections")
    fig.tight_layout()
    fig.savefig(os.path.join(ROOT, "domain_checks.png"), dpi=90)
    with open(os.path.join(ROOT, f"run_{NAME}.sbatch"), "w") as f:
        f.write(SBATCH.format(name=NAME, triton=HPC_TRITON))
    with open(os.path.join(ROOT, f"submit_{NAME}.sh"), "w") as f:
        f.write(SUBMIT.format(name=NAME, triton=HPC_TRITON))

    print(info.to_string(index=False))
    print("\nflows (RP100_all):")
    print(fsum[fsum.case == "RP100_all"].to_string(index=False))
    print("\nclipped volume, all cases (% of downstream gauge volume):")
    print(fsum.pivot(index="reach", columns="case", values="clipped_volume_pct_of_Qdn").to_string())
    print("\nsections:")
    print(pd.DataFrame(rows_sec)[["domain", "section", "s_km", "orientation", "n_points"]].to_string(index=False))

    os.makedirs(os.path.join(ROOT, "upload"), exist_ok=True)
    tar_path = os.path.join(ROOT, "upload", f"{NAME}_upload.tar.gz")
    with tarfile.open(tar_path, "w:gz") as tz:
        for D in dom.domain:
            tz.add(os.path.join(out_root, f"{NAME}_{D}"), arcname=f"input/{NAME}_{D}")
        for fn in (f"run_{NAME}.sbatch", f"submit_{NAME}.sh"):
            tz.add(os.path.join(ROOT, fn), arcname=fn)
    print("wrote", tar_path, f"{os.path.getsize(tar_path) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
