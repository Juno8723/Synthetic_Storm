"""Post-process one Cahaba main-stem TRITON run (cahaba_ss, Mountain Brook -> Centreville).

Inputs
  result (downloaded from the TRITON directory on the HPC, extracted unchanged):
    data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem/<case>/
      build/output/cahaba_ss_<case>/{asc/MH_xx_00.out, series/*_at_Xsec.txt, performance.txt}
      logs_cahaba_ss/cahaba_ss_<jobid>.{out,err}
  inputs: gauge_inflow_mainstem/hpc_inputs/{sections.csv, input/cahaba_ss/*}
  HMS hydrographs of the same case at the gauges
  setup: gauge_inflow_mainstem/setup/{centerline,gauges_snapped,model_extent}.csv

Rules
  * Max depth = the last MH file (TRITON keeps the running maximum; checked on the
    earlier output: no cell decreases from MH_01 to MH_04).
  * Map cells: depth >= --min-depth (0.01 m). Each cell is given to the nearest
    main-stem centerline point; it is kept only when that point is between
    Mountain Brook (0 km) and Centreville (123.9 km) (model_extent.csv map_from_km..map_to_km).
  * Flood extent / area: depth >= --extent-depth (0.1 m).
  * Section discharge Q(t) = 10 m * sum over the section points of the unit
    discharge normal to the section (row: -QY, column: QX; sign flow_sign_hint).
  * Depth in the channel is the rise above the DEM water surface (no bathymetry).

Checks
  1. run end and run time from the log
  2. section discharge vs reference (HMS at the gauges; at 1 km the model inflow;
     none at xs_72.0km and xs_105.9km)
  3. maximum water level along the main stem
  4. flooded area of the main stem
  5. flood reaching the closed edge of the valid grid (outlet excluded)

Writes data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem/<case>/
  maps/   cahaba_ss_<case>_{max_depth,max_wse}.tif, _extent.gpkg, _area.csv, _maps.png
  review/ section_flows.csv, flow_check.csv, wse_profile.csv, edges.csv,
          review.png, summary.txt
Nothing is overwritten: a non-empty maps/ or review/ folder stops the script.

Usage (from the project root):
  ~/miniforge3/envs/Synthetic_Storm/bin/python scripts/05_triton_postprocess/analyze_triton_gauge_inflow_mainstem.py --case RP100_all
"""
import argparse
import glob
import os
import re

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
from rasterio import features
from rasterio.transform import from_origin
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import shape

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SS = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/hpc_inputs"
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
RES1 = "data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem"
HMS = "data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/{case}/USGS_{g}_simulated_streamflow.csv"
CRS, CELL, NODATA = "EPSG:26916", 10.0, -9999.0
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def read_asc(path, header=True):
    hdr = {}
    if header:
        with open(path) as f:
            for _ in range(6):
                k, v = f.readline().split()
                hdr[k.lower()] = float(v)
    a = pd.read_csv(path, sep=r"\s+", header=None, skiprows=6 if header else 0, dtype=np.float32,
                    engine="c").to_numpy()
    return a, hdr


def arrival(t, q, frac=0.1):
    q = np.asarray(q)
    return t[np.argmax(q >= q[0] + frac * (np.nanmax(q) - q[0]))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True)
    ap.add_argument("--min-depth", type=float, default=0.01)
    ap.add_argument("--extent-depth", type=float, default=0.1)
    ap.add_argument("--wet-m", type=float, default=0.05, help="depth counted as wet on the grid edge")
    ap.add_argument("--res", default=RES1, help="results root (default: gauge_inflow_mainstem outputs)")
    ap.add_argument("--inputs", default=SS, help="hpc_inputs folder (default: gauge_inflow_mainstem inputs)")
    a = ap.parse_args()
    base = os.path.join(a.res, a.case)
    run = os.path.join(base, "build", "output", f"cahaba_ss_{a.case}")
    mdir, rdir = os.path.join(base, "maps"), os.path.join(base, "review")
    for d in (mdir, rdir):
        if os.path.exists(d) and os.listdir(d):
            raise SystemExit(f"{d} is not empty; not overwriting")
    if not os.path.isdir(run):
        raise SystemExit(f"missing {run} (extract the downloaded results first)")
    os.makedirs(mdir, exist_ok=True)
    os.makedirs(rdir, exist_ok=True)
    lines = []

    def say(m=""):
        print(m, flush=True)
        lines.append(m)

    cl = pd.read_csv(os.path.join(SETUP, "centerline.csv"))
    gs = pd.read_csv(os.path.join(SETUP, "gauges_snapped.csv"), dtype={"gage_id": str}).set_index("name")
    ext = pd.read_csv(os.path.join(SETUP, "model_extent.csv")).iloc[0]
    sec = pd.read_csv(os.path.join(a.inputs, "sections.csv"))
    s_beg, s_end = float(ext.map_from_km), float(ext.map_to_km)

    # 1. run end ---------------------------------------------------------------------
    say(f"== {a.case}: cahaba_ss")
    for f in sorted(glob.glob(os.path.join(base, "logs_cahaba_ss", "*.out"))):
        txt = ANSI.sub("", open(f, errors="ignore").read())
        if f"RUN={a.case} " not in txt:
            continue
        ef = f[:-4] + ".err"
        e = ANSI.sub("", open(ef, errors="ignore").read()) if os.path.exists(ef) else ""
        tt = re.findall(r"Time:\s*([0-9.]+)", e)
        ex = re.search(r"RUN EXIT: (\d+)", txt)
        st = re.search(r"start: (.+)", txt)
        en = re.search(r"end: (.+)", txt)
        hrs = ""
        if st and en:
            d = pd.to_datetime(en.group(1).replace(" CST", "")) - pd.to_datetime(st.group(1).replace(" CST", ""))
            hrs = f"  run time {d.total_seconds() / 3600:.2f} h"
        say(f"  {os.path.basename(f)}  last Time {tt[-1] if tt else '?'} s (full = 345600)  "
            f"exit {ex.group(1) if ex else '?'}  {'[OK] Simulation ends' in e}{hrs}")

    # 2. section discharge --------------------------------------------------------------
    sd = os.path.join(run, "series")
    qx = pd.read_csv(os.path.join(sd, "QX_at_Xsec.txt"))
    qy = pd.read_csv(os.path.join(sd, "QY_at_Xsec.txt"))
    t = qx.iloc[:, 0].to_numpy() / 3600
    hyg1 = np.loadtxt(os.path.join(a.inputs, "input", "cahaba_ss", f"cahaba_ss_{a.case}.hyg"), delimiter=",", comments="%")
    qrows, chk, curves = [], [], {}
    for r in sec.itertuples():
        cols = list(range(r.obs_first, r.obs_last + 1))           # column k = observation point k
        q = (-qy.iloc[:, cols].sum(axis=1).to_numpy() if r.orientation.startswith("row")
             else qx.iloc[:, cols].sum(axis=1).to_numpy()) * CELL * r.flow_sign_hint
        qrows += [{"section": r.section, "s_km": r.s_km, "t_h": round(tt, 3), "Q_m3s": qq} for tt, qq in zip(t, q)]
        if r.section in gs.index:
            d = pd.read_csv(HMS.format(case=a.case, g=gs.gage_id[r.section]))
            tr, qr, ref = np.arange(1, len(d) + 1, dtype=float), d.iloc[:, 1].to_numpy(), "HMS"
        elif r.section == "inflow_check":
            tr, qr, ref = hyg1[:, 0], hyg1[:, 1], "model inflow (Mountain Brook)"
        else:
            tr = qr = None
            ref = "none"
        row = {"section": r.section, "s_km": r.s_km, "reference": ref,
               "peak_m3s": round(np.nanmax(q), 1), "time_h": round(t[np.nanargmax(q)], 2),
               "arrival10_h": round(arrival(t, q), 2),
               "peak_ref_m3s": round(np.nanmax(qr), 1) if qr is not None else np.nan,
               "time_ref_h": round(tr[np.nanargmax(qr)], 2) if qr is not None else np.nan}
        row["ratio_to_ref"] = round(row["peak_m3s"] / row["peak_ref_m3s"], 3)
        chk.append(row)
        curves[r.section] = (t, q, tr, qr, ref)
    pd.DataFrame(qrows).to_csv(os.path.join(rdir, "section_flows.csv"), index=False)
    chk = pd.DataFrame(chk)
    chk.to_csv(os.path.join(rdir, "flow_check.csv"), index=False)
    say("\n== section discharge vs reference")
    say(chk.drop(columns=["reference"]).to_string(index=False))
    say("   reference: " + "; ".join(f"{s} = {r}" for s, r in zip(chk.section, chk.reference)))

    # 3-5. grid ------------------------------------------------------------------------------
    say("\n   reading DEM and max depth (37 M cells) ...")
    z, hdr = read_asc(os.path.join(a.inputs, "input", "cahaba_ss", "cahaba_ss.dem"))
    mh = sorted(glob.glob(os.path.join(run, "asc", "MH_*_00.out")))
    if not mh:
        raise SystemExit("no MH file")
    H, _ = read_asc(mh[-1], header=False)
    assert H.shape == z.shape, (H.shape, z.shape)
    valid = z != hdr.get("nodata_value", NODATA)
    nr, nc = z.shape
    x0, top = hdr["xllcorner"], hdr["yllcorner"] + nr * CELL
    say(f"   max depth file {os.path.basename(mh[-1])}; grid {nr} x {nc}; max depth {H[valid].max():.2f} m")

    tree = cKDTree(cl[["x", "y"]].to_numpy())
    s_cl = cl.s_km.to_numpy()
    ii, jj = np.nonzero(valid & (H >= a.min_depth))
    _, near = tree.query(np.column_stack([x0 + (jj + 0.5) * CELL, top - (ii + 0.5) * CELL]))
    s = s_cl[near]
    keep = (s >= s_beg) & ((s < s_end) | np.isclose(s, s_end))
    ii, jj = ii[keep], jj[keep]
    depth = np.full(z.shape, NODATA, np.float32)
    wse = np.full(z.shape, NODATA, np.float32)
    depth[ii, jj] = H[ii, jj]
    wse[ii, jj] = z[ii, jj] + H[ii, jj]

    stem = os.path.join(mdir, f"cahaba_ss_{a.case}")
    tr = from_origin(x0, top, CELL, CELL)
    prof = dict(driver="GTiff", height=nr, width=nc, count=1, crs=CRS, transform=tr, compress="deflate",
                tiled=True, blockxsize=256, blockysize=256)
    with rasterio.open(stem + "_max_depth.tif", "w", dtype="float32", nodata=NODATA, **prof) as f:
        f.write(depth, 1)
        f.update_tags(units="m", meaning="TRITON max depth above the 10 m DEM (in channel: rise above the "
                      "DEM water surface)", case=a.case, min_depth_m=a.min_depth)
    with rasterio.open(stem + "_max_wse.tif", "w", dtype="float32", nodata=NODATA, **prof) as f:
        f.write(wse, 1)
        f.update_tags(units="m NAVD88", meaning="max water surface elevation = DEM + max depth", case=a.case)
    wet = depth >= a.extent_depth
    geoms = [shape(geom) for geom, v in features.shapes(wet.astype(np.uint8), mask=wet, transform=tr)]
    g = gpd.GeoDataFrame({"case": [a.case]}, geometry=[gpd.GeoSeries(geoms, crs=CRS).union_all()], crs=CRS)
    g["depth_threshold_m"] = a.extent_depth
    g["area_km2"] = (g.geometry.area / 1e6).round(3)
    g.to_file(stem + "_extent.gpkg", layer=f"extent_{a.case}", driver="GPKG")

    # 4. flooded area of the main stem
    ka, kb = f"area_depth_ge_{a.min_depth}m_km2", f"area_depth_ge_{a.extent_depth}m_km2"
    hh = H[ii, jj]
    area = pd.DataFrame([{"case": a.case, "from": "MtnBrook", "to": "Centreville", "s_from_km": s_beg, "s_to_km": s_end,
                          ka: round(len(hh) * CELL ** 2 / 1e6, 3), kb: round((hh >= a.extent_depth).sum() * CELL ** 2 / 1e6, 3),
                          "max_depth_m": round(float(hh.max()), 2)}])
    area.to_csv(stem + "_area.csv", index=False)
    say(f"\n== flooded area of the main stem (depth >= {a.extent_depth} m)")
    say(area.drop(columns=["case", "from", "to"]).to_string(index=False))

    # 3. max water level along the main stem
    c = cl[(cl.s_km >= s_beg) & (cl.s_km <= s_end)].copy()
    r_ = ((top - c.y) // CELL).astype(int).to_numpy()
    c_ = ((c.x - x0) // CELL).astype(int).to_numpy()
    ok = (r_ >= 0) & (r_ < nr) & (c_ >= 0) & (c_ < nc)
    w1 = np.full(len(c), np.nan)
    hv = H[r_[ok], c_[ok]]
    w1[ok] = np.where(valid[r_[ok], c_[ok]] & (hv >= a.min_depth), z[r_[ok], c_[ok]] + hv, np.nan)
    c["wse_m"] = w1
    c[["s_km", "x", "y", "bed_m", "wse_m"]].to_csv(os.path.join(rdir, "wse_profile.csv"), index=False)
    gauge_pts = []
    for gname, gr in gs.iterrows():
        k = int(np.argmin(np.abs(c.s_km.to_numpy() - gr.s_km)))
        gauge_pts.append({"gauge": gname, "s_km": gr.s_km, "wse_m": round(c.wse_m.iloc[k], 2)})
    say("\n== max water level at the gauges")
    say(pd.DataFrame(gauge_pts).to_string(index=False))

    # 5. edges of the valid grid
    edge = valid & ~ndimage.binary_erosion(valid, structure=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]),
                                           border_value=0)
    bc = np.loadtxt(os.path.join(a.inputs, "input", "cahaba_ss", "cahaba_ss.extbc"), delimiter=",", comments="%")
    out_seg = np.zeros(z.shape, bool)
    if bc[2] == bc[4]:
        rr = 0 if abs(bc[2] - top) < 1 else nr - 1
        out_seg[rr, int((bc[1] - x0) // CELL):int((bc[3] - x0) // CELL)] = True
    else:
        cc = 0 if abs(bc[1] - x0) < 1 else nc - 1
        out_seg[int((top - bc[4]) // CELL):int((top - bc[2]) // CELL), cc] = True
    ei, ej = np.nonzero(edge & ~out_seg & (H > a.wet_m))
    erows = []
    if len(ei):
        _, n2 = tree.query(np.column_stack([x0 + (ej + 0.5) * CELL, top - (ei + 0.5) * CELL]))
        e = pd.DataFrame({"row": ei, "col": ej, "x": x0 + (ej + 0.5) * CELL, "y": top - (ei + 0.5) * CELL,
                          "s_km_nearest": s_cl[n2], "depth_m": H[ei, ej]})
        e["near"] = pd.cut(e.s_km_nearest, [-1e9, s_beg, s_end, 1e9],
                           labels=["above MtnBrook", "main stem", "below Centreville"])
        erows = e.groupby("near", observed=True).agg(cells=("depth_m", "size"), max_depth_m=("depth_m", "max"),
                                                           s_km_min=("s_km_nearest", "min"),
                                                           s_km_max=("s_km_nearest", "max")).round(2)
        e.round(3).to_csv(os.path.join(rdir, "edges.csv"), index=False)
    say(f"\n== flood on the closed edge of the valid grid (depth > {a.wet_m} m, outlet excluded): {len(ei)} cells")
    if len(ei):
        say(erows.to_string())

    # figures ------------------------------------------------------------------------------------
    fig, ax = plt.subplots(2, 1, figsize=(15, 11), gridspec_kw={"height_ratios": [2, 2]})
    ax[0].plot(c.s_km, c.bed_m, "k", lw=.5, label="bed (DEM)")
    ax[0].plot(c.s_km, c.wse_m, color="#1f4e9c", lw=1, label="max water level")
    ax[0].set(ylabel="max water level [m NAVD88]", xlim=(s_beg, s_end), xlabel="distance along main stem [km]",
              title=f"{a.case}: maximum water level along the main stem")
    for gname, gr in gs.iterrows():
        ax[0].axvline(gr.s_km, color="0.85", lw=.6)
        ax[0].text(gr.s_km, ax[0].get_ylim()[1], gname, rotation=90, va="top", fontsize=8)
    ax[0].legend()
    cols = plt.cm.tab10.colors
    for k, nm in enumerate([n for n in sec.section if n != "inflow_check"]):
        t_, q_, tr_, qr_, ref = curves[nm]
        ax[1].plot(t_, q_, color=cols[k], lw=1.6, label=f"{nm}")
        if qr_ is not None:
            ax[1].plot(tr_, qr_, color=cols[k], lw=.8, ls=":")
    ax[1].set(xlim=(0, 96), xlabel="hour", ylabel="m$^3$/s",
              title="section discharge: TRITON (solid), HMS (dotted)")
    ax[1].legend(fontsize=8, ncol=4)
    fig.tight_layout()
    fig.savefig(os.path.join(rdir, "review.png"), dpi=100)
    plt.close(fig)

    st = 4
    fig, ax = plt.subplots(1, 1, figsize=(9, 11))
    ax = [ax]
    ext = (x0 / 1e3, (x0 + nc * CELL) / 1e3, (top - nr * CELL) / 1e3, top / 1e3)
    dd = depth[::st, ::st]
    im = ax[0].imshow(np.where(dd > 0, dd, np.nan), cmap="Blues", vmin=0, vmax=8, extent=ext, interpolation="nearest")
    ax[0].contour(valid[::st, ::st], levels=[.5], colors="0.5", linewidths=.4, extent=ext, origin="upper")
    plt.colorbar(im, ax=ax[0], shrink=.6, label="max flood depth above DEM [m]")
    ax[0].set(title=f"{a.case}: max flood depth (4x subsampled)", xlabel="UTM16N x [km]", ylabel="y [km]")
    if len(ei):
        ax[0].plot(e.x / 1e3, e.y / 1e3, "r.", ms=2, label="wet edge cells")
        ax[0].legend()
    fig.tight_layout()
    fig.savefig(stem + "_maps.png", dpi=90)
    plt.close(fig)

    with open(os.path.join(rdir, "summary.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    for p in sorted(glob.glob(stem + "_*") + glob.glob(os.path.join(rdir, "*"))):
        print(f"wrote {p} ({os.path.getsize(p) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
