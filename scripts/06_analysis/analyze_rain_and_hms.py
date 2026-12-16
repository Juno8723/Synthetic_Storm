"""Rainfall ensemble (7,080 scenarios) and HMS responses (7 cases x 6 gauges).
Everything is recomputed from the raw project files. Writes CSVs to the folder given as argv[1] (must be empty of them)."""
import os, sys
import numpy as np, pandas as pd
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
def w(df, n, **k):
    p = os.path.join(OUT, n)
    if os.path.exists(p): raise SystemExit(p + " exists; not overwriting")
    df.to_csv(p, index=False, **k)
# ---------- A rainfall ensemble
L = pd.read_csv("data/01_atlas14_storms/hyetographs/atlas14_controlled_storm_hyetographs_main_noaa_native_long.csv", dtype={"huc8_id": str}, low_memory=False,
    usecols=["scenario_id", "huc8_id", "huc8_name", "return_period_year", "duration_hour", "temporal_case_final", "time_hour", "cumulative_fraction", "cumulative_rainfall", "rainfall_depth", "temporal_distribution_area"])
rows = []
for sid, g in L.groupby("scenario_id", sort=False):
    g = g.sort_values("time_hour"); t = g.time_hour.to_numpy(); c = g.cumulative_rainfall.to_numpy() * 25.4; D = g.duration_hour.iloc[0]
    ts = np.arange(0, D + .001, .25); f = lambda x: np.interp(x, t, c, left=0, right=c[-1])
    r = {"scenario_id": sid, "huc8": g.huc8_id.iloc[0], "name": g.huc8_name.iloc[0], "rp": g.return_period_year.iloc[0], "dur": D, "pat": g.temporal_case_final.iloc[0],
         "depth_mm": g.rainfall_depth.iloc[0] * 25.4, "end_mm": c[-1], "dt": t[1] - t[0], "monotone": bool((np.diff(c) >= -1e-9).all()),
         "t50_h": np.interp(.5 * c[-1], c, t), "area": g.temporal_distribution_area.iloc[0]}
    for W in (2, 6, 24): r[f"max{W}h_mm"] = max(f(ts + W) - f(ts)) if W <= D else c[-1]
    rows.append(r)
R = pd.DataFrame(rows); w(R.round(4), "rain_scenarios.csv")
print("scenarios", len(R), "HUC8", R.huc8.nunique(), "unique", R.scenario_id.is_unique, "cells complete", len(R.drop_duplicates(["huc8", "rp", "dur", "pat"])))
print("mass closure max |err| mm", (R.end_mm - R.depth_mm).abs().max(), "| monotone", R.monotone.all(), "| dt", R.groupby("dur").dt.unique().to_dict())
d = R.drop_duplicates(["huc8", "rp", "dur"])
print("depth increasing with RP:", d.sort_values("rp").groupby(["huc8", "dur"]).depth_mm.apply(lambda s: s.is_monotonic_increasing).all(),
      "with duration:", d.sort_values("dur").groupby(["huc8", "rp"]).depth_mm.apply(lambda s: s.is_monotonic_increasing).all())
# variance split of ln(metric), balanced design
for m in ("depth_mm", "max2h_mm", "max6h_mm", "max24h_mm"):
    y = np.log(R[m]); tot = ((y - y.mean()) ** 2).sum()
    o = {k: ((y.groupby(R[k]).transform("mean") - y.mean()) ** 2).sum() / tot * 100 for k in ("huc8", "rp", "dur", "pat")}
    print(m, {k: round(v, 1) for k, v in o.items()}, "interactions", round(100 - sum(o.values()), 1))
h = d[(d.rp == 100)].pivot(index=["huc8", "name"], columns="dur", values="depth_mm").reset_index()
h["r96_24"] = h[96] / h[24]; h["r6_24"] = h[6] / h[24]
h5 = d[d.dur == 24].pivot(index="huc8", columns="rp", values="depth_mm"); h["r500_10"] = (h5[500] / h5[10]).reindex(h.huc8).to_numpy()
w(h.round(4), "rain_huc8_100yr.csv")
for c in (6, 12, 24, 96, "r96_24", "r6_24", "r500_10"):
    v = h[c]; me = v[h.huc8 == "03150202"].iloc[0]; print(c, "state min/med/max", v.min().round(2), v.median().round(2), v.max().round(2), "Cahaba", round(me, 3), "rank from low", int((v < me).sum()) + 1, "/59")
mx = R.loc[R.groupby("huc8").max2h_mm.idxmax()]; print("scenario w/ max 2h rain per HUC8:", mx.groupby(["rp", "dur", "pat"]).size().to_dict())
mxx = R[R.rp == 100]; mxx = mxx.loc[mxx.groupby("huc8").max24h_mm.idxmax()]; print("100-yr max 24h rain:", mxx.groupby(["dur", "pat"]).size().to_dict())
# ---------- B HMS
gs = pd.read_csv(os.path.join(C.SETUP, "gauges_snapped.csv"), dtype={"gage_id": str})
site = pd.read_csv("data/raw/usgs_nwis/cahaba_sites_expanded.rdb", sep="\t", comment="#", dtype=str).iloc[1:]
A = dict(zip(site.site_no, site.drain_area_va.astype(float) * 2.589988))
rows = []
for c, v in C.CASES.items():
    p = C.RAIN.format(f=v[1]); r = pd.read_csv(p)
    rt, ri = r.time_hour.to_numpy(float), r.incremental_rainfall_mm.to_numpy(float); P = ri.sum(); t50 = np.interp(.5 * P, np.cumsum(ri), rt)
    for g in gs.itertuples():
        q = pd.read_csv(C.HMS.format(case=c, g=g.gage_id)).iloc[:, 1].to_numpy(float); n = len(q); k = int(np.argmax(q)); t = np.arange(1, n + 1.)
        a = A[g.gage_id]; o = {"case": c, "gauge": g.name, "area_km2": round(a, 1), "rain_mm": P, "rain_t50_h": t50, "n_h": n, "q1": q[0], "peak": q[k], "tp_h": t[k],
             "near_peak_h_99pct": int((q >= .99 * q[k]).sum()), "hours_ge_50pct": int((q >= .5 * q[k]).sum()), "q168_over_peak": q[167] / q[k]}
        for W in (72, 96, 168, 360): o[f"V{W}_Mm3"] = q[:W].sum() * 3600 / 1e6 if n >= W else np.nan
        o["runoff168_mm"] = o["V168_Mm3"] * 1e3 / a; o["ratio168"] = o["runoff168_mm"] / P
        o["runoff360_mm"] = o["V360_Mm3"] * 1e3 / a; o["ratio360"] = o["runoff360_mm"] / P
        s = -np.polyfit(t[143:168], np.log(q[143:168]), 1)[0]; o["recess_k_h"] = 1 / s                      # last 24 h
        o["V_extrap_Mm3"] = o["V168_Mm3"] + q[167] / s * 3600 / 1e6; o["extrap_runoff_mm"] = o["V_extrap_Mm3"] * 1e3 / a
        rows.append(o)
H = pd.DataFrame(rows); w(H.round(4), "hms_metrics.csv")
G = list(gs.name)
for m in ("area_km2", "peak", "tp_h", "near_peak_h_99pct", "hours_ge_50pct", "V168_Mm3", "V360_Mm3", "runoff168_mm", "ratio168", "ratio360", "recess_k_h", "V_extrap_Mm3", "extrap_runoff_mm", "q1", "q168_over_peak"):
    print("\n" + m); print(H.pivot(index="case", columns="gauge", values=m)[G].round(2).to_string())
print(H.drop_duplicates("case")[["case", "rain_mm", "rain_t50_h"]])
