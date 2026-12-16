"""Full analysis, part 3: recompute TRITON results of all 7 cases from raw MH grids and section series.
Cell -> reach rule as export_triton_gauge_inflow_mainstem_maps.py. argv[1] = output folder; refuses to overwrite."""
import os, sys, glob
import numpy as np, pandas as pd
from multiprocessing import Pool
from scipy.spatial import cKDTree
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../scripts', d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis", "../docs/archive/2026-11_triton_first_runs/scripts")]
import compare_triton_gauge_inflow_mainstem_cases as C
from export_triton_gauge_inflow_mainstem_maps import read_asc, INP, SETUP, RES
OUT = sys.argv[1]; CS = list(C.CASES); DOM = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv"); CL = pd.read_csv(SETUP + "/centerline.csv")
GS = pd.read_csv(SETUP + "/gauges_snapped.csv", dtype={"gage_id": str}).set_index("name"); SEC = pd.read_csv(INP + "/sections.csv")
TH = (.05, .1, .3, .5, 1.0, 2.0)
def run(c): return C.CASES[c][2] if len(C.CASES[c]) > 2 else c
def odir(c, D): 
    g = glob.glob(f"{RES}/{c}/build/output/cahaba_ms_{D}_{c}*"); assert len(g) == 1, (c, D, g); return g[0]
def job(k):
    r = DOM.iloc[k]; D = r.domain; z, hd = read_asc(f"{INP}/input/cahaba_ms_{D}/cahaba_ms_{D}.dem", True)
    top = hd["yllcorner"] + z.shape[0] * 10; tree = cKDTree(CL[["x", "y"]].to_numpy()); s_cl = CL.s_km.to_numpy(); cells, edge, rows = {}, [], []
    H = {}
    for c in CS:
        m = sorted(glob.glob(odir(c, D) + "/asc/MH_*_00.out")); H[c], _ = read_asc(m[-1], False)
        if len(m) > 1:
            p, _ = read_asc(m[-2], False); rows.append(dict(domain=D, case=c, test="max depth still rising in last 24 h (cells, max m)", v1=int((H[c] - p > .01).sum()), v2=float((H[c] - p).max())))
    any_ = np.max([H[c] for c in CS], 0) >= .05; ii, jj = np.nonzero(any_)
    x = hd["xllcorner"] + (jj + .5) * 10; y = top - (ii + .5) * 10; dist, near = tree.query(np.column_stack([x, y])); s = s_cl[near]
    own = (s >= r.s_from_km) & ((s < r.s_to_km) | ((k == len(DOM) - 1) & np.isclose(s, r.s_to_km)))
    e = (ii == 0) | (jj == 0) | (ii == z.shape[0] - 1) | (jj == z.shape[1] - 1)
    for c in CS:
        h = H[c][ii, jj]; q = e & (h > .05); q2 = q & own; edge.append(dict(domain=D, case=c, wet_edge=int(q.sum()), wet_edge_in_mapped_reach=int(q2.sum()), s_min_of_edge=float(s[q].min()) if q.any() else np.nan))
    df = pd.DataFrame(dict(s=s[own], near=near[own], z=z[ii, jj][own], **{c: H[c][ii, jj][own] for c in CS})); df["domain"] = D
    # balance + sections
    tb, sc = [], []
    hyg = {c: np.loadtxt(f"{INP}/input/cahaba_ms_{D}/cahaba_ms_{D}_{c}.hyg", delimiter=",", comments="%") for c in CS}
    for c in CS:
        h = hyg[c]; t = np.arange(0, 96.01, 1.); tot = np.array([np.interp(t, h[:, 0], h[:, j]) for j in range(1, h.shape[1])]); S = tot.sum(0)
        tb.append(dict(domain=D, case=c, in96_Mm3=np.trapezoid(S, t) * .0036, main_in_peak=h[:, 1].max(), sum_in_peak=S.max()))
        d = odir(c, D) + "/series/"; hs = pd.read_csv(d + "H_at_Xsec.txt"); tt = hs.iloc[:, 0].to_numpy() / 3600
        flow = os.path.exists(d + "QX_at_Xsec.txt")
        if flow: qx, qy = pd.read_csv(d + "QX_at_Xsec.txt"), pd.read_csv(d + "QY_at_Xsec.txt")
        for q in SEC[SEC.domain == D].itertuples():
            cols = list(range(q.obs_first, q.obs_last + 1)); hh = hs.iloc[:, cols].max(axis=1).to_numpy(); k0 = int(hh.argmax()); o = dict(domain=D, section=q.section, s_km=q.s_km, case=c, hmax_m=hh[k0], t_hmax=tt[k0],
                 hmax_at_end=bool(k0 >= len(hh) - 2), t_arr10=float(tt[np.argmax(hh >= .1 * hh.max())]), hours_within_5cm=float(((hh >= hh[k0] - .05).sum()) * (tt[1] - tt[0])))
            if flow:
                f = (-qy if q.orientation.startswith("row") else qx).iloc[:, cols].sum(axis=1).to_numpy() * 10 * q.flow_sign_hint; kk = int(f.argmax())
                edgeq = np.abs((qy if q.orientation.startswith("row") else qx).iloc[kk, [cols[0], cols[-1]]].to_numpy() * 10)
                o.update(qmax=f[kk], t_qmax=tt[kk], out96_Mm3=np.trapezoid(f, tt) * .0036, edge_q=float(edgeq.max()))
            sc.append(o)
    return df, pd.DataFrame(edge), pd.DataFrame(rows), pd.DataFrame(tb), pd.DataFrame(sc)
if __name__ == "__main__":
    names = ["triton_reach_metrics.csv", "triton_edges.csv", "triton_stillrising.csv", "triton_inputs.csv", "triton_sections.csv", "triton_profile.csv"]
    P = [n for n in names if os.path.exists(f"{OUT}/{n}")]
    if P: raise SystemExit(f"{P} exist")
    with Pool(6) as p: X = p.map(job, range(len(DOM)))
    df = pd.concat([x[0] for x in X]); df.to_pickle(OUT + "/triton_cells.pkl")
    for j, n in ((1, names[1]), (2, names[2]), (3, names[3]), (4, names[4])): pd.concat([x[j] for x in X]).round(4).to_csv(f"{OUT}/{n}", index=False)
    rows = []
    for D in list(DOM.domain) + ["all"]:
        g = df if D == "all" else df[df.domain == D]
        for c in CS:
            h = g[c].to_numpy(); o = dict(domain=D, case=c, **{f"area_{t}": (h >= t).sum() * 1e-4 for t in TH}); w = h[h >= .1]
            o.update(vol_Mm3=w.sum() * 1e-4, mean_depth=w.mean(), p50=np.median(w), p95=np.percentile(w, 95), p99=np.percentile(w, 99), max_depth=w.max()); rows.append(o)
    M = pd.DataFrame(rows); M.round(5).to_csv(f"{OUT}/{names[0]}", index=False)
    old = pd.read_csv(RES + "/comparison_7cases/area_by_reach_all_cases.csv"); m = M.merge(old, on=["domain", "case"]); print("area vs earlier CSV max abs diff km2:", (m["area_0.1"] - m["area_depth_ge_0.1m_km2"]).abs().max(), len(m))
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 300)
    for v in ("area_0.1", "area_0.5", "vol_Mm3", "mean_depth", "p99", "max_depth"): print(v); print(M.pivot(index="domain", columns="case", values=v)[CS].round(3))
    print(pd.read_csv(f"{OUT}/triton_edges.csv").query("wet_edge>0")); print(pd.read_csv(f"{OUT}/triton_stillrising.csv").pivot(index="domain", columns="case", values=["v1", "v2"]).round(3))
    S = pd.read_csv(f"{OUT}/triton_sections.csv"); S = S[S.section != "inflow_check"]
    for v in ("qmax", "t_qmax", "t_hmax", "hmax_m", "hours_within_5cm", "edge_q", "hmax_at_end"): print(v); print(S.pivot(index=["s_km", "domain", "section"], columns="case", values=v)[[c for c in CS]].round(2))
    T = pd.read_csv(f"{OUT}/triton_inputs.csv"); print(T.pivot(index="domain", columns="case", values="sum_in_peak")[CS].round(0)); print(T.pivot(index="domain", columns="case", values="in96_Mm3")[CS].round(1))
    last = S.sort_values("s_km").groupby(["domain", "case"]).tail(1).merge(T, on=["domain", "case"]); last["out_in"] = last.out96_Mm3 / last.in96_Mm3; print(last.pivot(index="domain", columns="case", values="out_in").round(3))
