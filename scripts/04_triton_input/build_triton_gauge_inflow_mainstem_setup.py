"""
Cahaba main stem (Mountain Brook USGS 02423380 -> Centreville USGS 02424000):
main-stem centerline and the gauges snapped to it, for the gauge-driven TRITON run.

This script only reads the DEM; it does not build TRITON inputs.
  - Centreline: lowest-cost path on the 10 m DEM between consecutive snapped
    gauges (same Dijkstra rule as the pilot), continued below Centreville to
    the edge of a window --below-km downstream.

Source DEM (read only): 10 m HUC8-masked DEM 03150202_masked.tif
(EPSG:26916), the same file as the pilot.

Writes --out (default data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup/):
  centerline.csv, gauges_snapped.csv
"""

import argparse
import os
import sys

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
from rasterio.windows import from_bounds  # noqa: E402
from scipy import ndimage  # noqa: E402

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
from triton_common import huc8_dem, lowest_path, path_length  # noqa: E402

GAGES = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup/gages_active.csv"
OUT = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
ORDER = ["02423380", "02423425", "02423496", "02423500", "02423555", "02424000"]
SHORT = {"02423380": "MtnBrook", "02423425": "CahabaHts", "02423496": "Hoover",
         "02423500": "Acton", "02423555": "Helena", "02424000": "Centreville"}

def snap(z, r, c, rad):
    win = z[r - rad:r + rad + 1, c - rad:c + rad + 1]
    i, j = np.unravel_index(np.nanargmin(win), win.shape)
    return r - rad + i, c - rad + j


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slope-window-km", type=float, default=5.0)
    ap.add_argument("--below-km", type=float, default=30.0)
    ap.add_argument("--snap-radius-m", type=float, default=50.0)
    ap.add_argument("--search-margin-km", type=float, default=12.0)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    out = a.out
    os.makedirs(out, exist_ok=True)

    g = pd.read_csv(GAGES, dtype={"gage_id": str}).set_index("gage_id").loc[ORDER]
    pad = 15000.0
    with rasterio.open(huc8_dem("03150202")) as src:
        res = src.res[0]
        b = (g.x.min() - pad, g.y.min() - pad - a.below_km * 1000, g.x.max() + pad, g.y.max() + pad)
        win = from_bounds(*b, transform=src.transform).round_offsets().round_lengths()
        z = src.read(1, window=win, masked=True).astype("float64")
        tf = src.window_transform(win)
    valid = ~np.ma.getmaskarray(z)
    z = z.filled(np.nan)
    z[~valid] = np.nan
    nr, nc = z.shape
    x0, y0 = tf.c, tf.f
    rc = lambda x, y: (int((y0 - y) // res), int((x - x0) // res))  # noqa: E731
    xy = lambda r, c: (x0 + (c + 0.5) * res, y0 - (r + 0.5) * res)  # noqa: E731
    zc = np.where(valid, z, np.nanmax(z) + 100.0)       # outside HUC8 -> high, never on the path
    print(f"window {nr} x {nc} cells, valid {valid.mean():.2f}")

    rad = int(round(a.snap_radius_m / res))
    snapped = {}
    rows = []
    for gid, r_ in g.iterrows():
        r0, c0 = rc(r_.x, r_.y)
        rs, cs = snap(zc, r0, c0, rad)
        snapped[gid] = (rs, cs)
        xs, ys = xy(rs, cs)
        rows.append({"gage_id": gid, "name": SHORT[gid], "x_snap": xs, "y_snap": ys,
                     "shift_m": round(float(np.hypot(xs - r_.x, ys - r_.y)), 1), "bed_m": round(zc[rs, cs], 2)})

    # --- centreline, gauge by gauge (Dijkstra on a sub-window per gauge pair) ---
    path = [snapped[ORDER[0]]]
    gauge_idx = {ORDER[0]: 0}
    # search window per gauge pair = gauge bbox + --search-margin-km (a 3 km margin cut off river
    # meanders between Helena and Centreville and pushed the path onto the valley wall)
    m = int(a.search_margin_km * 1000 / res)
    for g_up, g_dn in zip(ORDER[:-1], ORDER[1:]):
        (r1, c1), (r2, c2) = snapped[g_up], snapped[g_dn]
        ra, rb = max(min(r1, r2) - m, 0), min(max(r1, r2) + m, nr)
        ca, cb = max(min(c1, c2) - m, 0), min(max(c1, c2) + m, nc)
        sub = zc[ra:rb, ca:cb]
        # search from the DOWNSTREAM gauge to the upstream one, then reverse. With the
        # cost exp(z - zmin), a forward search from a high gauge accumulates a total
        # so large that the costs of the much lower downstream channel cells fall below
        # float64 precision (Helena 109 m vs channel 55-60 m), and the path drifted onto
        # the valley wall. Searching upward, each new cell is the highest so far, so its
        # cost is never lost. Same cost function as the pilot.
        gm = np.zeros(sub.shape, bool)
        gm[r1 - ra, c1 - ca] = True
        p = lowest_path(sub, (r2 - ra, c2 - ca), gm)[::-1]
        path += [(i + ra, j + ca) for i, j in p[1:]]
        gauge_idx[g_dn] = len(path) - 1
        print(f"path {SHORT[g_up]} -> {SHORT[g_dn]}: {len(p)} cells")
    # below Centreville: to the edge of a window reaching --below-km downstream
    r1, c1 = snapped[ORDER[-1]]
    bk = int(a.below_km * 1000 / res)
    ra, rb, ca, cb = max(r1 - m, 0), min(r1 + bk, nr), max(c1 - bk, 0), min(c1 + m, nc)
    sub = zc[ra:rb, ca:cb]
    gm = np.zeros(sub.shape, bool)
    gm[-1, :] = gm[:, 0] = True
    gm &= sub < np.nanmax(z)                            # edge cells inside HUC8
    p = lowest_path(sub, (r1 - ra, c1 - ca), gm)
    path += [(i + ra, j + ca) for i, j in p[1:]]
    pr, pc = np.array(path).T
    s = path_length(path, res)
    bed = zc[pr, pc]
    # local bed slope: linear fit over +/- window/2 along the path
    hw = a.slope_window_km * 500
    slope = np.array([-np.polyfit(s[mm], bed[mm], 1)[0] if (mm := np.abs(s - si) <= hw).sum() > 10 else np.nan
                      for si in s[::10]])
    slope = np.interp(s, s[::10], slope)
    cl = pd.DataFrame({"s_km": (s / 1000).round(3), "row": pr, "col": pc,
                       "x": [xy(i, j)[0] for i, j in path], "y": [xy(i, j)[1] for i, j in path],
                       "bed_m": bed.round(2), "bed_slope_5km": slope.round(6)})
    # check: path cell vs the lowest cell within 50 m (off-channel if > 2 m higher)
    zlow = ndimage.minimum_filter(np.where(valid, z, np.inf), size=11)
    cl["above_local_min_m"] = (bed - zlow[pr, pc]).round(2)
    off = cl.above_local_min_m > 2.0
    print(f"centreline check: {off.mean() * 100:.1f} % of cells > 2 m above the lowest cell within 50 m; "
          f"max single-step rise {np.diff(bed).max():.2f} m")
    cl.to_csv(os.path.join(out, "centerline.csv"), index=False)
    gs = pd.DataFrame(rows)
    gs["s_km"] = [round(s[gauge_idx[k]] / 1000, 2) for k in gs.gage_id]
    gs.to_csv(os.path.join(out, "gauges_snapped.csv"), index=False)
    print(gs.to_string(index=False))



if __name__ == "__main__":
    main()
