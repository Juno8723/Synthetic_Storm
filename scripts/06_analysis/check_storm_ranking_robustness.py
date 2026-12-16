"""Is the first-ranked storm of the 120-scenario Cahaba flow estimate robust? argv[1] = output folder."""
import os, sys
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import fit_hms_response as S
OUT = sys.argv[1]; G, cs = S.G, S.cs
if os.path.exists(OUT + "/ensemble120_winners.csv"): raise SystemExit("exists")
hm = pd.read_csv(OUT + "/hms_metrics.csv"); V = hm.pivot(index="gauge", columns="case", values="V168_Mm3"); VT = hm.pivot(index="gauge", columns="case", values="V_extrap_Mm3")
L = pd.read_csv("data/01_atlas14_storms/hyetographs/atlas14_controlled_storm_hyetographs_main_noaa_native_long.csv", dtype={"huc8_id": str}, low_memory=False); L = L[L.huc8_id == "03150202"]
RN = {}
for k, d in L.groupby(["return_period_year", "duration_hour", "temporal_case_final"]):
    d = d.sort_values("time_hour"); cum = np.maximum.accumulate(d.cumulative_rainfall) * 25.4; RN[k] = np.diff(np.interp(np.arange(0, k[1] + 1), d.time_hour, cum))
b = L[(L.duration_hour == 96) & (L.temporal_case_final.str.startswith("third"))]; b = b[b.return_period_year == 100].sort_values("time_hour"); inc = np.diff(b.cumulative_rainfall) * 25.4; print("96h Q3 negative steps:", (inc < 0).sum(), "largest", inc.min().round(3), "mm of", (b.cumulative_rainfall.iloc[-1] * 25.4).round(1), "at h", b.time_hour.to_numpy()[1:][inc < 0])
def vol(g, tr, ia, f, tgt):   # volume = m * excess, m from training cases
    e = np.array([S.exc(S.R[c], ia, f).sum() for c in tr]); y = tgt.loc[g, tr].to_numpy(float); return (e / y * 1).dot(np.ones(len(e))) and np.sum((e / y)) / np.sum((e / y) ** 2)
jobs = [(g, [c for c in cs if c != o]) for g in G for o in [None] + cs]
if __name__ == "__main__":
    with Pool(24) as po: res = dict(zip([(g, o) for g in G for o in [None] + cs], po.map(S.best, jobs, chunksize=1)))
    er, win, est = [], [], []
    for (g, o), ((ia, f), u, _) in res.items():
        tr = [c for c in cs if c != o]; m, mt = vol(g, tr, ia, f, V), vol(g, tr, ia, f, VT)
        for c in ([o] if o else cs):
            x = S.exc(S.R[c], ia, f).sum(); er.append(dict(kind="held-out" if o else "in", gauge=g, case=c, V168_err=(m * x / V.loc[g, c] - 1) * 100, Vtot_err=(mt * x / VT.loc[g, c] - 1) * 100))
        rows = []
        for (rp, D, pat), r in RN.items():
            e = S.exc(r, ia, f); rows.append(dict(rp=rp, dur=D, pat=pat, peak=(S.X(e, 220) @ u).max() * S.A[g] / 3.6, V168=m * e.sum(), Vtot=mt * e.sum(), excess=e.sum(), rain=r.sum()))
        E = pd.DataFrame(rows).assign(gauge=g, left_out=o or "none")
        if o is None: est.append(E)
        for rp, d in E.groupby("rp"):
            for q in ("peak", "V168"):
                d2 = d.sort_values(q, ascending=False); win.append(dict(gauge=g, left_out=o or "none", rp=rp, metric=q, dur=d2.dur.iloc[0], pat=d2.pat.iloc[0], lead_pct=(d2[q].iloc[0] / d2[q].iloc[1] - 1) * 100, second=f"{d2.dur.iloc[1]}h {d2.pat.iloc[1]}"))
    er, win, est = pd.DataFrame(er), pd.DataFrame(win), pd.concat(est)
    win.to_csv(OUT + "/ensemble120_winners.csv", index=False); est.round(4).to_csv(OUT + "/ensemble120_robustness_estimates.csv", index=False); er.round(4).to_csv(OUT + "/hms_volume_loo.csv", index=False)
    print(er.groupby("kind")[["V168_err", "Vtot_err"]].agg(lambda s: s.abs().max())); print(er[er.kind == "held-out"].pivot(index="case", columns="gauge", values="V168_err")[G].round(2))
    w = win.assign(s=win.dur.astype(str) + "h " + win.pat.str.split("_").str[0]); print(w.groupby(["metric", "rp", "s"]).size().unstack(fill_value=0)); print(w[w.left_out == "none"].groupby(["metric", "rp"]).lead_pct.agg(["min", "median", "max"]).round(2)); print(w[(w.left_out == "none") & (w.gauge == "Centreville")].round(2).to_string())
    c = est[(est.gauge == "Centreville")]; 
    for q in ("peak", "V168"): print(q, "rp100"); print(c[c.rp == 100].pivot(index="pat", columns="dur", values=q).round(0))
    a = c.groupby("rp").apply(lambda d: pd.Series(dict(max_rain=f"{d.loc[d.rain.idxmax()].dur}h", peak_of_wettest_rank=int(d.peak.rank(ascending=False).loc[d.rain.idxmax()]) if d.index.is_unique else np.nan))); print(a)
    # loss/excess view for 100-yr
    print(c[c.rp == 100].assign(eff=c.excess / c.rain).pivot(index="pat", columns="dur", values="excess").round(0))
