"""Compare TRITON flood extents (depth >= 0.1 m) with FEMA NFHL flood hazard zones along the Cahaba main stem.
  FEMA 1 % annual chance  = SFHA zones A, AE (incl. floodway), AH     vs TRITON 100yr 24hr all-storm median (RP100_all)
  FEMA 0.2 % annual chance = SFHA + X "0.2 PCT ANNUAL CHANCE FLOOD HAZARD" vs TRITON 500yr 24hr (RP500_all)
  Comparison area: corridor = within B km of the main-stem centreline (Mountain Brook 0 km to Centreville 123.9 km),
  B = 0.5, 1, 2 km (1 km = main value); 10 m TRITON grid; FEMA polygons rasterised (cell centre inside).
  Metrics: hit rate H = |T and F| / |F|, false-alarm ratio FAR = |T not F| / |T|, CSI = |T and F| / |T or F|.
  Also by river-km third and, for the main value, per 2 km river bin.
argv[1] = output folder (must be empty)."""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd, rasterio as rio
from rasterio.features import rasterize
from scipy.spatial import cKDTree
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
if os.listdir(OUT): raise SystemExit("not empty")
R = "data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem"
def wet(c):
    with rio.open(f"{R}/{c}/maps/cahaba_ss_{c}_max_depth.tif") as d:
        a = d.read(1); return a >= 0.1, d.transform, a.shape
W100, T, SH = wet("RP100_all"); W500 = wet("RP500_all")[0]
z = gpd.read_file("data/raw/fema_nfhl/nfhl_flood_hazard_zones.gpkg")
p = gpd.read_file("data/raw/fema_nfhl/nfhl_firm_panels.gpkg")
print("FIRM panels:", p.groupby("DFIRM_ID").EFF_DATE.agg(["min", "max", "count"]).to_string())
sfha = z[z.FLD_ZONE.isin(["A", "AE", "AH", "AO"])]
x02 = z[z.ZONE_SUBTY.fillna("").str.startswith("0.2 PCT")]
F1 = rasterize(((g, 1) for g in sfha.geometry), out_shape=SH, transform=T, fill=0).astype(bool)
F02 = F1 | rasterize(((g, 1) for g in x02.geometry), out_shape=SH, transform=T, fill=0).astype(bool)
FA = rasterize(((g, 1) for g in z[z.FLD_ZONE == "A"].geometry), out_shape=SH, transform=T, fill=0).astype(bool)   # approximate zone A
cl = pd.read_csv(C.SETUP + "/centerline.csv"); cl = cl[(cl.s_km >= 0) & (cl.s_km <= 123.9)].reset_index(drop=True)
# distance to the centreline for every cell within the centreline bbox + 2 km
r0 = int((T.f - (cl.y.max() + 2100)) / -T.e); r1 = int((T.f - (cl.y.min() - 2100)) / -T.e)
c0 = int((cl.x.min() - 2100 - T.c) / T.a); c1 = int((cl.x.max() + 2100 - T.c) / T.a)
r0, c0 = max(r0, 0), max(c0, 0); r1, c1 = min(r1, SH[0]), min(c1, SH[1])
yy, xx = np.mgrid[r0:r1, c0:c1]
X = T.c + (xx + .5) * T.a; Y = T.f + (yy + .5) * T.e
# densify centreline to 10 m for distance
L = np.r_[0, np.cumsum(np.hypot(np.diff(cl.x), np.diff(cl.y)))]
li = np.arange(0, L[-1], 10.0)
P = np.c_[np.interp(li, L, cl.x), np.interp(li, L, cl.y)]; S = np.interp(li, L, cl.s_km)
dist, idx = cKDTree(P).query(np.c_[X.ravel(), Y.ravel()], distance_upper_bound=2100)
sk = np.where(np.isfinite(dist), S[np.minimum(idx, len(S) - 1)], np.nan).reshape(X.shape); dist = dist.reshape(X.shape)
sub = lambda a: a[r0:r1, c0:c1]
CELL = 1e-4  # km2
def metrics(t, f):
    a, b, o = t.sum(), f.sum(), (t & f).sum()
    return dict(triton_km2=a * CELL, fema_km2=b * CELL, overlap_km2=o * CELL, hit_rate=o / b, far=(a - o) / a, csi=o / (a + b - o))
rows = []
for B in (0.5, 1.0, 2.0):
    m = dist <= B * 1e3
    for lab, t, f in (("1% (FEMA SFHA) vs TRITON 100yr", W100, F1), ("0.2% (FEMA) vs TRITON 500yr", W500, F02)):
        rows.append(dict(buffer_km=B, comparison=lab, part="all", **metrics(sub(t)[m], sub(f)[m])))
        for lo, hi, nm in ((0, 41.3, "upper"), (41.3, 82.6, "middle"), (82.6, 124, "lower")):
            mm = m & (sk >= lo) & (sk < hi)
            rows.append(dict(buffer_km=B, comparison=lab, part=f"{nm} {lo:.0f}-{hi:.0f} km", **metrics(sub(t)[mm], sub(f)[mm])))
res = pd.DataFrame(rows); res.round(3).to_csv(f"{OUT}/fema_vs_triton.csv", index=False)
pd.set_option("display.width", 200); print(res.round(3).to_string())
m = dist <= 1e3
print("share of FEMA 1%% area (1 km corridor) that is approximate zone A: %.3f" % (sub(FA)[m].sum() / sub(F1)[m].sum()))
bins = np.arange(0, 126, 2); b = np.digitize(sk, bins) - 1
rb = []
for k in range(len(bins) - 1):
    mm = m & (b == k)
    if mm.sum() == 0: continue
    for lab, t, f in (("1%", W100, F1), ("0.2%", W500, F02)):
        rb.append(dict(s_km=bins[k] + 1, comparison=lab, **metrics(sub(t)[mm], sub(f)[mm])))
pd.DataFrame(rb).round(3).to_csv(f"{OUT}/fema_vs_triton_by_2km.csv", index=False)
np.savez_compressed(f"{OUT}/fema_masks_window.npz", r0=r0, r1=r1, c0=c0, c1=c1, F1=sub(F1), F02=sub(F02), dist=dist.astype("float32"), sk=sk.astype("float32"))
print("wrote", OUT)
