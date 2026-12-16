"""Full analysis, part 4: balance, peak-order decomposition, flow->extent test, sensitivity, flood-frequency check. argv[1] = output folder."""
import os, sys, itertools
import numpy as np, pandas as pd
from scipy import stats
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../scripts', d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis", "../docs/archive/2026-11_triton_first_runs/scripts")]
import compare_triton_gauge_inflow_mainstem_cases as C
import build_triton_gauge_inflow_mainstem_duration_inputs as B
OUT = sys.argv[1]; CS = list(C.CASES); pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 400)
def w(d, n):
    p = f"{OUT}/{n}"
    if os.path.exists(p): raise SystemExit(p + " exists")
    d.round(5).to_csv(p, index=False)
dom = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv"); gs = pd.read_csv(B.SETUP + "/gauges_snapped.csv", dtype={"gage_id": str}).set_index("name"); sg = gs.s_km.to_dict()
jn = pd.read_csv(B.SETUP + "/junctions.csv"); jn["reach_from"] = jn.reach_from.replace({"Hoover": "CahabaHts"}); jn["reach_to"] = jn.reach_to.replace({"Hoover": "Acton"})
jn["w"] = jn.A_total_km2 / jn.groupby(["reach_from", "reach_to"]).A_total_km2.transform("sum")
F = {c: B.flows_for(c, gs, jn)[0] for c in CS}
H = pd.read_csv(OUT + "/hms_metrics.csv"); S = pd.read_csv(OUT + "/triton_sections.csv"); S = S[S.section != "inflow_check"]
M = pd.read_csv(OUT + "/triton_reach_metrics.csv"); df = pd.read_pickle(OUT + "/triton_cells.pkl")
# 1 balance and 2 peak decomposition ---------------------------------------------------------------
rows = []
for _, d in dom.iterrows():
    for c in CS:
        n, X = B.domain_hyg(d, F[c], gs, jn); t = X[:, 0]
        for q in S[(S.domain == d.domain) & (S.case == c)].itertuples():
            up = [1.0] + [0.0] * 0; tot = B.shift(X[:, 1], t, (q.s_km - d.s_from_km) / F[c]["c"]); inst = X[:, 1].copy(); m = t <= 96
            for k, nm in enumerate(n[1:], 2):
                sk = float(jn[jn.junction == nm].s_km.iloc[0])
                if sk <= q.s_km: tot = tot + B.shift(X[:, k], t, (q.s_km - sk) / F[c]["c"]); inst = inst + X[:, k]
            ref = F[c]["Q"][q.section].max() if q.section in gs.index else np.nan
            rows.append(dict(domain=d.domain, section=q.section, s_km=q.s_km, case=c, in96_above_Mm3=np.trapezoid(inst[m], t[m]) * .0036, out96_Mm3=q.out96_Mm3,
                             hms_peak=ref, translated_peak=tot.max(), triton_peak=q.qmax, sharp_h50=int((tot >= .5 * tot.max()).sum())))
P = pd.DataFrame(rows); P["out_in"] = P.out96_Mm3 / P.in96_above_Mm3; P["attenuation"] = P.triton_peak / P.translated_peak; w(P, "peak_decomposition.csv")
for v in ("out_in", "attenuation", "sharp_h50", "triton_peak"): print(v); print(P.pivot(index=["s_km", "section"], columns="case", values=v)[CS].round(3))
p = P.pivot(index=["s_km", "section"], columns="case", values=["hms_peak", "translated_peak", "triton_peak"])
R = pd.DataFrame({k: (p[k]["RP100_Q1"] / p[k]["RP100_Q4"] - 1) * 100 for k in ("hms_peak", "translated_peak", "triton_peak")}); print("Q1 vs Q4 peak %: HMS -> injected+translated -> TRITON"); print(R.round(2)); w(R.reset_index(), "q1_vs_q4_peak_chain.csv")
print("corr attenuation vs sharpness (h above 50%)", P.dropna().groupby("section").apply(lambda g: round(stats.spearmanr(g.sharp_h50, g.attenuation)[0], 2)).to_dict())
# 3 flow -> extent ----------------------------------------------------------------------------------
pairs = {"D1": ("MtnBrook", "CahabaHts"), "D2": ("CahabaHts", "Acton"), "D3": ("Acton", "Helena"), "D4": ("Helena", "Centreville"), "D5": ("Helena", "Centreville"), "D6": ("Helena", "Centreville")}
hp = {m: H.pivot(index="gauge", columns="case", values=m) for m in ("peak", "V168_Mm3", "V_extrap_Mm3", "tp_h", "hours_ge_50pct")}
sp = S.pivot(index="domain", columns="case", values="qmax") if not S.duplicated(["domain", "case"]).any() else S.sort_values("s_km").groupby(["domain", "case"]).tail(1).pivot(index="domain", columns="case", values="qmax")
ev = {a: M.pivot(index="domain", columns="case", values=a) for a in ("area_0.05", "area_0.1", "area_0.3", "area_0.5", "area_1.0", "area_2.0", "vol_Mm3", "mean_depth", "p99", "max_depth")}
res, pw = [], []
for D in list(dom.domain) + ["all"]:
    u, v = pairs.get(D, ("MtnBrook", "Centreville"))
    preds = {"HMS peak, upstream gauge": hp["peak"].loc[u], "HMS peak, downstream gauge": hp["peak"].loc[v], "HMS V168, upstream gauge": hp["V168_Mm3"].loc[u], "HMS V168, downstream gauge": hp["V168_Mm3"].loc[v],
             "HMS total volume (recession tail), downstream": hp["V_extrap_Mm3"].loc[v]}
    if D != "all": preds["TRITON peak, reach end"] = sp.loc[D]
    for a in ("area_0.1", "vol_Mm3", "mean_depth"):
        y = ev[a].loc[D]
        for pn, x in preds.items():
            cc = [c for c in CS if np.isfinite(x[c])]; lx, ly = np.log(x[cc].to_numpy(float)), np.log(y[cc].to_numpy(float)); b = np.polyfit(lx, ly, 1); r2 = np.corrcoef(lx, ly)[0, 1] ** 2
            loo = [abs(np.exp(np.polyval(np.polyfit(np.delete(lx, i), np.delete(ly, i), 1), lx[i]) - ly[i]) - 1) * 100 for i in range(len(cc))]
            res.append(dict(reach=D, response=a, predictor=pn, n=len(cc), slope=b[0], R2=r2, spearman=stats.spearmanr(lx, ly)[0], kendall=stats.kendalltau(lx, ly)[0], loo_mean_pct=np.mean(loo), loo_max_pct=max(loo),
                            max_choice_agrees=cc[int(lx.argmax())] == cc[int(ly.argmax())]))
            if a == "area_0.1":
                for i, j in itertools.combinations(cc, 2): pw.append(dict(reach=D, predictor=pn, a=i, b=j, dx=(x[i] / x[j] - 1) * 100, dy=(y[i] / y[j] - 1) * 100))
res, pw = pd.DataFrame(res), pd.DataFrame(pw); w(res, "flow_to_extent_fit.csv"); w(pw, "flow_to_extent_pairs.csv")
q = res[res.response == "area_0.1"]; print(q.round(3).drop(columns="response").to_string())
pw["agree"] = np.sign(pw.dx) == np.sign(pw.dy); pw["tie"] = pw.dy.abs() < .5
g = pw[pw.reach != "all"].groupby("predictor").agg(pairs=("agree", "size"), agree=("agree", "sum")); print(g); bad = pw[~pw.agree]; print("DISAGREEING pairs:"); print(bad.round(2).to_string())
# selection test: subsets
def sub(cases, lab):
    for D in list(dom.domain) + ["all"]:
        u, v = pairs.get(D, ("MtnBrook", "Centreville")); y = ev["area_0.1"].loc[D][cases]; z = y.sort_values(ascending=False)
        yield dict(subset=lab, reach=D, peak_up=hp["peak"].loc[u][cases].idxmax(), peak_dn=hp["peak"].loc[v][cases].idxmax(), vol_up=hp["V168_Mm3"].loc[u][cases].idxmax(), vol_dn=hp["V168_Mm3"].loc[v][cases].idxmax(), voltot_dn=hp["V_extrap_Mm3"].loc[v][cases].idxmax(),
                   extent=z.index[0], lead_pct=(z.iloc[0] / z.iloc[1] - 1) * 100, second=z.index[1], depth=ev["mean_depth"].loc[D][cases].idxmax(), p99=ev["p99"].loc[D][cases].idxmax(), maxdepth=ev["max_depth"].loc[D][cases].idxmax())
sel = pd.DataFrame([r for cs, l in ((CS, "7 cases"), ([c for c in CS if c.startswith("RP100")], "100-yr (5)"), (["RP100_Q1", "RP100_all", "RP100_Q4"], "100-yr 24-h (3)"), (["RP100_D6h", "RP100_all", "RP100_D96h"], "duration (3)")) for r in sub(cs, l)]); w(sel, "selection_test.csv"); print(sel.round(2).to_string())
# 4 sensitivity of Q1/All/Q4 ranking ------------------------------------------------------------------
rows = []; tri = ["RP100_Q1", "RP100_all", "RP100_Q4"]
seams = dom.s_from_km.tolist()[1:]
for lab, mask in (("all cells", np.ones(len(df), bool)), ("2 km around seams and first 1.5 km removed", ((df.s > 1.5) & np.all([np.abs(df.s - x) > 2 for x in seams], 0)).to_numpy())):
    for th in (.05, .1, .3, .5, 1, 2):
        for D in list(dom.domain) + ["all"]:
            g = df[mask & ((df.domain == D) if D != "all" else True)]; a = {c: (g[c] >= th).sum() * 1e-4 for c in CS}
            rows.append(dict(mask=lab, threshold=th, reach=D, Q1_vs_Q4_pct=(a["RP100_Q1"] / a["RP100_Q4"] - 1) * 100, Q1_vs_all_pct=(a["RP100_Q1"] / a["RP100_all"] - 1) * 100, all_vs_Q4_pct=(a["RP100_all"] / a["RP100_Q4"] - 1) * 100, D6_vs_all_pct=(a["RP100_D6h"] / a["RP100_all"] - 1) * 100,
                             RP500_vs_100_pct=(a["RP500_all"] / a["RP100_all"] - 1) * 100, RP10_vs_100_pct=(a["RP010_all"] / a["RP100_all"] - 1) * 100, D96_vs_all_pct=(a["RP100_D96h"] / a["RP100_all"] - 1) * 100))
E = pd.DataFrame(rows); w(E, "extent_sensitivity.csv"); print(E.pivot(index=["mask", "threshold"], columns="reach", values="Q1_vs_Q4_pct").round(2)); print(E[E.reach == "all"].round(1).to_string())
# spatial: cells only wet in one of Q1/Q4
print("Q1-only / Q4-only cells km2 (0.1 m):", {D: (round(((g.RP100_Q1 >= .1) & (g.RP100_Q4 < .1)).sum() * 1e-4, 3), round(((g.RP100_Q4 >= .1) & (g.RP100_Q1 < .1)).sum() * 1e-4, 3)) for D, g in df.groupby("domain")})
# common/nested: is each case's extent nested in the next larger one?
o = sorted(CS, key=lambda c: (df[c] >= .1).sum()); print("extent order", o, "fraction of smaller extent inside next larger:", [round(((df[a] >= .1) & (df[b] >= .1)).sum() / (df[a] >= .1).sum(), 4) for a, b in zip(o, o[1:])])
# 5 flood frequency ------------------------------------------------------------------------------------
rows = []; rng = np.random.default_rng(1)
for g in gs.itertuples():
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
