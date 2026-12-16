"""Standard extreme / frequency-flood analyses possible with project data. argv[1] = folder.
Observed frequency curves describe the gauge record; they are not used to create flood scenarios."""
import os, sys
import numpy as np, pandas as pd
from scipy import stats
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]; import settings_03150202_cahaba as C
OUT = sys.argv[1]; CS = list(C.CASES); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)
def w(d, n):
    p = f"{OUT}/{n}"
    if os.path.exists(p): raise SystemExit(p + " exists")
    d.round(5).to_csv(p, index=False)
gs = pd.read_csv(C.SETUP + "/gauges_snapped.csv", dtype={"gage_id": str}); H = pd.read_csv(OUT + "/hms_metrics.csv"); G = list(gs.name); CF = .0283168
# 1 observed annual peaks: trend, seasonality, empirical return period, LP3 / GEV with bootstrap -------------------------------
rows, seas, emp = [], [], []; rng = np.random.default_rng(7)
def lp3(x, T): y = np.log10(x); return 10 ** stats.pearson3.ppf(1 - 1 / T, stats.skew(y, bias=False), y.mean(), y.std(ddof=1))
def gev(x, T):
    x = np.sort(x); n = len(x); j = np.arange(1, n + 1); b0 = x.mean(); b1 = ((j - 1) / (n - 1) * x).mean(); b2 = ((j - 1) * (j - 2) / (n - 1) / (n - 2) * x).mean(); l1, l2, l3 = b0, 2 * b1 - b0, 6 * b2 - 6 * b1 + b0; t3 = l3 / l2; c = 2 / (3 + t3) - np.log(2) / np.log(3); k = 7.859 * c + 2.9554 * c * c
    from scipy.special import gamma
    a = l2 * k / ((1 - 2 ** -k) * gamma(1 + k)); xi = l1 - a * (1 - gamma(1 + k)) / k; return xi + a / k * (1 - (-np.log(1 - 1 / T)) ** k)
for g in gs.itertuples():
    t = pd.read_csv(f"data/raw/usgs_ratings/{g.gage_id}_peaks.rdb", sep="\t", comment="#", dtype=str).iloc[1:]; t = t[t.peak_va.notna()]; k = ~t.peak_cd.fillna("").str.split(",").apply(lambda z: any(x.strip() in ("7", "3", "4", "8", "O") for x in z)); t = t[k]
    x = t.peak_va.astype(float).to_numpy() * CF; yr = t.peak_dt.str[:4].astype(int).to_numpy(); mo = t.peak_dt.str[5:7].astype(int).to_numpy(); n = len(x)
    tau, p = stats.kendalltau(yr, x); sl = stats.theilslopes(x, yr)[0]; m_ = mo[mo > 0]; th = 2 * np.pi * (m_ - .5) / 12; rr = np.hypot(np.cos(th).mean(), np.sin(th).mean())
    rows.append(dict(gauge=g.name, n=n, y0=yr.min(), y1=yr.max(), kendall_tau=tau, p=p, sen_slope_m3s_yr=sl, max=x.max(), **{f"{f.__name__}{T}": f(x, T) for f in (lp3, gev) for T in (2, 10, 50, 100, 500)}, **{f"lp3_{T}_{q}": np.percentile([lp3(rng.choice(x, n), T) for _ in range(1000)], q) for T in (10, 100) for q in (5, 95)}))
    seas.append(dict(gauge=g.name, concentration=rr, winter_spring_share_DJFMA=np.isin(m_, (12, 1, 2, 3, 4)).mean(), top5_months=list(mo[np.argsort(-x)[:5]])))
    for c in CS: q = H[(H.gauge == g.name) & (H.case == c)].peak.iloc[0]; r = int((x >= q).sum()); emp.append(dict(gauge=g.name, case=c, n=n, n_at_or_above=r, empirical_T_weibull=(n + 1) / r if r else np.nan, below_T=(n + 1)))
F = pd.DataFrame(rows); w(F, "observed_peak_frequency.csv"); print(F[["gauge", "n", "y0", "y1", "kendall_tau", "p", "sen_slope_m3s_yr", "lp32", "gev2", "lp310", "gev10", "lp3100", "gev100", "lp3500", "gev500"]].round(2)); print(pd.DataFrame(seas).round(2).to_string()); w(pd.DataFrame(seas), "observed_peak_seasonality.csv"); w(pd.DataFrame(emp), "observed_empirical_return_period.csv"); print(pd.DataFrame(emp).pivot(index="case", columns="gauge", values="empirical_T_weibull")[G].round(1))
# 2 7-day volume frequency from daily flows ---------------------------------------------------------------------------------------
rows = []
for g in gs.itertuples():
    d = pd.read_csv(f"data/raw/usgs_nwis/{g.gage_id}_dv_00060.rdb", sep="\t", comment="#", dtype=str).iloc[1:]; qc = [c for c in d.columns if c.endswith("00060_00003")][0]; s = pd.Series(pd.to_numeric(d[qc], errors="coerce").to_numpy(), index=pd.to_datetime(d.datetime)).asfreq("D") * CF
    v = (s.rolling(7, min_periods=7).sum() * 86400 / 1e6); wy = v.index.year + (v.index.month >= 10); cnt = s.notna().groupby(wy).sum(); am = v.groupby(wy).max(); am = am[cnt >= 350].dropna()
    for c in CS: h = H[(H.gauge == g.name) & (H.case == c)].iloc[0]; rows.append(dict(gauge=g.name, case=c, n_years=len(am), am7_median=am.median(), am7_max=am.max(), hms_V168=h.V168_Mm3, years_above=int((am > h.V168_Mm3).sum()), emp_T=(len(am) + 1) / max((am >= h.V168_Mm3).sum(), np.nan) if (am >= h.V168_Mm3).any() else np.nan))
V = pd.DataFrame(rows); w(V, "observed_7day_volume.csv"); print("7-day: years above HMS V168"); print(V.pivot(index="case", columns="gauge", values="years_above")[G]); print(V.drop_duplicates("gauge")[["gauge", "n_years", "am7_median", "am7_max"]].round(1)); print(V.pivot(index="case", columns="gauge", values="hms_V168")[G].round(0))
# 3 rainfall DDF / growth --------------------------------------------------------------------------------------------------------------
R = pd.read_csv(OUT + "/rain_scenarios.csv", dtype={"huc8": str}); d = R.drop_duplicates(["huc8", "rp", "dur"]); ca = d[d.huc8 == "03150202"].pivot(index="dur", columns="rp", values="depth_mm"); print(ca.round(0)); w(ca.reset_index(), "rain_cahaba_depth_duration.csv")
g24 = d[d.dur == 24].pivot(index="huc8", columns="rp", values="depth_mm"); gr = g24.div(g24[10], axis=0); print("growth to 10-yr, 24h: state min/median/max; Cahaba"); print(pd.DataFrame(dict(min=gr.min(), med=gr.median(), max=gr.max(), cahaba=gr.loc["03150202"])).round(2))
ex = d.assign(n=d.depth_mm / d.dur ** 0).copy(); ds = d[d.rp == 100].pivot(index="huc8", columns="dur", values="depth_mm"); b = ds.apply(lambda r: np.polyfit(np.log([6, 12, 24, 96]), np.log(r[[6, 12, 24, 96]]), 1)[0], axis=1); print("depth-duration exponent (100-yr) state range, Cahaba", b.min().round(3), b.median().round(3), b.max().round(3), b["03150202"].round(3)); w(pd.DataFrame(dict(huc8=b.index, ddf_exponent=b.values, growth500_10=(g24[500] / g24[10]).reindex(b.index).values)), "rain_state_depth_duration.csv")
# 5 HMS peaks vs LP3 flood frequency of the observed annual peaks (bootstrap 90% band) --------------------------------------------------
hp = {m: H.pivot(index="gauge", columns="case", values=m) for m in ("peak",)}
rows = []; rng = np.random.default_rng(1)
for g in gs.set_index("name").itertuples():
    t = pd.read_csv(f"data/raw/usgs_ratings/{g.gage_id}_peaks.rdb", sep="\t", comment="#", dtype=str).iloc[1:]; t = t[t.peak_va.notna()]
    cd = t.peak_cd.fillna("").astype(str); k = ~cd.str.split(",").apply(lambda z: any(x.strip() in ("7", "3", "4", "8", "O") for x in z)); q = t[k].peak_va.astype(float).to_numpy() * .0283168
    x = np.log10(q)
    def quant(x, T):
        s = stats.skew(x, bias=False); return 10 ** (x.mean() + x.std(ddof=1) * stats.pearson3.ppf(1 - 1 / T, s))
    for T, c in ((10, "RP010_all"), (100, "RP100_all"), (500, "RP500_all")):
        bs = [quant(rng.choice(x, len(x)), T) for _ in range(2000)]
        h = hp["peak"].loc[g.Index]; rows.append(dict(gauge=g.Index, n_peaks=len(q), n_code6=int(cd[k].str.contains("6").sum()), T=T, LP3=quant(x, T), lo90=np.percentile(bs, 5), hi90=np.percentile(bs, 95), HMS=h[c], ratio=h[c] / quant(x, T), max_obs=q.max()))
        if T == 100: rows[-1].update(HMS_min_100yr=h[[k2 for k2 in CS if k2.startswith("RP100")]].min(), HMS_max_100yr=h[[k2 for k2 in CS if k2.startswith("RP100")]].max())
Z = pd.DataFrame(rows); w(Z, "flood_frequency_check.csv"); print(Z.round(2).to_string())
# 7 specific discharge
H["q_sp"] = H.peak / H.area_km2; print(H.pivot(index="case", columns="gauge", values="q_sp")[G].round(2)); w(H[["case", "gauge", "q_sp", "ratio168", "tp_h"]], "hms_specific_discharge.csv")
