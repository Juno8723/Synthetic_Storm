"""Fig 7: which storm factor changes the flood most in each main-stem reach (D1-D6)?

Uses the five 24-hr cases only (the duration cases are provisional: their HMS
water balance is unexplained). Reads area_by_reach_all_cases.csv and
wse_profile.csv made by compare_triton_gauge_inflow_mainstem_cases.py.
  (a) range (max - min) of flooded area (depth >= 0.1 m) over the 3 cases of a factor, % of the RP100_all area
  (b) range of the maximum water level over the 3 cases, at each centreline point (10 m):
      bar = median of the reach, line = 10th-90th percentile
Writes fig7_reach_effects.{png,pdf} and reach_effects.csv to --out (refuses to overwrite).
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

RES = "docs/archive/2026-11_triton_first_runs/triton_outputs"
DOM = "docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv"
FACT = {"Return period (10, 100, 500 yr)": (["RP010_all", "RP100_all", "RP500_all"], "#2a78d6"),
        "Temporal pattern (Q1, All Cases, Q4)": (["RP100_Q1", "RP100_all", "RP100_Q4"], "#eb6834")}
NAMES = ["Mtn Brook –\nCahaba Hts", "Cahaba Hts –\nActon", "Acton –\nHelena", "Helena –\n72 km", "72 –\n106 km",
         "106 km –\nCentreville"]
INK2, GRID = "#52514e", "#e1e0d9"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", default=os.path.join(RES, "comparison_7cases"))
    ap.add_argument("--out", default=os.path.join(RES, "reach_effects_24hr"))
    a = ap.parse_args()
    paths = {e: os.path.join(a.out, f"fig7_reach_effects.{e}") for e in ("png", "pdf")}
    tab = os.path.join(a.out, "reach_effects.csv")
    for p in [*paths.values(), tab]:
        if os.path.exists(p):
            raise SystemExit(f"{p} exists; not overwriting")
    os.makedirs(a.out, exist_ok=True)

    dom = pd.read_csv(DOM).set_index("domain")
    A = pd.read_csv(os.path.join(a.src, "area_by_reach_all_cases.csv")).pivot(
        index="domain", columns="case", values="area_depth_ge_0.1m_km2").loc[dom.index]
    w = pd.read_csv(os.path.join(a.src, "wse_profile.csv"))
    rows = []
    for i, (D, d) in enumerate(dom.iterrows()):
        m = (w.s_km >= d.s_from_km) & ((w.s_km < d.s_to_km) | ((i == len(dom) - 1) & (w.s_km <= d.s_to_km)))
        for f, (cs, _) in FACT.items():
            v = w.loc[m, [f"wse_{c}" for c in cs]].dropna()
            rg = v.max(axis=1) - v.min(axis=1)
            rows.append({"domain": D, "factor": f, "area_range_km2": A.loc[D, cs].max() - A.loc[D, cs].min(),
                         "area_range_pct_of_RP100": (A.loc[D, cs].max() - A.loc[D, cs].min()) / A.loc[D, "RP100_all"] * 100,
                         "wse_range_median_m": rg.median(), "wse_range_p10_m": rg.quantile(.1),
                         "wse_range_p90_m": rg.quantile(.9), "n_points": len(rg), "n_points_dropped": int(m.sum() - len(rg)),
                         "area_100to500_pct": ((A.loc[D, "RP500_all"] / A.loc[D, "RP100_all"] - 1) * 100
                                               if f.startswith("Return") else np.nan)})
    T = pd.DataFrame(rows)

    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#c3c2b7", "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                         "legend.frameon": False})
    fig, ax = plt.subplots(2, 1, figsize=(9.5, 7.6), sharex=True)
    x = np.arange(len(dom))
    for k, (col, fmt) in enumerate([("area_range_pct_of_RP100", "{:.0f}%"), ("wse_range_median_m", "{:.2f}")]):
        for j, (f, (_, color)) in enumerate(FACT.items()):
            t = T[T.factor == f].set_index("domain").loc[dom.index]
            xx = x + (j - 0.5) * 0.36
            ax[k].bar(xx, t[col], width=0.33, color=color, label=f)
            top = t[col]
            if k == 1:
                ax[k].vlines(xx, t.wse_range_p10_m, t.wse_range_p90_m, color="#0b0b0b", lw=1.2)
                top = t.wse_range_p90_m
            for xi, yi, v in zip(xx, top, t[col]):
                s = f"{v:.1f}%" if k == 0 and v < 10 else fmt.format(v)
                ax[k].annotate(s, (xi, yi), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9,
                               color=INK2)
        ax[k].grid(axis="y", color=GRID, lw=0.5)
        ax[k].set_axisbelow(True)
        ax[k].margins(y=0.14)
    ax[0].set_ylabel("range of flooded area\n[% of 100-yr baseline]")
    ax[1].set_ylabel("range of maximum\nwater level [m]")
    ax[0].set_title("(a) Flooded area (depth ≥ 0.1 m)", loc="left", fontweight="bold", fontsize=11)
    ax[1].set_title("(b) Maximum water level (bar: reach median, line: 10th–90th percentile)", loc="left",
                    fontweight="bold", fontsize=11)
    ax[0].legend(loc="upper left", fontsize=9)
    ax[1].set_xticks(x, [f"{D}\n{n}" for D, n in zip(dom.index, NAMES)], fontsize=9)
    ax[1].set_xlabel("main-stem reach, upstream → downstream")
    fig.suptitle("Effect of storm factors by Cahaba main-stem reach (24-hr storms)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(paths["png"], dpi=300, facecolor="white")
    fig.savefig(paths["pdf"], facecolor="white")
    T.round(3).to_csv(tab, index=False)
    print(T.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
