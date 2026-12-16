"""Flood-map analyses of the 7 TRITON runs (Cahaba main stem). argv[1] = output folder (must be empty).
Inputs: gauge_inflow_mainstem/<case>/{maps/*_max_depth.tif, review/flow_check.csv},
results/03150202_Cahaba/2026-12-01_rain_hms_analysis/hms_metrics.csv (basin rain), USGS 02424000 annual peaks (data/raw/usgs_ratings).
Outputs (CSV): case_table, depth_classes, recurrence, observed_return_period, observed_peaks_ranked.
Only simulated and observed values; the empirical return period uses Weibull plotting positions (no fitted distribution)."""
import os, sys
import numpy as np, pandas as pd, rasterio as rio
from scipy.spatial import cKDTree
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
if os.listdir(OUT): raise SystemExit("not empty")
R = "data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem"
CASES = ["RP010_all", "RP100_all", "RP500_all", "RP100_D6h", "RP100_D96h", "RP100_Q1", "RP100_Q4"]
BASE = "RP100_all"
CELL = 100.0                                                 # m2 per 10 m cell
hm = pd.read_csv("results/03150202_Cahaba/2026-12-01_rain_hms_analysis/hms_metrics.csv"); hm = hm[hm.gauge == "Centreville"].set_index("case")

D = {}
for c in CASES:
    with rio.open(f"{R}/{c}/maps/cahaba_ss_{c}_max_depth.tif") as d:
        a = d.read(1); T = d.transform
    a = np.where(a > 0, a, 0).astype("float32"); D[c] = a
W = {c: D[c] >= 0.1 for c in CASES}

# main-stem position (s) of every cell wet in any case; the map covers Mountain Brook (0 km) to Centreville
anyw = np.zeros_like(W[BASE])
for c in CASES: anyw |= W[c]
iy, ix = np.nonzero(anyw)
cl = pd.read_csv(C.SETUP + "/centerline.csv"); cl = cl[(cl.s_km >= 0) & (cl.s_km <= 123.9)].reset_index(drop=True)
x = T.c + (ix + .5) * T.a; y = T.f + (iy + .5) * T.e
dist, k = cKDTree(cl[["x", "y"]].values).query(np.c_[x, y]); s = cl.s_km.values[k]
ext = pd.read_csv(C.SETUP + "/model_extent.csv").iloc[0]
keep = (s >= ext.map_from_km) & (s <= ext.map_to_km)          # cells below Centreville (near the outlet) excluded
iy, ix, s = iy[keep], ix[keep], s[keep]
print(f"cells used: {keep.sum()} of {len(keep)} (rest below Centreville / off the main stem)")

# ---- case table
fc = {c: pd.read_csv(f"{R}/{c}/review/flow_check.csv").set_index("section") for c in CASES}
rows = []
for c in CASES:
    dd = D[c][iy, ix]; w = dd >= 0.1
    inter = (W[c][iy, ix] & W[BASE][iy, ix]).sum(); uni = (W[c][iy, ix] | W[BASE][iy, ix]).sum()
    f = fc[c].loc["Centreville"]
    rows.append(dict(case=c, rain_mm=hm.loc[c, "rain_mm"], hms_peak_m3s=f.peak_ref_m3s, hms_time_h=f.time_ref_h,
                     triton_peak_m3s=f.peak_m3s, triton_time_h=f.time_h, triton_over_hms=f.peak_m3s / f.peak_ref_m3s,
                     extent_km2=w.sum() * CELL / 1e6, extent_vs_base_pct=np.nan, flood_volume_Mm3=dd[w].sum() * CELL / 1e6,
                     mean_depth_m=dd[w].mean(), p95_depth_m=np.percentile(dd[w], 95), csi_vs_base=inter / uni))
ct = pd.DataFrame(rows).set_index("case")
ct["extent_vs_base_pct"] = (ct.extent_km2 / ct.loc[BASE, "extent_km2"] - 1) * 100
ct.round(3).to_csv(f"{OUT}/case_table.csv"); print(ct.round(2).to_string())

# ---- depth classes
bins = [0.1, 1, 2, 4, 8, np.inf]; lab = ["0.1–1 m", "1–2 m", "2–4 m", "4–8 m", "≥8 m"]
dc = pd.DataFrame({c: pd.cut(D[c][iy, ix][W[c][iy, ix]], bins, labels=lab, right=False).value_counts().reindex(lab) * CELL / 1e6 for c in CASES}).T
dc.round(3).to_csv(f"{OUT}/depth_classes.csv"); print(dc.round(2).to_string())

# ---- recurrence: number of the 7 cases that flood each cell
n = sum(W[c][iy, ix].astype(int) for c in CASES)
rec = pd.Series(n[n > 0]).value_counts().sort_index() * CELL / 1e6
rec = pd.DataFrame(dict(km2=rec, share=rec / rec.sum())); rec.index.name = "n_cases"
rec.round(4).to_csv(f"{OUT}/recurrence.csv"); print(rec.round(3).to_string())
only500 = (W["RP500_all"][iy, ix] & (n == 1)).sum() * CELL / 1e6
print(f"flooded only by 500yr: {only500:.2f} km2; all seven = 96hr extent? {np.array_equal(n == 7, W['RP100_D96h'][iy, ix])}, "
      f"cells in 96hr not in all: {(W['RP100_D96h'][iy, ix] & (n < 7)).sum()}")

# ---- observed annual peaks at Centreville (USGS 02424000), Weibull empirical return period
t = pd.read_csv("data/raw/usgs_ratings/02424000_peaks.rdb", sep="\t", comment="#", dtype=str).iloc[1:]
t = t[t.peak_va.notna()]
cd = t.peak_cd.fillna("").str.split(",")
ok = ~cd.apply(lambda z: any(v.strip() in ("7", "3", "4", "8", "O") for v in z))   # same filter as compare_hms_peaks_with_observed.py
q = np.sort(t[ok].peak_va.astype(float).values * 0.0283168)[::-1]
yrs = pd.to_datetime(t[ok].peak_dt, errors="coerce").dt.year
nobs = len(q)
print(f"observed peaks: n={nobs}, years {int(yrs.min())}-{int(yrs.max())}, max {q.max():.0f} m3/s")
op = []
for c in CASES:
    for src, v in (("HMS", ct.loc[c, "hms_peak_m3s"]), ("TRITON", ct.loc[c, "triton_peak_m3s"])):
        m = int((q >= v).sum())
        op.append(dict(case=c, source=src, peak_m3s=v, n_obs_at_or_above=m, empirical_T_yr=(nobs + 1) / m if m else np.nan,
                       above_all_observed=m == 0))
op = pd.DataFrame(op); op.round(3).to_csv(f"{OUT}/observed_return_period.csv"); print(op.round(2).to_string(index=False))
pd.DataFrame(dict(rank=np.arange(1, nobs + 1), peak_m3s=q, T_weibull_yr=(nobs + 1) / np.arange(1, nobs + 1))).round(3).to_csv(f"{OUT}/observed_peaks_ranked.csv", index=False)

