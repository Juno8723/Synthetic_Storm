"""Share of observed USGS annual peaks above each HMS peak (counts only, no fitted frequency curve). argv[1] = folder."""
import os, sys, pandas as pd
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]; import settings_03150202_cahaba as C
OUT = sys.argv[1]; p = OUT + "/observed_exceedance.csv"
if os.path.exists(p): raise SystemExit("exists")
gs = pd.read_csv(C.SETUP + "/gauges_snapped.csv", dtype={"gage_id": str}); H = pd.read_csv(OUT + "/hms_metrics.csv"); rows = []
for g in gs.itertuples():
    t = pd.read_csv(f"data/raw/usgs_ratings/{g.gage_id}_peaks.rdb", sep="\t", comment="#", dtype=str).iloc[1:]; t = t[t.peak_va.notna()]
    cd = t.peak_cd.fillna("").str.split(","); k = ~cd.apply(lambda z: any(x.strip() in ("7", "3", "4", "8", "O") for x in z)); q = t[k].peak_va.astype(float) * .0283168
    for c in C.CASES:
        h = H[(H.gauge == g.name) & (H.case == c)].peak.iloc[0]; rows.append(dict(gauge=g.name, case=c, n=len(q), hms_peak=h, n_above=int((q > h).sum()), share=(q > h).mean(), obs_max=q.max()))
R = pd.DataFrame(rows); R.round(4).to_csv(p, index=False); print(R.pivot(index="case", columns="gauge", values="n_above")[list(gs.name)]); print(R.drop_duplicates("gauge")[["gauge", "n", "obs_max"]]); print(R.pivot(index="case", columns="gauge", values="share")[list(gs.name)].round(3))
