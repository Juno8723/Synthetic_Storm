"""Check TRITON water levels at the six Cahaba gauges against the USGS rating curves.

For one case:
  1. TRITON water level at each gauge = DEM at the gauge point + depth series
     (H_at_Xsec.txt, stage points of the .obs file), m NAVD88.
  2. Rating water level = USGS gauge datum + gage height that the current USGS
     rating (expanded, shift-adjusted) gives for the HMS discharge.
  3. Rating-implied discharge = the USGS rating applied to the TRITON water level.

Compared: peak water level (TRITON vs rating at the HMS peak) and peak discharge
(rating-implied vs HMS). Also flags HMS peaks above the largest USGS field
measurement (the rating is then an extension) or above the rating table.

A gauge can be a stage point in two domains (the end of one reach and the
inflow point of the next). Both are reported. At the inflow point the water
enters the grid at one cell, so the level there can be raised locally; the
value from the upstream domain ("role = through") is the main comparison.

Inputs
  data/raw/usgs_ratings/<site>_rating_exsa.rdb, <site>_field_measurements.csv, <site>_peaks.rdb
  data/raw/usgs_nwis/cahaba_sites_expanded.rdb   (gauge datum alt_va, ft NAVD88)
  HMS:   data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/<case>/
  TRITON: triton_outputs/.../gauge_inflow_mainstem/<case>/build/output/cahaba_ms_<D>_<run>/series/H_at_Xsec.txt

Writes triton_outputs/.../gauge_inflow_mainstem/<case>/review/
  rating_check.csv, rating_check.png, rating_check.txt

Usage: python docs/archive/2026-11_triton_first_runs/scripts/check_triton_gauge_inflow_mainstem_ratings.py --case RP100_all [--run RP100_all]
"""
import argparse
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

MS = "docs/archive/2026-11_triton_first_runs/triton_inputs"
INP = os.path.join(MS, "hpc_inputs")
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
RES = "docs/archive/2026-11_triton_first_runs/triton_outputs"
RAT = "data/raw/usgs_ratings"
SITES = "data/raw/usgs_nwis/cahaba_sites_expanded.rdb"
HMS = "data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/{case}/USGS_{g}_simulated_streamflow.csv"
FT, CFS = 0.3048, 0.0283168466
DOMS = ["D1", "D2", "D3", "D4", "D5", "D6"]


def read_rdb(path):
    lines = [ln for ln in open(path) if not ln.startswith("#")]
    cols = lines[0].rstrip("\n").split("\t")
    rows = [ln.rstrip("\n").split("\t") for ln in lines[2:]]
    return pd.DataFrame(rows, columns=cols)


def rating(site):
    r = read_rdb(os.path.join(RAT, f"{site}_rating_exsa.rdb"))
    gh = r.INDEP.astype(float).to_numpy()
    q = r.DEP.astype(float).to_numpy()
    rid = [ln for ln in open(os.path.join(RAT, f"{site}_rating_exsa.rdb")) if "RATING ID" in ln][0]
    return gh, q, rid.split('"')[1]


def measurements(site):
    m = pd.read_csv(os.path.join(RAT, f"{site}_field_measurements.csv"))
    m = m[m.value.notna()]
    q = m[m.reading_type == "Discharge"].groupby("field_visit_id").value.mean()
    g = m[m.reading_type == "MeanGageHeight"].groupby("field_visit_id").value.mean()
    d = pd.concat([q.rename("q_cfs"), g.rename("gh_ft")], axis=1, join="inner").dropna()
    return d


def peaks(site):
    p = read_rdb(os.path.join(RAT, f"{site}_peaks.rdb"))
    p = p.assign(q=pd.to_numeric(p.peak_va, errors="coerce"), gh=pd.to_numeric(p.gage_ht, errors="coerce"))
    return p.dropna(subset=["q"])


def read_asc(path):
    hdr = {}
    with open(path) as f:
        for _ in range(6):
            k, v = f.readline().split()
            hdr[k.lower()] = float(v)
    z = pd.read_csv(path, sep=r"\s+", header=None, skiprows=6, dtype=np.float32).to_numpy()
    return z, hdr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="RP100_all")
    ap.add_argument("--run", default=None)
    a = ap.parse_args()
    run = a.run or a.case
    base = os.path.join(RES, a.case)
    out = os.path.join(base, "review")
    os.makedirs(out, exist_ok=True)

    gs = pd.read_csv(os.path.join(SETUP, "gauges_snapped.csv"), dtype={"gage_id": str})
    dom = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv").set_index("domain")
    st = read_rdb(SITES)
    datum_ft = dict(zip(st.site_no, st.alt_va.astype(float)))

    # TRITON level series at every gauge stage point
    lev = []
    for D in DOMS:
        z, hdr = read_asc(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.dem"))
        top = hdr["yllcorner"] + z.shape[0] * hdr["cellsize"]
        obs = np.loadtxt(os.path.join(INP, "input", f"cahaba_ms_{D}", f"cahaba_ms_{D}.obs"), delimiter=",",
                         comments="%")
        ser = pd.read_csv(os.path.join(base, "build", "output", f"cahaba_ms_{D}_{run}", "series", "H_at_Xsec.txt"))
        t = ser.iloc[:, 0].to_numpy() / 3600
        for g in gs.itertuples():
            hit = np.nonzero((np.abs(obs[:, 0] - g.x_snap) < 1) & (np.abs(obs[:, 1] - g.y_snap) < 1))[0]
            if not len(hit):
                continue
            k = hit[0]
            i = int((top - g.y_snap) // hdr["cellsize"])
            j = int((g.x_snap - hdr["xllcorner"]) // hdr["cellsize"])
            role = "inflow" if np.isclose(dom.loc[D, "s_from_km"], g.s_km) else "through"
            lev.append({"gauge": g.name, "site": g.gage_id, "domain": D, "role": role, "t": t,
                        "wse": z[i, j] + ser.iloc[:, k + 1].to_numpy(), "dem": float(z[i, j])})

    rows, lines = [], []
    fig, axs = plt.subplots(2, 6, figsize=(26, 9))
    for n, g in enumerate(gs.itertuples()):
        gh_r, q_r, rid = rating(g.gage_id)
        dat_m = datum_ft[g.gage_id] * FT
        m = measurements(g.gage_id)
        pk = peaks(g.gage_id)
        h = pd.read_csv(HMS.format(case=a.case, g=g.gage_id))
        th, qh = np.arange(1, len(h) + 1, dtype=float), h.iloc[:, 1].to_numpy()  # col 2 = flow in both HMS formats
        qpk = qh.max()
        wse_rat_pk = dat_m + np.interp(qpk / CFS, q_r, gh_r) * FT
        q_meas_max = m.q_cfs.max() * CFS
        q_peak_max = pk.q.max() * CFS
        ax = axs[0, n]
        ax.plot(q_r * CFS, dat_m + gh_r * FT, "k-", lw=1, label=f"USGS rating {rid}")
        ax.plot(m.q_cfs * CFS, dat_m + m.gh_ft * FT, ".", color="0.6", ms=3, label="field measurements")
        ax.plot(pk.q * CFS, dat_m + pk.gh * FT, "x", color="tab:orange", ms=4, label="annual peaks")
        ax2 = axs[1, n]
        ax2.plot(th, dat_m + np.interp(qh / CFS, q_r, gh_r) * FT, "k--", lw=1, label="rating(HMS Q)")
        for L in [x for x in lev if x["gauge"] == g.name]:
            qi = np.interp((L["wse"] - dat_m) / FT, gh_r, q_r) * CFS
            ip = int(np.argmax(L["wse"]))
            ax.plot(np.interp(L["t"], th, qh), L["wse"], "-", lw=1, label=f"TRITON {L['domain']} ({L['role']})")
            ax2.plot(L["t"], L["wse"], "-", lw=1, label=f"TRITON {L['domain']} ({L['role']})")
            rows.append({"gauge": g.name, "site": g.gage_id, "domain": L["domain"], "role": L["role"],
                         "datum_m": round(dat_m, 2), "dem_at_gauge_m": round(L["dem"], 2),
                         "rating_id": rid, "rating_top_q_m3s": round(q_r.max() * CFS, 1),
                         "max_measured_q_m3s": round(q_meas_max, 1), "max_annual_peak_q_m3s": round(q_peak_max, 1),
                         "hms_peak_q_m3s": round(qpk, 1),
                         "hms_peak_within": ("measurements" if qpk <= q_meas_max else
                                             "rating table" if qpk <= q_r.max() * CFS else "beyond rating"),
                         # above the rating table the rating level is unknown (np.interp would clip): NaN
                         "rating_wse_at_hms_peak_m": round(wse_rat_pk, 2) if qpk <= q_r.max() * CFS else np.nan,
                         "triton_max_wse_m": round(L["wse"].max(), 2),
                         "dWSE_triton_minus_rating_m": (round(L["wse"].max() - wse_rat_pk, 2) if qpk <= q_r.max() * CFS
                                                        else np.nan),
                         # rating cannot give Q above its top stage: report NaN there
                         "rating_implied_peak_q_m3s": (round(qi.max(), 1) if L["wse"].max() < dat_m + gh_r.max() * FT
                                                       else np.nan),
                         "q_ratio_implied_over_hms": (round(qi.max() / qpk, 3) if L["wse"].max() < dat_m + gh_r.max() * FT
                                                      else np.nan),
                         "triton_peak_time_h": round(L["t"][ip], 2), "hms_peak_time_h": th[np.argmax(qh)]})
        ax.axvline(qpk, color="tab:red", lw=0.6, ls=":")
        ax.set(title=f"{g.name} {g.gage_id}", xlabel="Q [m³/s]", ylabel="water level [m NAVD88]",
               xlim=(0, max(qpk, q_meas_max) * 1.3))
        ax.legend(fontsize=6)
        ax2.set(xlim=(0, 96), xlabel="hour", ylabel="water level [m NAVD88]")
        ax2.legend(fontsize=6)
    fig.suptitle(f"{a.case}: TRITON water level vs USGS rating at the HMS discharge")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "rating_check.png"), dpi=80)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(out, "rating_check.csv"), index=False)
    cols = ["gauge", "domain", "role", "hms_peak_q_m3s", "hms_peak_within", "rating_wse_at_hms_peak_m",
            "triton_max_wse_m", "dWSE_triton_minus_rating_m", "rating_implied_peak_q_m3s",
            "q_ratio_implied_over_hms", "triton_peak_time_h", "hms_peak_time_h"]
    txt = df[cols].to_string(index=False)
    lines.append(f"{a.case} (run {run}): TRITON max water level vs USGS rating at the HMS peak discharge")
    lines.append(txt)
    open(os.path.join(out, "rating_check.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
