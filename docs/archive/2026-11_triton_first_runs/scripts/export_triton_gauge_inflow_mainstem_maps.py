"""GIS flood maps for the Cahaba main-stem TRITON runs (gauge inflow, domains D1-D6).

For one case it joins the six domain results into one map of the main stem
(Mountain Brook -> Centreville) and writes files that open in QGIS/ArcGIS.

How the domains are joined
  Each grid cell is given to the main-stem point closest to it (centerline.csv).
  The cell is taken from the domain whose map reach (domains_proposal.csv,
  s_from_km <= s < s_to_km) contains that point. So every cell comes from
  exactly one domain, and the backwater extensions below each reach are not used.
  Cells nearer to the main stem upstream of Mountain Brook or downstream of
  Centreville are left out.

What the values mean
  Depth is the TRITON maximum depth (MH_xx_00.out) above the 10 m DEM.
  In the river channel the DEM is the water surface at the DEM survey, so
  the depth there is the rise above that water surface, not the full depth.
  WSE = DEM + depth (m NAVD88).

Inputs
  gauge_inflow_mainstem/setup/{centerline,domains_proposal}.csv
  gauge_inflow_mainstem_6domains/hpc_inputs/input/cahaba_ms_<D>/cahaba_ms_<D>.dem
  triton_outputs/.../gauge_inflow_mainstem/<case>/build/output/cahaba_ms_<D>_<run>/asc/MH_*_00.out

Writes triton_outputs/.../gauge_inflow_mainstem/<case>/maps/  (EPSG:26916, 10 m)
  cahaba_ms_<case>_max_depth.tif   max depth [m], cells deeper than --min-depth
  cahaba_ms_<case>_max_wse.tif     max water surface elevation [m NAVD88]
  cahaba_ms_<case>_domain.tif      domain number (1-6) used for each cell
  cahaba_ms_<case>_extent.gpkg     flood extent polygons (depth >= --extent-depth)
  cahaba_ms_<case>_area_by_reach.csv
  cahaba_ms_<case>_maps.png        quick look

Usage: python docs/archive/2026-11_triton_first_runs/scripts/export_triton_gauge_inflow_mainstem_maps.py --case RP100_all [--run RP100_all_huv]
"""
import argparse
import glob
import os

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
import rasterio
from rasterio import features
from rasterio.transform import from_origin
from scipy.spatial import cKDTree
from shapely.geometry import shape

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MS = "docs/archive/2026-11_triton_first_runs/triton_inputs"
INP = os.path.join(MS, "hpc_inputs")
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
RES = "docs/archive/2026-11_triton_first_runs/triton_outputs"
CRS = "EPSG:26916"
CELL = 10.0
NODATA = -9999.0


def read_asc(path, header):
    skip = 6 if header else 0
    hdr = {}
    if header:
        with open(path) as f:
            for _ in range(6):
                k, v = f.readline().split()
                hdr[k.lower()] = float(v)
    a = pd.read_csv(path, sep=r"\s+", header=None, skiprows=skip, dtype=np.float32).to_numpy()
    return a, hdr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="RP100_all")
    ap.add_argument("--run", default=None, help="run name on the HPC (default = case, e.g. RP010_all_huv)")
    ap.add_argument("--min-depth", type=float, default=0.01, help="depth kept in the rasters [m]")
    ap.add_argument("--extent-depth", type=float, default=0.1, help="depth for the extent polygon [m]")
    a = ap.parse_args()
    run = a.run or a.case
    base = os.path.join(RES, a.case)
    out = os.path.join(base, "maps")
    os.makedirs(out, exist_ok=True)
    stem = os.path.join(out, f"cahaba_ms_{a.case}")
    if glob.glob(stem + "_*"):
        raise SystemExit(f"{out} already has maps for {a.case}; not overwriting")

    cl = pd.read_csv(os.path.join(SETUP, "centerline.csv"))
    dom = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv")
    tree = cKDTree(cl[["x", "y"]].to_numpy())
    s_cl = cl.s_km.to_numpy()

    # read every domain; mosaic extent = union of domain windows
    grids = []
    for k, r in enumerate(dom.itertuples(), start=1):
        D = r.domain
        z, hdr = read_asc(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.dem"), True)
        mh = sorted(glob.glob(os.path.join(base, "build", "output", f"cahaba_ms_{D}_{run}", "asc", "MH_*_00.out")))
        if not mh:
            raise SystemExit(f"no MH file for {D} {run}")
        h, _ = read_asc(mh[-1], False)
        assert h.shape == z.shape, (D, h.shape, z.shape)
        grids.append((k, r, z, h, hdr, os.path.basename(mh[-1])))
    xmin = min(g[4]["xllcorner"] for g in grids)
    ymin = min(g[4]["yllcorner"] for g in grids)
    xmax = max(g[4]["xllcorner"] + g[2].shape[1] * CELL for g in grids)
    ymax = max(g[4]["yllcorner"] + g[2].shape[0] * CELL for g in grids)
    nr, nc = int(round((ymax - ymin) / CELL)), int(round((xmax - xmin) / CELL))
    depth = np.full((nr, nc), NODATA, np.float32)
    wse = np.full((nr, nc), NODATA, np.float32)
    did = np.zeros((nr, nc), np.uint8)
    rows = []

    for k, r, z, h, hdr, mhname in grids:
        top = hdr["yllcorner"] + z.shape[0] * CELL
        r0 = int(round((ymax - top) / CELL))
        c0 = int(round((hdr["xllcorner"] - xmin) / CELL))
        ii, jj = np.nonzero(h >= a.min_depth)
        x = hdr["xllcorner"] + (jj + 0.5) * CELL
        y = top - (ii + 0.5) * CELL
        _, near = tree.query(np.column_stack([x, y]))
        s = s_cl[near]
        own = (s >= r.s_from_km) & (s < r.s_to_km)
        if k == len(grids):
            own |= np.isclose(s, r.s_to_km)
        ii, jj = ii[own], jj[own]
        depth[r0 + ii, c0 + jj] = h[ii, jj]
        wse[r0 + ii, c0 + jj] = z[ii, jj] + h[ii, jj]
        did[r0 + ii, c0 + jj] = k
        hh = h[ii, jj]
        rows.append({"domain": r.domain, "reach": f"{r._2} -> {r.map_to}", "s_from_km": r.s_from_km,
                     "s_to_km": r.s_to_km, "MH_file": mhname,
                     f"area_depth_ge_{a.min_depth}m_km2": round(len(hh) * CELL * CELL / 1e6, 3),
                     f"area_depth_ge_{a.extent_depth}m_km2": round((hh >= a.extent_depth).sum() * CELL * CELL / 1e6, 3),
                     "max_depth_m": round(float(hh.max()), 2) if len(hh) else np.nan,
                     "median_depth_m": round(float(np.median(hh)), 2) if len(hh) else np.nan})

    tr = from_origin(xmin, ymax, CELL, CELL)
    prof = dict(driver="GTiff", height=nr, width=nc, count=1, crs=CRS, transform=tr,
                compress="deflate", tiled=True, blockxsize=256, blockysize=256)
    with rasterio.open(stem + "_max_depth.tif", "w", dtype="float32", nodata=NODATA, **prof) as f:
        f.write(depth, 1)
        f.update_tags(units="m", meaning="TRITON max depth above the 10 m DEM (in channel: rise above the "
                      "DEM water surface)", case=a.case, run=run, min_depth_m=a.min_depth)
    with rasterio.open(stem + "_max_wse.tif", "w", dtype="float32", nodata=NODATA, **prof) as f:
        f.write(wse, 1)
        f.update_tags(units="m NAVD88", meaning="max water surface elevation = DEM + max depth", case=a.case, run=run)
    with rasterio.open(stem + "_domain.tif", "w", dtype="uint8", nodata=0, **prof) as f:
        f.write(did, 1)
        f.update_tags(meaning="TRITON domain used for the cell: " +
                      ", ".join(f"{k}={g[1].domain}" for k, g in zip(range(1, 7), grids)))

    # extent polygons, one feature per domain reach
    wet = (depth >= a.extent_depth)
    geoms, dvals = [], []
    for geom, v in features.shapes(np.where(wet, did, 0).astype(np.uint8), mask=wet, transform=tr):
        geoms.append(shape(geom))
        dvals.append(int(v))
    g = gpd.GeoDataFrame({"domain_no": dvals}, geometry=geoms, crs=CRS).dissolve(by="domain_no").reset_index()
    g["domain"] = g.domain_no.map({k: gr[1].domain for k, gr in zip(range(1, 7), grids)})
    g["case"] = a.case
    g["depth_threshold_m"] = a.extent_depth
    g["area_km2"] = (g.geometry.area / 1e6).round(3)
    g.to_file(stem + "_extent.gpkg", layer=f"extent_{a.case}", driver="GPKG")

    t = pd.DataFrame(rows)
    t.loc[len(t)] = {"domain": "all", "reach": "MtnBrook -> Centreville",
                     f"area_depth_ge_{a.min_depth}m_km2": t[f"area_depth_ge_{a.min_depth}m_km2"].sum(),
                     f"area_depth_ge_{a.extent_depth}m_km2": t[f"area_depth_ge_{a.extent_depth}m_km2"].sum(),
                     "max_depth_m": t.max_depth_m.max()}
    t.to_csv(stem + "_area_by_reach.csv", index=False)
    print(t.to_string(index=False))

    # quick look
    fig, ax = plt.subplots(1, 2, figsize=(16, 10))
    ext = (xmin / 1e3, xmax / 1e3, ymin / 1e3, ymax / 1e3)
    im = ax[0].imshow(np.where(depth > 0, depth, np.nan), cmap="Blues", vmin=0, vmax=8, extent=ext,
                      interpolation="nearest")
    ax[0].plot(cl.x / 1e3, cl.y / 1e3, "r-", lw=0.3)
    plt.colorbar(im, ax=ax[0], shrink=0.6, label="max depth above DEM [m]")
    ax[0].set(title=f"{a.case}: max depth (Mountain Brook -> Centreville)", xlabel="UTM16N x [km]",
              ylabel="y [km]")
    ax[1].imshow(np.where(did > 0, did, np.nan), cmap="tab10", vmin=0.5, vmax=10.5, extent=ext,
                 interpolation="nearest")
    for k, gr in zip(range(1, 7), grids):
        jj = np.argwhere(did == k)
        if len(jj):
            m = jj.mean(0)
            ax[1].text(xmin / 1e3 + m[1] * CELL / 1e3, ymax / 1e3 - m[0] * CELL / 1e3, gr[1].domain, fontsize=12)
    ax[1].set(title="domain used for each cell", xlabel="UTM16N x [km]")
    fig.tight_layout()
    fig.savefig(stem + "_maps.png", dpi=90)
    for p in sorted(glob.glob(stem + "_*")):
        print(f"wrote {p} ({os.path.getsize(p) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
