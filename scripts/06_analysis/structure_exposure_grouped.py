"""Flood zones and structure exposure PER FACTOR GROUP (one-factor design around the baseline 100yr 24hr all-storm median).
  Return period: 10yr / 100yr / 500yr (24hr, all-storm median)
  Duration:      96hr / 6hr / 24hr   (100yr, all-storm median)   ordered by extent (96hr smallest, 24hr largest)
  Temporal:      Q4 / median / Q1    (100yr 24hr)                 ordered by extent (Q4 smallest)
Within a group each cell gets the smallest storm (by extent) that floods it: 1 = flooded in all 3, 2 = from the middle storm, 3 = largest only.
Flood = TRITON max depth >= 0.1 m; structure counts when its centroid falls in a flooded 10 m cell (as structure_exposure.py).
Non-nested cells (flooded by a smaller storm but not by a larger one) are counted and reported.
argv[1] = analysis folder, argv[2] = GIS folder (both must be empty)."""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd, rasterio as rio
from pyproj import Transformer
OUT, GIS = sys.argv[1], sys.argv[2]
for o in (OUT, GIS):
    os.makedirs(o, exist_ok=True)
    if os.listdir(o): raise SystemExit(f"{o} not empty")
R = "data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem"
GROUPS = {"return_period": [("RP010_all", "10yr"), ("RP100_all", "100yr"), ("RP500_all", "500yr")],
          "duration":      [("RP100_D96h", "96hr"), ("RP100_D6h", "6hr"), ("RP100_all", "24hr")],
          "temporal":      [("RP100_Q4", "Q4 (late peak)"), ("RP100_all", "all-storm median"), ("RP100_Q1", "Q1 (early peak)")]}
W = {}
for c in {c for g in GROUPS.values() for c, _ in g}:
    with rio.open(f"{R}/{c}/maps/cahaba_ss_{c}_max_depth.tif") as d: W[c] = d.read(1) >= 0.1; T = d.transform; SH = d.shape; prof = d.profile
b = pd.read_csv("data/raw/usa_structures/usa_structures_cahaba_frame.csv")
x, y = Transformer.from_crs(4326, 26916, always_xy=True).transform(b.LONGITUDE.values, b.LATITUDE.values)
col = ((x - T.c) / T.a).astype(int); row = ((y - T.f) / T.e).astype(int)
ok = (row >= 0) & (row < SH[0]) & (col >= 0) & (col < SH[1])
b, row, col, x, y = b[ok].copy(), row[ok], col[ok], x[ok], y[ok]
rows, check = [], []
prof.update(driver="GTiff", dtype="uint8", nodata=0, compress="deflate", tiled=True, crs="EPSG:26916", count=1)
CMAP = {0: (0, 0, 0, 0), 1: (8, 48, 107, 255), 2: (107, 174, 214, 255), 3: (242, 142, 43, 255)}
for g, cs in GROUPS.items():
    m = [W[c] for c, _ in cs]
    for i in range(3):                                    # extent per storm, order check
        rows.append(dict(group=g, level="storm", name=cs[i][1], case=cs[i][0], area_km2=m[i].sum() * 1e-4, structures=int(m[i][row, col].sum())))
    z = np.zeros(SH, np.uint8); seen = np.zeros(SH, bool)
    for k in range(3):
        z[m[k] & ~seen] = k + 1; seen |= m[k]
    nn = int((m[0] & ~m[1]).sum() + (m[0] & ~m[2]).sum() + (m[1] & ~m[2]).sum())
    check.append(dict(group=g, non_nested_cells=nn, union_cells=int(seen.sum()), non_nested_pct=round(100 * nn / seen.sum(), 3)))
    names = [f"From {cs[0][1]} (all 3)", f"From {cs[1][1]}", f"{cs[2][1]} only"]
    zs = z[row, col]; b[f"zone_{g[:3]}"] = zs
    for k in range(3):
        rows.append(dict(group=g, level="zone", name=names[k], case="", area_km2=(z == k + 1).sum() * 1e-4, structures=int((zs == k + 1).sum())))
    with rio.open(f"{GIS}/flood_zone_{g}_10m.tif", "w", **prof) as o:
        o.write(z, 1); o.write_colormap(1, CMAP); o.set_band_description(1, "; ".join(f"{k + 1} = {n}" for k, n in enumerate(names)))
t = pd.DataFrame(rows); t["area_km2"] = t.area_km2.round(2)
t.to_csv(f"{OUT}/zones_by_group.csv", index=False); pd.DataFrame(check).to_csv(f"{OUT}/nesting_check.csv", index=False)
print(t.to_string()); print(pd.DataFrame(check).to_string())
f = b[(b[["zone_ret", "zone_dur", "zone_tem"]] > 0).any(axis=1)]
gdf = gpd.GeoDataFrame(f[["BUILD_ID", "OCC_CLS", "PRIM_OCC", "SQMETERS", "zone_ret", "zone_dur", "zone_tem"]],
                       geometry=gpd.points_from_xy(x[f.index.map(b.index.get_loc)], y[f.index.map(b.index.get_loc)]), crs="EPSG:26916")
gdf.to_file(f"{GIS}/structures_flooded_grouped.shp"); print("flooded structures (any group):", len(gdf))
