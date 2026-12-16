"""Does the first-ranked Cahaba storm depend on the constant loss rate? (response kept, loss varied).
argv[1] = output folder."""
import os, sys
import numpy as np, pandas as pd
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("01_download", "02_atlas14_storms", "03_hms_input", "04_triton_input", "05_triton_postprocess", "06_analysis")]
import fit_hms_response as S
OUT = sys.argv[1]; pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
for n in ("loss_sensitivity.csv",):
    if os.path.exists(f"{OUT}/{n}"): raise SystemExit(n + " exists")
L = pd.read_csv("data/01_atlas14_storms/hyetographs/atlas14_controlled_storm_hyetographs_main_noaa_native_long.csv", dtype={"huc8_id": str}, low_memory=False); L = L[L.huc8_id == "03150202"]
RN = {}
for k, d in L.groupby(["return_period_year", "duration_hour", "temporal_case_final"]):
    d = d.sort_values("time_hour"); RN[k] = np.diff(np.interp(np.arange(0, k[1] + 1), d.time_hour, np.maximum.accumulate(d.cumulative_rainfall) * 25.4))
rows = []
for g in S.G:
    (ia, f0), u, _ = S.best((g, S.cs))
    for f in (0, 1, 2, 2.5, 3, 3.5, f0, 4.5, 5):
        for rp in (5, 10, 50, 100, 200, 500):
            e = [(D, p, (S.X(S.exc(r, ia, f), 220) @ u).max() * S.A[g] / 3.6) for (R, D, p), r in RN.items() if R == rp]; e.sort(key=lambda z: -z[2])
            b96 = max(z[2] for z in e if z[0] == 96); b24 = max(z[2] for z in e if z[0] == 24)
            rows.append(dict(gauge=g, loss=round(f, 2), rp=rp, dur=e[0][0], pat=e[0][1].split("_")[0], lead_pct=(e[0][2] / e[1][2] - 1) * 100, best96_over_best24=b96 / b24))
W = pd.DataFrame(rows); W.round(3).to_csv(OUT + "/loss_sensitivity.csv", index=False); W["s"] = W.dur.astype(str) + "h " + W.pat
for g in ("MtnBrook", "Centreville"): print(g); print(W[W.gauge == g].pivot(index="loss", columns="rp", values="s")); print(W[W.gauge == g].pivot(index="loss", columns="rp", values="lead_pct").round(1))
print("loss within identified +-0.4: winners"); print(W[(W.loss >= 3.5) & (W.loss <= 4.5)].groupby(["rp", "s"]).size().unstack(fill_value=0))
