"""Structures (FEMA/ORNL USA Structures, centroid) inside the TRITON flood extents (depth >= 0.1 m), 7 storms.
  A structure counts when its centroid falls in a flooded 10 m cell. Sensitivity: flood mask dilated by one cell (10 m).
  Zones (extents are nested; see structure_exposure_grouped.py nesting_check): the smallest storm whose extent contains the cell:
    from 96hr (all 7) / from 10yr / from 6hr / from 100yr 24hr (median, Q1, Q4) / 500yr only.
  Also counts per storm and per 2 km of river (nearest centreline point).
  Ground at the structure is flooded; first-floor elevation is not known (no building flooding is claimed).
argv[1] = output folder (must be empty)."""
import os, sys
import numpy as np, pandas as pd, rasterio as rio
from pyproj import Transformer
from scipy.ndimage import binary_dilation
from scipy.spatial import cKDTree
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
if os.listdir(OUT): raise SystemExit("not empty")
R = "data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem"
ORDER = [("RP100_D96h", "96hr"), ("RP010_all", "10yr"), ("RP100_D6h", "6hr"), ("RP100_Q4", "Q4 (late peak)"), ("RP100_all", "100yr 24hr, all-storm median"),
         ("RP100_Q1", "Q1 (early peak)"), ("RP500_all", "500yr")]
W = {}
for c, _ in ORDER:
    with rio.open(f"{R}/{c}/maps/cahaba_ss_{c}_max_depth.tif") as d: W[c] = d.read(1) >= 0.1; T = d.transform; SH = d.shape
ZONES = [("From 96hr (all 7 storms)", ["RP100_D96h"]), ("From 10yr", ["RP010_all"]), ("From 6hr", ["RP100_D6h"]),
         ("From 100yr 24hr (median, Q1, Q4)", ["RP100_Q4", "RP100_all", "RP100_Q1"]), ("500yr only", ["RP500_all"])]
def zone_raster(Wd):
    z = np.zeros(SH, np.uint8); seen = np.zeros(SH, bool)
    for k, (_, cs) in enumerate(ZONES):
        m = np.zeros(SH, bool)
        for c in cs: m |= Wd[c]
        z[m & ~seen] = k + 1; seen |= m
    return z
b = pd.read_csv("data/raw/usa_structures/usa_structures_cahaba_frame.csv")
x, y = Transformer.from_crs(4326, 26916, always_xy=True).transform(b.LONGITUDE.values, b.LATITUDE.values)
col = ((x - T.c) / T.a).astype(int); row = ((y - T.f) / T.e).astype(int)
ok = (row >= 0) & (row < SH[0]) & (col >= 0) & (col < SH[1])
b, row, col, x, y = b[ok].copy(), row[ok], col[ok], x[ok], y[ok]
print("structures in TRITON domain:", len(b), "outbuilding flags:", b.OUTBLDG.value_counts(dropna=False).to_dict(),
      "image dates:", b.IMAGE_DATE.min(), b.IMAGE_DATE.max())
res = {}
for lab, Wd in (("centroid", W), ("centroid, mask + 10 m", {c: binary_dilation(m) for c, m in W.items()})):
    z = zone_raster(Wd); b[f"zone_{lab}"] = z[row, col]
    per_storm = {nm: int(Wd[c][row, col].sum()) for c, nm in ORDER}
    res[lab] = (b.groupby(f"zone_{lab}").size(), per_storm)
    print("\n==", lab); print("per storm:", per_storm)
zl = {0: "not flooded"} | {k + 1: n for k, (n, _) in enumerate(ZONES)}
t = pd.crosstab(b["zone_centroid"].map(zl), b.OCC_CLS); t["All"] = t.sum(1)
t = t.reindex([n for n, _ in ZONES] + ["not flooded"]); print(t.to_string())
t.to_csv(f"{OUT}/structures_by_zone_occupancy.csv")
pd.DataFrame({lab: res[lab][1] for lab in res}).to_csv(f"{OUT}/structures_per_storm.csv")
pd.DataFrame({lab: res[lab][0].rename(index=zl) for lab in res}).to_csv(f"{OUT}/structures_by_zone_sensitivity.csv")
print(pd.read_csv(f"{OUT}/structures_by_zone_sensitivity.csv").to_string())
cl = pd.read_csv(C.SETUP + "/centerline.csv"); cl = cl[(cl.s_km >= 0) & (cl.s_km <= 123.9)].reset_index(drop=True)
f = b.zone_centroid > 0
s = cl.s_km.values[cKDTree(cl[["x", "y"]].values).query(np.c_[x[f.values], y[f.values]])[1]]
bins = np.arange(0, 126, 2)
pd.DataFrame({n: np.histogram(s[b.zone_centroid[f].values == k + 1], bins)[0] for k, (n, _) in enumerate(ZONES)}, index=bins[:-1] + 1).to_csv(f"{OUT}/structures_by_2km.csv")
b[f][["BUILD_ID", "OCC_CLS", "PRIM_OCC", "SQMETERS", "LONGITUDE", "LATITUDE", "zone_centroid", "zone_centroid, mask + 10 m"]].assign(s_km=s).to_csv(f"{OUT}/structures_flooded.csv", index=False)
print("wrote", OUT)
