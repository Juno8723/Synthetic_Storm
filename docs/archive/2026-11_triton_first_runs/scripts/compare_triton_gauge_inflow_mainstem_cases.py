"""Compare the Cahaba main-stem TRITON cases and make the comparison figures.

Cases (one factor changed from the baseline RP100_all = 100-yr, 24-hr, NOAA All Cases p50):
  return period    RP010_all, RP100_all, RP500_all
  temporal pattern RP100_Q1 (first-quartile peak), RP100_all, RP100_Q4 (fourth-quartile peak)
  storm duration   RP100_D6h, RP100_all (24-hr), RP100_D96h   (HMS confirmed by the HMS team 2026-11-20)
A case without TRITON maps yet is kept in the HMS parts (rain, HMS discharge) and
left out of the TRITON parts (marked "TRITON pending" in fig 4).

Inputs (all made earlier by the gauge_inflow_mainstem scripts)
  rain:   data/02_hms_inputs/03150202_Cahaba/{comparison_24hr,duration}/*.csv
  HMS:    data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/<case>/
  TRITON: triton_outputs/.../gauge_inflow_mainstem/<case>/
            maps/cahaba_ms_<case>_{max_depth,max_wse}.tif   (export_triton_gauge_inflow_mainstem_maps.py)
            review/rating_check.csv                         (check_triton_gauge_inflow_mainstem_ratings.py)
            review/flow_check.csv                           (analyze_triton_gauge_inflow_mainstem.py, huv runs only)
            build/output/cahaba_ms_<D>_<run>/series/H_at_Xsec.txt
  setup:  gauge_inflow_mainstem/setup/{centerline,gauges_snapped,reaches}.csv, hpc_inputs/input/*/ *.dem

Rating check: a USGS rating level is used only when the HMS peak is inside the
rating table. Above the table the level is unknown and the gauge is left out.

Writes (default) triton_outputs/.../gauge_inflow_mainstem/comparison/
  case_summary.csv, gauge_summary.csv, area_by_reach_all_cases.csv, wse_profile.csv
  fig1_storms_hydrographs, fig2_flood_extent_maps, fig3_wse_change_profile,
  fig4_factor_effects, fig5_gauge_timing, fig6_validation   (.png 300 dpi and .pdf)

Usage: python scripts/06_analysis/compare_triton_gauge_inflow_mainstem_cases.py [--out DIR]
"""
import argparse
import glob
import os

import matplotlib
import numpy as np
import pandas as pd
import rasterio

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LightSource  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

MS = "docs/archive/2026-11_triton_first_runs/triton_inputs"
INP = os.path.join(MS, "hpc_inputs")
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
RES = "docs/archive/2026-11_triton_first_runs/triton_outputs"
RAIN = "data/02_hms_inputs/03150202_Cahaba/{f}.csv"
R24 = "comparison_24hr/03150202_Cahaba_"
RDU = "duration/03150202_Cahaba_"
AREA_KM2 = 2660.0          # USGS drainage area at Centreville (02424000), for runoff depth
HMS = "data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/{case}/USGS_{g}_simulated_streamflow.csv"
DOMS = ["D1", "D2", "D3", "D4", "D5", "D6"]
CELL = 10.0
EXT_DEPTH = 0.1

# case: label, rain file, run name on the HPC, colour, line style
CASES = {
    "RP010_all": ("10-yr", R24 + "RP010_D24h_all_cases_p50", "RP010_all_huv", "#86b6ef", (0, (4, 2))),
    "RP100_all": ("100-yr (baseline)", R24 + "RP100_D24h_all_cases_p50", "RP100_all", "#2a78d6", "-"),
    "RP500_all": ("500-yr", R24 + "RP500_D24h_all_cases_p50", "RP500_all_huv", "#104281", "-"),
    "RP100_Q1": ("100-yr, Q1 (early peak)", R24 + "RP100_D24h_first_quartile_peak_p50", "RP100_Q1_huv", "#eb6834",
                 "-"),
    "RP100_Q4": ("100-yr, Q4 (late peak)", R24 + "RP100_D24h_fourth_quartile_peak_p50", "RP100_Q4_huv", "#1baf7a",
                 (0, (4, 2))),
    "RP100_D6h": ("100-yr, 6-hr (provisional)", RDU + "RP100_D6h_all_cases_p50", "RP100_D6h_huv", "#e87ba4", "-"),
    "RP100_D96h": ("100-yr, 96-hr (provisional)", RDU + "RP100_D96h_all_cases_p50", "RP100_D96h_huv", "#6250d6", (0, (4, 2))),
}
GROUPS = {"Return period (24-hr, All Cases p50)": ["RP010_all", "RP100_all", "RP500_all"],
          "Temporal pattern (100-yr, 24-hr)": ["RP100_Q1", "RP100_all", "RP100_Q4"],
          "Storm duration (100-yr, All Cases p50)": ["RP100_D6h", "RP100_all", "RP100_D96h"]}
THROUGH = ["CahabaHts", "Hoover", "Acton", "Helena", "Centreville"]      # gauges inside a map reach
ZOOMS = {"A  below Helena (s = 56-64 km)": (506000, 3678600, 5000),     # centre x, y, width [m]
         "B  Centreville": (488300, 3647300, 5000)}

INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "axes.edgecolor": "#c3c2b7",
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.titlesize": 11,
                     "axes.titleweight": "bold", "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "savefig.facecolor": "white", "figure.facecolor": "white"})


def lab(c):
    return CASES[c][0]


def style(c):
    return dict(color=CASES[c][3], ls=CASES[c][4], lw=1.8)


def read_asc(path, header=True):
    hdr = {}
    if header:
        with open(path) as f:
            for _ in range(6):
                k, v = f.readline().split()
                hdr[k.lower()] = float(v)
    z = pd.read_csv(path, sep=r"\s+", header=None, skiprows=6 if header else 0, dtype=np.float32).to_numpy()
    return z, hdr


def have_triton():
    return [c for c in CASES if os.path.exists(os.path.join(RES, c, "maps", f"cahaba_ms_{c}_max_depth.tif"))]


def save(fig, out, name):
    for ext in ("png", "pdf"):
        p = os.path.join(out, f"{name}.{ext}")
        if os.path.exists(p):
            raise SystemExit(f"{p} exists; not overwriting")
        fig.savefig(p, dpi=300 if ext == "png" else None, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def gauge_series(gs, dom):
    """depth (rise above the DEM surface) at each gauge, from the domain where the gauge is 'through'"""
    out = {}
    for c in have_triton():
        run = CASES[c][2]
        for D in DOMS:
            z, hdr = read_asc(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.dem"))
            top = hdr["yllcorner"] + z.shape[0] * CELL
            obs = np.loadtxt(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.obs"), delimiter=",",
                             comments="%")
            ser = pd.read_csv(os.path.join(RES, c, "build", "output", f"cahaba_ms_{D}_{run}", "series",
                                           "H_at_Xsec.txt"))
            for g in gs.itertuples():
                if g.name not in THROUGH or np.isclose(dom.loc[D, "s_from_km"], g.s_km):
                    continue
                hit = np.nonzero((np.abs(obs[:, 0] - g.x_snap) < 1) & (np.abs(obs[:, 1] - g.y_snap) < 1))[0]
                if not len(hit):
                    continue
                i = int((top - g.y_snap) // CELL)
                j = int((g.x_snap - hdr["xllcorner"]) // CELL)
                out[(c, g.name)] = (ser.iloc[:, 0].to_numpy() / 3600, ser.iloc[:, hit[0] + 1].to_numpy(),
                                    float(z[i, j]))
    return out


def dem_mosaic(tr, shape):
    """DEM on the map grid (domain walls and nodata left out), for the hillshade"""
    dem = np.full(shape, np.nan, np.float32)
    for D in DOMS:
        z, hdr = read_asc(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.dem"))
        z[(z >= np.nanmax(z) - 1) | (z < -1000)] = np.nan
        top = hdr["yllcorner"] + z.shape[0] * CELL
        r0 = int(round((tr.f - top) / CELL))
        c0 = int(round((hdr["xllcorner"] - tr.c) / CELL))
        sub = dem[r0:r0 + z.shape[0], c0:c0 + z.shape[1]]
        np.copyto(sub, z, where=np.isnan(sub))
    return dem


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(RES, "comparison"))
    a = ap.parse_args()
    out = a.out
    os.makedirs(out, exist_ok=True)

    cl = pd.read_csv(os.path.join(SETUP, "centerline.csv"))
    gs = pd.read_csv(os.path.join(SETUP, "gauges_snapped.csv"), dtype={"gage_id": str})
    dom = pd.read_csv(os.path.join(SETUP, "reaches.csv")).set_index("reach")
    gid = dict(zip(gs.name, gs.gage_id))
    s_g = dict(zip(gs.name, gs.s_km))

    # ---------------- data ----------------
    rain = {c: pd.read_csv(RAIN.format(f=CASES[c][1])) for c in CASES}
    # column 2 is the flow in both HMS formats (24-hr: Simulated_Streamflow, duration: streamflow)
    hms = {(c, g): pd.read_csv(HMS.format(case=c, g=gid[g])).iloc[:, 1].to_numpy(float)
           for c in CASES for g in gs.name}
    TR = have_triton()
    print("TRITON results:", TR, "| HMS only:", [c for c in CASES if c not in TR])
    depth, wse = {}, {}
    for c in TR:
        with rasterio.open(os.path.join(RES, c, "maps", f"cahaba_ms_{c}_max_depth.tif")) as f:
            depth[c] = np.where(f.read(1) > 0, f.read(1), 0.0)
            tr, shape = f.transform, f.shape
        with rasterio.open(os.path.join(RES, c, "maps", f"cahaba_ms_{c}_max_wse.tif")) as f:
            w = f.read(1)
            wse[c] = np.where(w > -9000, w, np.nan)
    rc = pd.concat([pd.read_csv(os.path.join(RES, c, "review", "rating_check.csv")).assign(case=c) for c in TR])
    rc = rc[(rc.role == "through") & rc.gauge.isin(THROUGH)].copy()
    # rating level only inside the rating table (older files clipped it at the top)
    rc.loc[rc.hms_peak_within == "beyond rating", ["rating_wse_at_hms_peak_m", "dWSE_triton_minus_rating_m"]] = np.nan
    fc = []
    for c in TR:
        p = os.path.join(RES, c, "review", "flow_check.csv")
        if os.path.exists(p):
            fc.append(pd.read_csv(p).assign(case=c))
    fc = pd.concat(fc)
    fc = fc[fc.section.isin(THROUGH)]
    ser = gauge_series(gs, dom)

    # max WSE along the main stem (centreline cell of the mosaic), Mountain Brook -> Centreville only
    cl = cl[(cl.s_km >= 0) & (cl.s_km <= dom.s_to_km.max())].reset_index(drop=True)
    rr =((tr.f - cl.y.to_numpy()) // CELL).astype(int)
    cc = ((cl.x.to_numpy() - tr.c) // CELL).astype(int)
    prof = pd.DataFrame({"s_km": cl.s_km})
    for c in TR:
        prof[f"wse_{c}"] = wse[c][rr, cc]
    for c in TR:
        if c != "RP100_all":
            d = prof[f"wse_{c}"] - prof["wse_RP100_all"]
            prof[f"dwse_{c}"] = d
            prof[f"dwse_{c}_1km_median"] = d.rolling(101, center=True, min_periods=20).median()  # 10 m spacing
    prof.round(3).to_csv(os.path.join(out, "wse_profile.csv"), index=False)

    # ---------------- tables ----------------
    area = pd.concat([pd.read_csv(os.path.join(RES, c, "maps", f"cahaba_ms_{c}_area_by_reach.csv")).assign(case=c)
                      for c in TR])
    area.to_csv(os.path.join(out, "area_by_reach_all_cases.csv"), index=False)
    rows = []
    for c in CASES:
        r = rain[c]
        q = hms[(c, "Centreville")]
        hms_row = {
            "case": c, "label": lab(c),
            "rain_duration_h": float(r.time_hour.iloc[-1]),
            "rain_mm": round(r.cumulative_rainfall_mm.iloc[-1], 1),
            "max_1h_rain_mm": round(r.incremental_rainfall_mm.max(), 1),
            "rain_peak_hour": float(r.time_hour[r.incremental_rainfall_mm.idxmax()]),
            "hms_centreville_peak_m3s": round(q.max(), 0), "hms_centreville_peak_h": int(np.argmax(q) + 1),
            # same 168-h window for every case (24-hr series end at 168 h)
            "hms_centreville_runoff_mm_168h": round(q[:168].sum() * 3600 / (AREA_KM2 * 1e6) * 1000, 1),
            "triton_done": c in TR,
        }
        if c not in TR:
            rows.append(hms_row)
            continue
        t, h, _ = ser[(c, "Centreville")]
        wet = depth[c] >= EXT_DEPTH
        f_ = fc[(fc.case == c) & (fc.section == "Centreville")]
        rows.append({**hms_row,
            "triton_centreville_peak_m3s": round(f_.peak_triton_m3s.iloc[0], 0) if len(f_) else np.nan,
            "triton_centreville_depth_peak_h": round(t[np.argmax(h)], 1),
            "triton_centreville_max_depth_m": round(h.max(), 2),
            f"flooded_area_km2_depth_ge_{EXT_DEPTH}m": round(wet.sum() * CELL * CELL / 1e6, 2),
            "median_max_depth_m": round(float(np.median(depth[c][wet])), 2),
            "median_dWSE_vs_baseline_m": (round(float(np.nanmedian(prof[f"dwse_{c}"])), 3)
                                          if c != "RP100_all" else 0.0),
            "mean_abs_dWSE_triton_minus_rating_m": round(rc[rc.case == c].dWSE_triton_minus_rating_m.abs().mean(), 2),
            "n_gauges_rating_used": int(rc[rc.case == c].dWSE_triton_minus_rating_m.notna().sum()),
        })
    summ = pd.DataFrame(rows)
    summ["runoff_ratio_168h"] = (summ.hms_centreville_runoff_mm_168h / summ.rain_mm).round(2)
    b = summ.set_index("case").loc["RP100_all"]
    for k in ["hms_centreville_peak_m3s", f"flooded_area_km2_depth_ge_{EXT_DEPTH}m"]:
        summ[k + "_pct_vs_baseline"] = ((summ[k] / b[k] - 1) * 100).round(1)
    summ.to_csv(os.path.join(out, "case_summary.csv"), index=False)
    print(summ.T.to_string())
    gsum = rc[["case", "gauge", "hms_peak_q_m3s", "hms_peak_within", "rating_wse_at_hms_peak_m", "triton_max_wse_m",
               "dWSE_triton_minus_rating_m", "triton_peak_time_h", "hms_peak_time_h"]]
    gsum.to_csv(os.path.join(out, "gauge_summary.csv"), index=False)

    # ---------------- fig 1: storms and HMS response ----------------
    fig, ax = plt.subplots(2, 3, figsize=(15, 7))
    ax[1, 1].sharey(ax[1, 0])                      # discharge shared; rain not (6-hr peak is 3x the others)
    ax[1, 2].sharey(ax[1, 0])
    for k, (gname, cs) in enumerate(GROUPS.items()):
        dur = "duration" in gname
        xr, xq = (96, 168) if dur else (24, 96)
        for c in cs:
            r = rain[c]
            ax[0, k].step(r.time_hour, r.incremental_rainfall_mm, where="pre", label=lab(c), **style(c))
            q = hms[(c, "Centreville")]
            ax[1, k].plot(np.arange(1, len(q) + 1), q, label=lab(c), **style(c))
            ip = int(np.argmax(q))
            ax[1, k].annotate(f"{q.max():,.0f}", (ip + 1, q.max()), xytext=(4, 4), textcoords="offset points",
                              fontsize=8, color=INK2)
        ax[0, k].set(title=f"({'abc'[k]}) {gname}", ylabel="rainfall [mm/h]" if k == 0 else "", xlabel="hour",
                     xlim=(0, xr))
        ax[1, k].set(title=f"({'def'[k]}) HMS discharge, Centreville (USGS 02424000)", xlabel="hour",
                     ylabel="discharge [m³/s]" if k == 0 else "", xlim=(0, xq))
        ax[0, k].legend(loc="upper right", fontsize=8)
        ax[0, k].set_xticks(range(0, xr + 1, 24 if dur else 6))
        ax[1, k].set_xticks(range(0, xq + 1, 24 if dur else 12))
    fig.suptitle("Design storms (NOAA Atlas 14, uniform over HUC8 03150202) and HMS response", fontweight="bold")
    fig.tight_layout()
    save(fig, out, "fig1_storms_hydrographs")

    # ---------------- fig 2: extent maps ----------------
    dem = dem_mosaic(tr, shape)
    ls = LightSource(azdeg=315, altdeg=45)
    order = ["RP500_all", "RP100_all", "RP010_all"]                       # largest first, drawn under
    fig = plt.figure(figsize=(14, 7.5))
    gsp = fig.add_gridspec(1, 3, width_ratios=[1.05, 1, 1])
    axo = fig.add_subplot(gsp[0])
    step = 6
    dd = dem[::step, ::step]
    hs = ls.hillshade(np.nan_to_num(dd, nan=np.nanmean(dd)), vert_exag=3, dx=CELL * step, dy=CELL * step)
    ext = (tr.c, tr.c + shape[1] * CELL, tr.f - shape[0] * CELL, tr.f)
    axo.imshow(np.where(np.isnan(dd), np.nan, hs), cmap="gray", vmin=0, vmax=1, extent=ext, alpha=0.55,
               interpolation="nearest")
    for c in order:
        m = (depth[c][::step // 2, ::step // 2] >= EXT_DEPTH)
        axo.imshow(np.where(m, 1.0, np.nan), cmap=matplotlib.colors.ListedColormap([CASES[c][3]]), extent=ext,
                   interpolation="nearest")
    for g in gs.itertuples():
        axo.plot(g.x_snap, g.y_snap, "o", ms=5, mfc="white", mec=INK, mew=1)
        left = g.name in ("Acton",)
        axo.annotate(g.name, (g.x_snap, g.y_snap), xytext=(-6 if left else 6, 0), textcoords="offset points",
                     fontsize=8, color=INK, va="center", ha="right" if left else "left")
    for zn, (x0, y0, w) in ZOOMS.items():
        axo.add_patch(Rectangle((x0 - w / 2, y0 - w / 2), w, w, fill=False, ec=INK, lw=1.2))
        axo.annotate(zn[0], (x0 + w / 2, y0 + w / 2), xytext=(3, 3), textcoords="offset points", fontweight="bold")
    xs, ys = np.nonzero(np.isfinite(dem[::step, ::step]))
    axo.set(xlim=(cl.x.min() - 6000, cl.x.max() + 6000), ylim=(cl.y.min() - 4000, cl.y.max() + 4000),
            title="Main stem, Mountain Brook → Centreville (124 km)", aspect="equal")
    axo.set_xticks([])
    axo.set_yticks([])
    axo.grid(False)
    axo.plot([cl.x.min() - 4000, cl.x.min() + 6000], [cl.y.min() - 2500] * 2, color=INK, lw=2)
    axo.text(cl.x.min() + 1000, cl.y.min() - 2200, "10 km", ha="center", fontsize=8)
    for k, (zn, (x0, y0, w)) in enumerate(ZOOMS.items()):
        ax = fig.add_subplot(gsp[k + 1])
        r0, r1 = int((tr.f - (y0 + w / 2)) / CELL), int((tr.f - (y0 - w / 2)) / CELL)
        c0, c1 = int((x0 - w / 2 - tr.c) / CELL), int((x0 + w / 2 - tr.c) / CELL)
        zz = dem[r0:r1, c0:c1]
        e2 = (x0 - w / 2, x0 + w / 2, y0 - w / 2, y0 + w / 2)
        ax.imshow(ls.hillshade(np.nan_to_num(zz, nan=np.nanmean(zz)), vert_exag=3, dx=CELL, dy=CELL), cmap="gray",
                  vmin=0, vmax=1, extent=e2, alpha=0.6, interpolation="nearest")
        for c in order:
            m = depth[c][r0:r1, c0:c1] >= EXT_DEPTH
            ax.imshow(np.where(m, 1.0, np.nan), cmap=matplotlib.colors.ListedColormap([CASES[c][3]]), extent=e2,
                      interpolation="nearest", alpha=0.9)
        for g in gs.itertuples():
            if e2[0] < g.x_snap < e2[1] and e2[2] < g.y_snap < e2[3]:
                ax.plot(g.x_snap, g.y_snap, "o", ms=6, mfc="white", mec=INK, mew=1)
                ax.annotate(f"USGS {g.gage_id}\n(Centreville gauge)", (g.x_snap, g.y_snap), xytext=(8, 4),
                            textcoords="offset points", fontsize=8, va="bottom")
        ax.plot([e2[1] - 1300, e2[1] - 300], [e2[3] - 300] * 2, color=INK, lw=2)
        ax.text(e2[1] - 800, e2[3] - 250, "1 km", ha="center", va="bottom", fontsize=8)
        ax.set(title=zn, aspect="equal", xlim=e2[:2], ylim=e2[2:])
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
    areas = summ.set_index("case")[f"flooded_area_km2_depth_ge_{EXT_DEPTH}m"]
    fig.legend(handles=[Patch(color=CASES[c][3], label=f"{lab(c)}: {areas[c]:.1f} km²") for c in order[::-1]],
               loc="lower center", ncol=3, title=f"TRITON maximum flood extent (depth ≥ {EXT_DEPTH} m), 24-hr storm")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    save(fig, out, "fig2_flood_extent_maps")

    # ---------------- fig 3: WSE change along the main stem ----------------
    G3 = {g: cs for g, cs in GROUPS.items() if any(c in TR for c in cs if c != "RP100_all")}
    fig, ax = plt.subplots(len(G3), 1, figsize=(11, 3.25 * len(G3)), sharex=True, sharey=True, squeeze=False)
    ax = ax[:, 0]
    for k, (gname, cs) in enumerate(G3.items()):
        ax[k].axhline(0, color=CASES["RP100_all"][3], lw=1.2)
        ax[k].text(1, 0.08, "100-yr baseline", color=INK2, fontsize=8)
        for c in cs:
            if c == "RP100_all" or c not in TR:
                continue
            ax[k].plot(prof.s_km, prof[f"dwse_{c}"], color=CASES[c][3], lw=0.4, alpha=0.35)
            ax[k].plot(prof.s_km, prof[f"dwse_{c}_1km_median"], label=f"{lab(c)} − baseline (1-km running median)",
                       **style(c))
        for g in THROUGH + ["MtnBrook"]:
            ax[k].axvline(s_g[g], color=MUTED, lw=0.6, ls=":")
        ax[k].set(title=f"({'abc'[k]}) {gname}", ylabel="Δ max water level [m]")
        ax[k].legend(loc="lower left" if k == 0 else "upper left", fontsize=8)
    for g in THROUGH + ["MtnBrook"]:
        ax[0].text(s_g[g], ax[0].get_ylim()[1], g, rotation=90, va="top", ha="right", fontsize=7, color=INK2)
    ax[-1].set(xlabel="distance along the main stem from Mountain Brook [km]", xlim=(0, prof.s_km.max()))
    fig.suptitle("Change in TRITON maximum water level along the Cahaba main stem, relative to the 100-yr baseline",
                 fontweight="bold")
    fig.tight_layout()
    save(fig, out, "fig3_wse_change_profile")

    # ---------------- fig 4: factor effects ----------------
    S = summ.set_index("case")
    metrics = [(f"flooded_area_km2_depth_ge_{EXT_DEPTH}m", "Flooded area [km²]"),
               ("median_dWSE_vs_baseline_m", "Median Δ max water level\nalong main stem [m]"),
               ("hms_centreville_peak_m3s", "Peak discharge,\nCentreville [m³/s]"),
               ("triton_centreville_depth_peak_h", "Time of peak water level,\nCentreville [h]")]
    fig, ax = plt.subplots(1, 4, figsize=(14, 3.6), sharey=True)
    rows_y = {"Return period\n10 → 500 yr": (2, ["RP010_all", "RP100_all", "RP500_all"]),
              "Temporal pattern\nQ1 → Q4": (1, ["RP100_Q1", "RP100_all", "RP100_Q4"]),
              "Duration\n6 → 96 hr": (0, ["RP100_D6h", "RP100_all", "RP100_D96h"])}
    for k, (m, mt) in enumerate(metrics):
        for rn, (y, cs) in rows_y.items():
            cs = [c for c in cs if pd.notna(S.loc[c, m])]
            if len(cs) < 3:
                ax[k].text(0.5, y, "TRITON pending", transform=ax[k].get_yaxis_transform(), ha="center",
                           va="center", color=MUTED, fontsize=8, style="italic")
                continue
            v = [S.loc[c, m] for c in cs]
            ax[k].plot([min(v), max(v)], [y, y], color="#c3c2b7", lw=4, solid_capstyle="round", zorder=1)
            for c, vv in zip(cs, v):
                ax[k].plot(vv, y, "o", ms=8, color=CASES[c][3], mec="white", mew=1.5, zorder=3)
            ax[k].annotate(f"{max(v) - min(v):,.1f}" if abs(max(v) - min(v)) < 100 else f"{max(v) - min(v):,.0f}",
                           (max(v), y), xytext=(8, 0), textcoords="offset points", va="center", fontsize=8,
                           color=INK2)
        ax[k].set(title=mt, ylim=(-0.6, 2.6))
        ax[k].grid(axis="y", visible=False)
        ax[k].margins(x=0.25)
    ax[0].set_yticks([v[0] for v in rows_y.values()], list(rows_y))
    fig.legend(handles=[Line2D([], [], marker="o", ls="", ms=8, color=CASES[c][3], label=lab(c)) for c in CASES],
               loc="lower center", ncol=7, fontsize=9)
    fig.suptitle("Which storm factor moves the flood? Range of each metric over the one-factor cases "
                 "(number = range)", fontweight="bold")
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    save(fig, out, "fig4_factor_effects")

    # ---------------- fig 5: timing at gauges ----------------
    gg = ["Helena", "Centreville"]
    G5 = {g: cs for g, cs in GROUPS.items() if sum(c in TR for c in cs) == 3}
    fig, ax = plt.subplots(2, len(G5), figsize=(5.5 * len(G5), 6.5), sharex=True, sharey="row")
    for i, g in enumerate(gg):
        for k, (gname, cs) in enumerate(G5.items()):
            for c in cs:
                t, h, _ = ser[(c, g)]
                ax[i, k].plot(t, h, label=lab(c), **style(c))
                ip = int(np.argmax(h))
                ax[i, k].plot(t[ip], h[ip], "o", ms=5, color=CASES[c][3], mec="white")
            ax[i, k].set(title=f"({'abcdef'[len(G5) * i + k]}) {g} (USGS {gid[g]}) - "
                               f"{gname.split(' (')[0].lower()}",
                         ylabel="water level above\nDEM surface [m]" if k == 0 else "", xlim=(0, 96))
            if i == 0:
                ax[i, k].legend(fontsize=8, loc="upper right")
    for k in range(len(G5)):
        ax[1, k].set(xlabel="hour")
        ax[1, k].set_xticks(range(0, 97, 12))
    fig.suptitle("TRITON water level at two USGS gauges for the one-factor storm cases", fontweight="bold")
    fig.tight_layout()
    save(fig, out, "fig5_gauge_timing")

    # ---------------- fig 6: validation ----------------
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [1.4, 1]})
    xg = {g: i for i, g in enumerate(THROUGH)}
    off = dict(zip(TR, np.linspace(-0.3, 0.3, len(TR))))
    ax[0].axhspan(-0.5, 0.5, color="#f0efec", zorder=0)
    ax[0].axhline(0, color=MUTED, lw=0.8)
    for c in TR:
        d = rc[rc.case == c]
        for r in d.itertuples():
            if np.isnan(r.dWSE_triton_minus_rating_m):
                ax[0].plot(xg[r.gauge] + off[c], 0, "x", ms=6, color=CASES[c][3])
                continue
            filled = r.hms_peak_within == "measurements"
            ax[0].plot(xg[r.gauge] + off[c], r.dWSE_triton_minus_rating_m, "o", ms=8,
                       mfc=CASES[c][3] if filled else "white", mec=CASES[c][3], mew=1.8)
    ax[0].set_xticks(range(len(THROUGH)), [f"{g}\n{gid[g]}" for g in THROUGH], fontsize=8)
    ax[0].set(ylabel="TRITON − USGS rating [m]",
              title="(a) Peak water level vs USGS rating at the HMS peak discharge")
    ax[0].grid(axis="x", visible=False)
    hl = [Line2D([], [], marker="o", ls="", ms=8, color=CASES[c][3], label=lab(c)) for c in TR]
    hl += [Line2D([], [], marker="o", ls="", ms=8, mfc="white", mec=INK2, mew=1.8, label="rating extended above "
                  "the largest measurement"),
           Line2D([], [], marker="x", ls="", ms=6, color=INK2, label="HMS peak above the rating table (not compared)")]
    ax[0].legend(handles=hl, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3)
    lim = [0, fc[["peak_triton_m3s", "peak_ref_m3s"]].max().max() * 1.08]
    ax[1].plot(lim, lim, color=MUTED, lw=0.8)
    for c in TR:
        d = fc[fc.case == c]
        if len(d):
            ax[1].plot(d.peak_ref_m3s, d.peak_triton_m3s, "o", ms=7, color=CASES[c][3], mec="white", label=lab(c))
    ax[1].set(xlim=lim, ylim=lim, aspect="equal", xlabel="HMS peak discharge [m³/s]",
              ylabel="TRITON peak discharge [m³/s]", title="(b) Peak discharge through the gauge sections")
    ax[1].text(lim[1] * 0.8, lim[1] * 0.72, "1:1", ha="left", color=MUTED)
    ax[1].legend(fontsize=7, loc="upper left")
    fig.suptitle(f"Checks: TRITON vs USGS ratings and HMS (5 gauges inside the mapped reaches, {len(TR)} cases)",
                 fontweight="bold")
    fig.tight_layout()
    save(fig, out, "fig6_validation")


if __name__ == "__main__":
    main()
