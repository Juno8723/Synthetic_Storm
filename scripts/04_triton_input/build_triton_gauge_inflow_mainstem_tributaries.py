"""
Tributary junctions on the Cahaba main stem and the drainage-area weights
used to distribute the HMS incremental (local) flow between gauges.

Method
  1. Flow routing on the 10 m HUC8 DEM aggregated to --agg-m cells
     (block minimum, keeps channels): Priority-Flood depression handling
     with D8-type receivers (Barnes et al., 2014; each cell drains to the
     neighbour from which the flood reached it), then flow accumulation
     -> drainage area per cell.
  2. Main stem = downstream trace from the Mountain Brook gauge. Drainage
     areas at the six gauges are compared with USGS NWIS drain_area_va.
  3. Tributary inflow points = cells draining directly into a main-stem
     cell. Tributaries with area >= --min-trib-km2 are junctions. The
     remaining direct lateral area is added to the nearest junction along
     the main stem in the same gauge reach.
  4. Weight of junction j in gauge reach k: w_j = A_j / sum(A in reach k)
     (drainage-area ratio). The incremental HMS flow of reach k is split
     with these weights.
  5. Junction positions are moved to the nearest 10 m centreline cell
     (gauge_inflow_mainstem/setup/centerline.csv) for the TRITON source location.

Writes data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup/
  junctions.csv, drainage_area_check.csv, junctions.png
"""

import argparse
import heapq
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from triton_common import huc8_dem  # noqa: E402

OUT = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
SITES = "data/raw/usgs_nwis/cahaba_sites_expanded.rdb"
SQMI = 2.589988


def priority_flood(z):
    """returns receiver index (-1 = outlet/edge) and processing order"""
    nr, nc = z.shape
    valid = np.isfinite(z)
    zf = z.ravel()
    closed = ~valid.ravel()
    rec = -np.ones(nr * nc, np.int64)
    pq = []
    cnt = 0
    edge = valid & ~(np.pad(valid, 1, constant_values=False)[:-2, 1:-1] & np.pad(valid, 1, constant_values=False)[2:, 1:-1]
                     & np.pad(valid, 1, constant_values=False)[1:-1, :-2] & np.pad(valid, 1, constant_values=False)[1:-1, 2:])
    for k in np.flatnonzero(edge.ravel()):
        heapq.heappush(pq, (zf[k], cnt, k))
        cnt += 1
        closed[k] = True
    order = []
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    while pq:
        lev, _, k = heapq.heappop(pq)
        order.append(k)
        i, j = divmod(k, nc)
        for di, dj in nb:
            a, b = i + di, j + dj
            if 0 <= a < nr and 0 <= b < nc:
                n = a * nc + b
                if not closed[n]:
                    closed[n] = True
                    rec[n] = k
                    heapq.heappush(pq, (max(zf[n], lev), cnt, n))
                    cnt += 1
    return rec, np.array(order, np.int64)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--agg-m", type=float, default=50.0)
    ap.add_argument("--min-trib-km2", type=float, default=10.0)
    a = ap.parse_args()

    with rasterio.open(huc8_dem("03150202")) as src:
        z = src.read(1, masked=True).astype("float64").filled(np.nan)
        res, x0, y0 = src.res[0], src.transform.c, src.transform.f
    f = int(round(a.agg_m / res))
    nr, nc = z.shape[0] // f, z.shape[1] // f
    zb = z[:nr * f, :nc * f].reshape(nr, f, nc, f)
    with np.errstate(all="ignore"):
        zz = np.nanmin(np.nanmin(zb, axis=3), axis=1)
    del z, zb
    cell = a.agg_m
    print(f"aggregated grid {nr} x {nc}, valid {np.isfinite(zz).mean():.2f}")
    rec, order = priority_flood(zz)
    acc = np.where(np.isfinite(zz).ravel(), cell * cell / 1e6, 0.0)   # km2
    for k in order[::-1]:
        r = rec[k]
        if r >= 0:
            acc[r] += acc[k]
    A = acc.reshape(nr, nc)
    xy = lambda i, j: (x0 + (j + 0.5) * cell, y0 - (i + 0.5) * cell)  # noqa: E731
    ij = lambda x, y: (int((y0 - y) // cell), int((x - x0) // cell))  # noqa: E731

    gs = pd.read_csv(os.path.join(OUT, "gauges_snapped.csv"), dtype={"gage_id": str})
    cl = pd.read_csv(os.path.join(OUT, "centerline.csv"))

    def max_acc_near(x, y, rad=2):
        i, j = ij(x, y)
        w = A[i - rad:i + rad + 1, j - rad:j + rad + 1]
        di, dj = np.unravel_index(np.argmax(w), w.shape)
        return i - rad + di, j - rad + dj

    # main stem: trace downstream from Mountain Brook
    i, j = max_acc_near(gs.x_snap[0], gs.y_snap[0])
    k = i * nc + j
    main = [k]
    while rec[k] >= 0:
        k = rec[k]
        main.append(k)
    main = np.array(main)
    on_main = np.zeros(nr * nc, bool)
    on_main[main] = True
    mi, mj = np.divmod(main, nc)
    mx, my = xy(mi, mj)
    # main-stem cell -> nearest 10 m centreline index
    from scipy.spatial import cKDTree
    tree = cKDTree(cl[["x", "y"]].to_numpy())
    dcl, icl = tree.query(np.c_[mx, my])
    s_main = cl.s_km.to_numpy()[icl]

    # drainage area check at gauges
    sites = pd.read_csv(SITES, sep="\t", comment="#", dtype=str).iloc[1:]
    sites = sites.set_index("site_no")
    chk = []
    gauge_main_pos = {}
    for _, g in gs.iterrows():
        d = np.hypot(mx - g.x_snap, my - g.y_snap)
        p = int(np.argmin(d))
        gauge_main_pos[g.gage_id] = p
        a_usgs = float(sites.loc[g.gage_id, "drain_area_va"]) * SQMI
        chk.append({"gage_id": g.gage_id, "name": g["name"], "dist_to_main_m": round(d[p]),
                    "A_dem_km2": round(A.ravel()[main[p]], 1), "A_usgs_km2": round(a_usgs, 1),
                    "diff_pct": round((A.ravel()[main[p]] / a_usgs - 1) * 100, 1),
                    "usgs_datum_m": round(float(sites.loc[g.gage_id, "alt_va"]) * 0.3048, 2),
                    "dem_bed_m": g.bed_m})
    chk = pd.DataFrame(chk)
    chk.to_csv(os.path.join(OUT, "drainage_area_check.csv"), index=False)
    print(chk.to_string(index=False))

    # tributary inflow points
    rows = []
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
    p_end = gauge_main_pos[gs.gage_id.iloc[-1]]
    for p in range(1, p_end + 1):            # main-stem cells below Mountain Brook to Centreville
        k = main[p]
        i, j = divmod(k, nc)
        for di, dj in nb:
            a_, b_ = i + di, j + dj
            if 0 <= a_ < nr and 0 <= b_ < nc:
                n = a_ * nc + b_
                if rec[n] == k and not on_main[n]:
                    rows.append({"p": p, "A_km2": acc[n], "trib_i": a_, "trib_j": b_})
    tr = pd.DataFrame(rows)
    tr["s_km"] = s_main[tr.p]
    # gauge reach of each inflow point
    g_pos = [gauge_main_pos[g] for g in gs.gage_id]
    tr["reach"] = np.searchsorted(g_pos, tr.p, side="left")   # 1..5: between gauge reach-1 and reach
    tr["reach_from"] = gs["name"].to_numpy()[tr.reach - 1]
    tr["reach_to"] = gs["name"].to_numpy()[tr.reach]
    is_major = tr.A_km2 >= a.min_trib_km2
    # a gauge reach without any tributary >= the threshold (Hoover -> Acton, 3.5 km) gets its
    # largest tributary as the single junction, so its incremental flow has a location
    for rch, grp in tr.groupby("reach"):
        if not is_major[grp.index].any():
            is_major[grp.A_km2.idxmax()] = True
    major = tr[is_major].copy()
    minor = tr[~is_major]
    major["A_direct_added_km2"] = 0.0
    for _, m_ in minor.iterrows():
        cand = major[major.reach == m_.reach]
        if len(cand) == 0:
            continue
        q = (cand.s_km - m_.s_km).abs().idxmin()
        major.loc[q, "A_direct_added_km2"] += m_.A_km2
    major["A_total_km2"] = major.A_km2 + major.A_direct_added_km2
    major["w_in_reach"] = major.A_total_km2 / major.groupby("reach").A_total_km2.transform("sum")
    # position on the 10 m centreline
    ic = icl[major.p]
    major["cl_index"] = ic
    major["x"] = cl.x.to_numpy()[ic]
    major["y"] = cl.y.to_numpy()[ic]
    major["trib_x"], major["trib_y"] = xy(major.trib_i.to_numpy(), major.trib_j.to_numpy())
    major = major.sort_values("s_km").reset_index(drop=True)
    major.insert(0, "junction", [f"J{k + 1:02d}" for k in range(len(major))])
    cols = ["junction", "reach_from", "reach_to", "s_km", "A_km2", "A_direct_added_km2", "A_total_km2",
            "w_in_reach", "cl_index", "x", "y", "trib_x", "trib_y"]
    major[cols].round(4).to_csv(os.path.join(OUT, "junctions.csv"), index=False)

    summ = tr.groupby(["reach", "reach_from", "reach_to"]).A_km2.sum().rename("A_lateral_dem_km2").reset_index()
    summ["n_junctions"] = major.groupby("reach").size().reindex(summ.reach).fillna(0).astype(int).to_numpy()
    summ["A_in_junctions_km2"] = major.groupby("reach").A_km2.sum().reindex(summ.reach).fillna(0).to_numpy()
    a_g = chk.A_usgs_km2.to_numpy()
    summ["A_incr_usgs_km2"] = (a_g[summ.reach] - a_g[summ.reach - 1]).round(1)
    print("\nper gauge reach:")
    print(summ.round(1).to_string(index=False))
    print(f"\njunctions (tributary >= {a.min_trib_km2:g} km2): {len(major)}")
    print(major[["junction", "reach_from", "reach_to", "s_km", "A_km2", "A_total_km2", "w_in_reach"]]
          .round(3).to_string(index=False))

    fig, ax = plt.subplots(figsize=(10, 13))
    ax.imshow(np.log10(np.maximum(A, 0.01)), extent=[x0, x0 + nc * cell, y0 - nr * cell, y0], cmap="Blues",
              vmin=0, vmax=3.5)
    ax.plot(cl.x, cl.y, "k", lw=0.6)
    sc = ax.scatter(major.x, major.y, s=10 + major.A_km2 / 2, c="r", zorder=3)
    for _, r_ in major.iterrows():
        ax.text(r_.x, r_.y, f" {r_.junction} {r_.A_km2:.0f}", fontsize=7, color="r")
    for _, g in gs.iterrows():
        ax.plot(g.x_snap, g.y_snap, "k^")
        ax.text(g.x_snap, g.y_snap, g["name"] + " ", ha="right", fontsize=8)
    b = cl[cl.s_km <= cl.s_km.iloc[gs.index[-1]] + 20]
    ax.set(xlim=(b.x.min() - 15000, b.x.max() + 15000), ylim=(b.y.min() - 8000, b.y.max() + 8000),
           title=f"Tributary junctions (>= {a.min_trib_km2:g} km2), label = own drainage area km2")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "junctions.png"), dpi=100)


if __name__ == "__main__":
    main()
