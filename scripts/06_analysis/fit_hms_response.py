"""What rainfall-runoff structure reproduces the 7 HMS runs, tested by leave-one-case-out,
then used to ESTIMATE (not simulate) the flow metrics of all 120 Cahaba scenarios at six gauges.
Model (identified from HMS output, not read from the HMS project): excess = max(rain - initial loss - constant loss rate, 0);
flow = excess convolved with a non-negative hourly response; below 0.2 x peak on the falling limb, exponential recession
with the constant measured in the HMS output (107.55 h). argv[1] = output folder; refuses to overwrite."""
import os, sys
import numpy as np, pandas as pd
from scipy.optimize import nnls, minimize
from multiprocessing import Pool
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import settings_03150202_cahaba as C
OUT = sys.argv[1]
gs = pd.read_csv(C.SETUP + "/gauges_snapped.csv", dtype={"gage_id": str}); G = list(gs.name)
hm = pd.read_csv(OUT + "/hms_metrics.csv"); A = hm.drop_duplicates("gauge").set_index("gauge").area_km2.to_dict()
cs = list(C.CASES); R = {c: pd.read_csv(C.RAIN.format(f=C.CASES[c][1])).incremental_rainfall_mm.to_numpy(float)[1:] for c in cs}
Q = {(c, g.name): pd.read_csv(C.HMS.format(case=c, g=g.gage_id)).iloc[:, 1].to_numpy(float) for c in cs for g in gs.itertuples()}
NU, K, RB = 90, 107.55, .2
def exc(r, ia, f):
    o = np.zeros_like(r); rem = ia
    for i, x in enumerate(r):
        a = min(x, rem); rem -= a; o[i] = max(x - a - f, 0)
    return o
def X(e, n):
    M = np.zeros((n, NU))
    for j in range(NU):
        m = min(len(e), n - j)
        if m > 0: M[j:j + m, j] = e[:m]
    return M
def fit(g, tr, ia, f):
    a = A[g] / 3.6; MS, YS = [], []
    for c in tr:
        q = Q[c, g]; k = int(q.argmax()); n = k + int(np.argmax(q[k:] <= .21 * q.max())) + 1
        MS.append(X(exc(R[c], ia, f), n) * a / q.max()); YS.append(q[:n] / q.max())
    return nnls(np.vstack(MS), np.concatenate(YS), maxiter=3000)
def best(a):
    g, tr = a
    b = min((minimize(lambda p: fit(g, tr, *p)[1], x0, method="Nelder-Mead", options=dict(xatol=.005, fatol=1e-6, maxiter=200), bounds=[(0, 40), (1, 5)])
             for x0 in ((1, 3.96), (6, 3.9), (14, 3.88))), key=lambda z: z.fun)
    return b.x, fit(g, tr, *b.x)[0], b.fun
def hyd(g, u, r, ia, f, n=700):
    q = (X(exc(r, ia, f), n) @ u) * A[g] / 3.6
    if q.max() <= 0: return q
    k = int(q.argmax()); j = k + int(np.argmax(q[k:] <= RB * q.max())); q[j:] = q[j] * np.exp(-np.arange(n - j) / K); return q
def met(q): return dict(peak=q.max(), tp=int(q.argmax()) + 1, V168=q[:168].sum() * .0036, Vtot=q[:360].sum() * .0036)
if __name__ == "__main__":
    P = [p for p in ("hms_structure_loo.csv", "ensemble120_flow_estimates.csv", "hms_structure_params.csv") if os.path.exists(f"{OUT}/{p}")]
    if P: raise SystemExit(f"{P} exist; not overwriting")
    jobs = [(g, [c for c in cs if c != o]) for g in G for o in [None] + cs]
    with Pool(24) as po: res = dict(zip([(g, o) for g in G for o in [None] + cs], po.map(best, jobs, chunksize=1)))
    par, loo = [], []
    for (g, o), ((ia, f), u, fun) in res.items():
        if o is None: par.append(dict(gauge=g, initial_loss_mm=ia, const_loss_mm_h=f, response_volume=u.sum(), residual=fun))
        for c in (cs if o is None else [o]):
            p = hyd(g, u, R[c], ia, f); q = Q[c, g]; a, b = met(p), met(q); n = min(168, len(q))
            V = lambda x: x
            loo.append(dict(kind="in-sample" if o is None else "held-out", gauge=g, case=c, peak_err_pct=(a["peak"] / b["peak"] - 1) * 100, tp_err_h=a["tp"] - b["tp"],
                            V168_err_pct=(a["V168"] / b["V168"] - 1) * 100, NSE=1 - ((p[:n] - q[:n]) ** 2).sum() / ((q[:n] - q[:n].mean()) ** 2).sum(), ia=ia, f=f))
    par, loo = pd.DataFrame(par), pd.DataFrame(loo)
    par.round(4).to_csv(OUT + "/hms_structure_params.csv", index=False); loo.round(4).to_csv(OUT + "/hms_structure_loo.csv", index=False)
    print(par.round(3).to_string()); print(loo.groupby("kind")[["peak_err_pct", "V168_err_pct", "tp_err_h"]].agg(lambda s: s.abs().max())); print(loo.groupby("kind").NSE.min())
    ho = loo[loo.kind == "held-out"]; print(ho.pivot(index="case", columns="gauge", values="peak_err_pct")[G].round(2)); print(ho.pivot(index="case", columns="gauge", values="V168_err_pct")[G].round(2)); print(ho.pivot(index="case", columns="gauge", values="tp_err_h")[G])
    L = pd.read_csv("data/01_atlas14_storms/hyetographs/atlas14_controlled_storm_hyetographs_main_noaa_native_long.csv", dtype={"huc8_id": str}, low_memory=False)
    L = L[L.huc8_id == "03150202"]; rows = []
    for (rp, D, pat), d in L.groupby(["return_period_year", "duration_hour", "temporal_case_final"]):
        d = d.sort_values("time_hour"); cum = np.maximum.accumulate(d.cumulative_rainfall) * 25.4
        r = np.diff(np.interp(np.arange(0, D + 1), d.time_hour, cum))
        for g in G:
            (ia, f), u, _ = res[(g, None)]
            rows.append(dict(rp=rp, dur=D, pat=pat, gauge=g, rain_mm=r.sum(), max1h_mm=r.max(), excess_mm=exc(r, ia, f).sum(), **met(hyd(g, u, r, ia, f))))
    E = pd.DataFrame(rows); E.round(4).to_csv(OUT + "/ensemble120_flow_estimates.csv", index=False)
    print(len(E))
    mp = {"RP010_all": (10, 24, "all_cases_p50"), "RP100_all": (100, 24, "all_cases_p50"), "RP500_all": (500, 24, "all_cases_p50"), "RP100_Q1": (100, 24, "first_quartile_peak_p50"), "RP100_Q4": (100, 24, "fourth_quartile_peak_p50"), "RP100_D6h": (100, 6, "all_cases_p50"), "RP100_D96h": (100, 96, "all_cases_p50")}
    print("same scenario from ensemble file vs HMS (Centreville): ", {c: (round(float(E[(E.gauge == "Centreville") & (E.rp == k[0]) & (E.dur == k[1]) & (E.pat == k[2])].peak.iloc[0]), 1), round(Q[c, "Centreville"].max(), 1)) for c, k in mp.items()})
    for g in ("MtnBrook", "Helena", "Centreville"):
        for m in ("peak", "V168", "Vtot", "tp"):
            e = E[(E.gauge == g) & (E.rp == 100)]; print(g, m, "100-yr"); print(e.pivot(index="pat", columns="dur", values=m).round(1).to_string())
    for m in ("peak", "V168", "Vtot"):
        print("max", m); i = E.loc[E.groupby(["gauge", "rp"])[m].idxmax()]; print(i.assign(s=i.dur.astype(str) + "h " + i.pat.str[:8]).pivot(index="rp", columns="gauge", values="s")[G].to_string())
        # lead over 2nd
        ld = E.groupby(["gauge", "rp"])[m].apply(lambda s: (s.nlargest(2).iloc[0] / s.nlargest(2).iloc[1] - 1) * 100); print(ld.unstack(0)[G].round(2).to_string())
