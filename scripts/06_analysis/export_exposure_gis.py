"""GIS files behind exposure.png, all on the TRITON 10 m grid (EPSG:26916, same transform as the max-depth maps), so they overlay cell by cell.
  flood_zone_10m.tif         uint8: 1 from 96hr (all 7 storms), 2 from 10yr, 3 from 6hr, 4 from 100yr 24hr (median, Q1, Q4), 5 500yr only; 0 = not flooded (nodata)
                             (flooded = max flood depth >= 0.1 m; zone = smallest storm whose extent contains the cell)
  structures_count_10m.tif   uint16: number of USA Structures centroids in each 10 m cell; 0 = none (nodata)
  structures_points.gpkg     layer structures: every USA Structures centroid in the TRITON domain, with OCC_CLS, SQMETERS, flood_zone (0-5)
  README.md                  zone codes, sources, how to check the counts in GIS
Check: zonal count of structures_count_10m.tif per flood_zone_10m.tif class must equal results/03150202_Cahaba/2026-12-03_flood_structures_fema/structures/structures_by_zone_occupancy.csv.
argv[1] = output folder (must be empty)."""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd, rasterio as rio
from pyproj import Transformer
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
if os.listdir(OUT): raise SystemExit("not empty")
R = "data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem"
ZONES = [("from 96hr (all 7 storms)", ["RP100_D96h"]), ("from 10yr", ["RP010_all"]), ("from 6hr", ["RP100_D6h"]),
         ("from 100yr 24hr (median, Q1, Q4)", ["RP100_Q4", "RP100_all", "RP100_Q1"]), ("500yr only", ["RP500_all"])]
W = {}
for _, cs in ZONES:
    for c in cs:
        with rio.open(f"{R}/{c}/maps/cahaba_ss_{c}_max_depth.tif") as d: W[c] = d.read(1) >= 0.1; T = d.transform; SH = d.shape
z = np.zeros(SH, np.uint8); seen = np.zeros(SH, bool)
for k, (_, cs) in enumerate(ZONES):
    m = np.zeros(SH, bool)
    for c in cs: m |= W[c]
    z[m & ~seen] = k + 1; seen |= m
prof = dict(driver="GTiff", height=SH[0], width=SH[1], count=1, crs="EPSG:26916", transform=T, compress="deflate", tiled=True)
with rio.open(f"{OUT}/flood_zone_10m.tif", "w", dtype="uint8", nodata=0, **prof) as o:
    o.write(z, 1); o.set_band_description(1, "flood zone: 1 from 96hr, 2 from 10yr, 3 from 6hr, 4 from 100yr 24hr, 5 500yr only (depth >= 0.1 m)")
    o.write_colormap(1, {1: (8, 48, 107, 255), 2: (33, 113, 181, 255), 3: (107, 174, 214, 255), 4: (198, 219, 239, 255), 5: (242, 142, 43, 255)})
b = pd.read_csv("data/raw/usa_structures/usa_structures_cahaba_frame.csv")
x, y = Transformer.from_crs(4326, 26916, always_xy=True).transform(b.LONGITUDE.values, b.LATITUDE.values)
col = np.floor((x - T.c) / T.a).astype(int); row = np.floor((y - T.f) / T.e).astype(int)
ok = (row >= 0) & (row < SH[0]) & (col >= 0) & (col < SH[1])
b, x, y, row, col = b[ok].copy(), x[ok], y[ok], row[ok], col[ok]
cnt = np.zeros(SH, np.uint16); np.add.at(cnt, (row, col), 1)
with rio.open(f"{OUT}/structures_count_10m.tif", "w", dtype="uint16", nodata=0, **prof) as o:
    o.write(cnt, 1); o.set_band_description(1, "number of FEMA/ORNL USA Structures centroids in the 10 m cell")
b["flood_zone"] = z[row, col]
g = gpd.GeoDataFrame(b[["BUILD_ID", "OCC_CLS", "PRIM_OCC", "SQMETERS", "flood_zone"]], geometry=gpd.points_from_xy(x, y), crs="EPSG:26916")
g.to_file(f"{OUT}/structures_points.gpkg", layer="structures")
# self-check against the analysis table (zonal count on the two rasters)
names = {k + 1: n for k, (n, _) in enumerate(ZONES)}
zc = {names[k]: int(cnt[z == k].sum()) for k in names}
ref = pd.read_csv("results/03150202_Cahaba/2026-12-03_flood_structures_fema/structures/structures_by_zone_occupancy.csv", index_col=0)["All"]
print("raster zonal count:", zc); print("analysis table:", ref.to_dict())
for k in names: assert zc[names[k]] == int(ref.iloc[k - 1]), "mismatch"
area = {names[k]: round(float((z == k).sum()) * 1e-4, 3) for k in names}
print("zone area km2:", area)
open(f"{OUT}/README.md", "w").write(f"""# Flood zones and structures, Cahaba main stem (GIS check of exposure.png)
All rasters: EPSG:26916 (NAD83 / UTM 16N), 10 m, same grid as the TRITON max-depth maps ({SH[1]} x {SH[0]} cells). Written by scripts/06_analysis/export_exposure_gis.py.

## flood_zone_10m.tif (uint8, 0 = nodata)
Flooded = TRITON max flood depth >= 0.1 m (96 h). Zone = smallest storm whose extent contains the cell (extents are nested):
1 from 96hr (all 7 storms) | 2 from 10yr | 3 from 6hr | 4 from 100yr 24hr (median, Q1, Q4) | 5 500yr only.
Area [km2]: {area}

## structures_count_10m.tif (uint16, 0 = nodata)
Number of FEMA/ORNL USA Structures centroids in each cell (source: data/raw/usa_structures/README.md; imagery 2014-2022).

## structures_points.gpkg, layer structures
Structure centroids in the TRITON domain ({len(g)}), fields OCC_CLS, PRIM_OCC, SQMETERS, flood_zone (0 = not flooded, 1-5 as above).

## Check in GIS
Zonal statistics (sum) of structures_count_10m.tif over flood_zone_10m.tif classes, or count points by flood_zone, gives:
{zc}
(126 structures in total inside the 500yr extent; same numbers as results/03150202_Cahaba/2026-12-03_flood_structures_fema/structures/structures_by_zone_occupancy.csv.)
A structure counts when its centroid lies in a flooded cell: the ground at the structure floods; first-floor flooding is not assessed.
""")
for f in sorted(os.listdir(OUT)): print(f, os.path.getsize(f"{OUT}/{f}") // 1024, "KB")
