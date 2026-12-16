"""Depth classes per case and recurrence of inundation over the 7 simulated storms (raw MH cells, main-stem reach rule). argv[1] = folder."""
import os, sys
import numpy as np, pandas as pd
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../scripts', d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis", "../docs/archive/2026-11_triton_first_runs/scripts")]; import compare_triton_gauge_inflow_mainstem_cases as C
OUT = sys.argv[1]; CS = list(C.CASES); N = ("depth_classes.csv", "recurrence_by_reach.csv", "recurrence_threshold.csv", "core_depth.csv", "first_wet_groups.csv")
for n in N:
    if os.path.exists(f"{OUT}/{n}"): raise SystemExit(n + " exists")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
df = pd.read_pickle(OUT + "/triton_cells.pkl"); dom = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv").set_index("domain"); K = 1e-4
E = [.1, .5, 1, 2, 4, 1e9]; L = ["0.1-0.5", "0.5-1", "1-2", "2-4", ">4"]
R = []
for D in list(dom.index) + ["all"]:
    g = df if D == "all" else df[df.domain == D]
    for c in CS:
        h = g[c].to_numpy(); a = np.histogram(h[h >= .1], E)[0] * K; w = h[h >= .1]; R.append(dict(reach=D, case=c, **dict(zip(L, a)), total=a.sum(), median=np.median(w), p95=np.percentile(w, 95)))
R = pd.DataFrame(R); R.round(4).to_csv(f"{OUT}/{N[0]}", index=False); print(R[R.reach == "all"].round(2).to_string())
rr, rt = [], []
for th in (.1, .3, .5, 1.):
    W = df[CS].ge(th); n = W.sum(axis=1); t = n.value_counts().reindex(range(1, 8), fill_value=0) * K; rt.append(dict(threshold=th, union=(n > 0).sum() * K, **{f"n{i}": t[i] for i in range(1, 8)}))
    if th == .1:
        for D in list(dom.index) + ["all"]:
            m = n if D == "all" else n[df.domain == D]; u = (m > 0).sum() * K; km = dom.loc[D].s_to_km - dom.loc[D].s_from_km if D != "all" else 123.9; rr.append(dict(reach=D, km=km, union_km2=u, core7_km2=(m == 7).sum() * K, core_share=(m == 7).sum() * K / u, only1_km2=(m == 1).sum() * K, mean_width_core_m=(m == 7).sum() * K / km * 1e3, mean_width_union_m=u / km * 1e3, **{f"n{i}": (m == i).sum() * K for i in range(1, 8)}))
pd.DataFrame(rr).round(4).to_csv(f"{OUT}/{N[1]}", index=False); pd.DataFrame(rt).round(4).to_csv(f"{OUT}/{N[2]}", index=False); print(pd.DataFrame(rr).round(3).to_string()); print(pd.DataFrame(rt).round(2).to_string())
W = df[CS].ge(.1); n = W.sum(axis=1); core = n == 7; print("which cases wet the cells, by count"); 
gr = W.groupby(list(CS)).size().mul(K).sort_values(ascending=False); gr = gr[gr > .02].reset_index(name="km2"); gr.to_csv(f"{OUT}/{N[4]}", index=False); print(gr.round(3).to_string())
cd = pd.DataFrame([dict(case=c, core_mean=df.loc[core, c].mean(), core_median=df.loc[core, c].median(), outside_core_mean=df.loc[(~core) & (df[c] >= .1), c].mean(), share_wet_outside=((~core) & (df[c] >= .1)).sum() * K) for c in CS]); cd.round(4).to_csv(f"{OUT}/{N[3]}", index=False); print(cd.round(2))
# along-river width of core / union by 2 km
df["b"] = (df.s // 2) * 2; z = pd.DataFrame(dict(core=df[core].groupby("b").size() * K / 2 * 1e3, union=df[n > 0].groupby("b").size() * K / 2 * 1e3)).fillna(0); z["extra"] = z.union - z.core; print(z.sort_values("extra", ascending=False).head(8).round(0))
