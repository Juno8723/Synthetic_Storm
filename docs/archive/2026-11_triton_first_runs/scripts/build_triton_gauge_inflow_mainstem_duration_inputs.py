"""TRITON hydrographs + huv cfgs for the Cahaba main-stem storm-duration cases.

Cases: RP100_D6h, RP100_D96h (100-yr, All Cases p50; only the duration differs
from RP100_all). HMS results: data/03_hms_outputs/.../<case>/ (HMS team
confirmed the runs 2026-11-20).

build_triton_gauge_inflow_mainstem_inputs.py rewrites every domain file (dem, mann,
src, ...), so it is not re-run. This script repeats ONLY its flow rules, with
no changes:
  - celerity c = 1 / slope of the HMS peak time vs main-stem distance fit at
    MtnBrook..Helena,
  - reach local flow dQ(t) = Q_dn(t) - Q_up(t - L/c), negatives set to 0,
  - junction flow q_j = w_j * dQ (drainage-area ratio, no time shift),
  - nesting-point inflow = translated Helena flow + upstream junction flows,
  - t = 0 h row repeats the first HMS value; no base flow.
The new cases are 360 h long (HMS sends 15 days), so the hyg covers 0..360 h;
sim_duration stays 96 h, as in every other case.

Check: --verify rebuilds RP100_all for every domain and compares it to the
existing .hyg (it must match to the printed 4 decimals).

The cfgs are copies of the RP100_Q1_huv cfgs (same terrain, sources, outputs:
print_option=huv, print_interval 86400) with the case name swapped. The
outputs go to output/cahaba_ms_<D>_<case>_huv, so nothing on the HPC is
overwritten.

Writes (refuses to overwrite) in gauge_inflow_mainstem_6domains/hpc_inputs/:
  input/cahaba_ms_<D>/cahaba_ms_<D>_<case>.hyg, ..._<case>_huv.cfg
  flows_summary_duration.csv
  upload/cahaba_ms_duration_upload.tar.gz  (extract in <TRITON_HPC_DIR>)
"""
import argparse
import os
import tarfile

import numpy as np
import pandas as pd

MS = "docs/archive/2026-11_triton_first_runs/triton_inputs"
ROOT = os.path.join(MS, "hpc_inputs")
SETUP = "data/04_triton_inputs/03150202_Cahaba/gauge_inflow_mainstem/setup"
HMS = "data/03_hms_outputs/03150202_Cahaba/Cahaba_Simulated_Hydrographs/{case}/USGS_{g}_simulated_streamflow.csv"
NAME = "cahaba_ms"
CASES = ["RP100_D6h", "RP100_D96h"]
TEMPLATE = "RP100_Q1"
FIT_GAUGES = ["MtnBrook", "CahabaHts", "Hoover", "Acton", "Helena"]
REACHES = [("MtnBrook", "CahabaHts"), ("CahabaHts", "Acton"), ("Acton", "Helena"), ("Helena", "Centreville")]


def read_hms(case, g):
    # 24-hr cases: DateTime,Simulated_Streamflow,...; duration cases: datetime,streamflow
    q = pd.read_csv(HMS.format(case=case, g=g)).iloc[:, 1].to_numpy(float)
    return np.r_[q[0], q]


def shift(q, t, dt):
    return np.interp(t - dt, t, q, left=q[0], right=q[-1])


def flows_for(case, gs, jn):
    gid, s_g = gs.gage_id.to_dict(), gs.s_km.to_dict()
    Q = {k: read_hms(case, gid[k]) for k in gs.index}
    t = np.arange(len(next(iter(Q.values()))), dtype=float)
    tp = np.array([t[np.argmax(Q[k])] for k in FIT_GAUGES])
    sp = np.array([s_g[k] for k in FIT_GAUGES])
    c = 1.0 / np.polyfit(sp, tp, 1)[0]
    dq, rows = {}, []
    for up, dn in REACHES:
        d = Q[dn] - shift(Q[up], t, (s_g[dn] - s_g[up]) / c)
        neg = -d[d < 0].sum()
        dq[(up, dn)] = np.maximum(d, 0.0)
        rows.append({"case": case, "celerity_ms": round(c / 3.6, 3),
                     "fit_r": round(np.corrcoef(sp, tp)[0, 1], 3), "reach": f"{up}->{dn}",
                     "lag_h": round((s_g[dn] - s_g[up]) / c, 2), "dQ_peak_m3s": round(d.max(), 1),
                     "clipped_volume_pct_of_dQ": round(neg / d[d > 0].sum() * 100, 1),
                     "clipped_volume_pct_of_Qdn": round(neg / Q[dn].sum() * 100, 2)})
    qj = {r.junction: r.w * dq[(r.reach_from, r.reach_to)] for r in jn.itertuples()}
    return dict(t=t, Q=Q, qj=qj, c=c), rows


def domain_hyg(d, F, gs, jn):
    s_g = gs.s_km.to_dict()
    t = F["t"]
    jd = jn[(jn.s_km > d.s_from_km) & (jn.s_km <= d.s_to_km + d.end_beyond_map_km)]
    start = d["from"]
    if start in gs.index:
        q = F["Q"][start].copy()
    else:
        q = shift(F["Q"]["Helena"], t, (d.s_from_km - s_g["Helena"]) / F["c"])
        for r in jn[(jn.reach_from == "Helena") & (jn.s_km < d.s_from_km)].itertuples():
            q += shift(F["qj"][r.junction], t, (d.s_from_km - r.s_km) / F["c"])
    names = ["inflow_" + start] + list(jd.junction)
    M = np.column_stack([t, q] + [F["qj"][j] for j in jd.junction])
    return names, M


def hyg_text(D, case, names, M):
    import io
    b = io.StringIO()
    b.write(f"% {D} {case}: HMS-derived inflow + junction local flows [m3/s], no base flow\n")
    b.write("% time_h " + " ".join(names) + "\n")
    np.savetxt(b, M, fmt="%.4f", delimiter=",")
    return b.getvalue()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true", help="only rebuild RP100_all and compare")
    a = ap.parse_args()

    dom = pd.read_csv("docs/archive/2026-11_triton_first_runs/triton_inputs/setup/domains_proposal.csv")
    gs = pd.read_csv(os.path.join(SETUP, "gauges_snapped.csv"), dtype={"gage_id": str}).set_index("name")
    jn = pd.read_csv(os.path.join(SETUP, "junctions.csv"))
    jn["reach_from"] = jn.reach_from.replace({"Hoover": "CahabaHts"})
    jn["reach_to"] = jn.reach_to.replace({"Hoover": "Acton"})
    jn["w"] = jn.A_total_km2 / jn.groupby(["reach_from", "reach_to"]).A_total_km2.transform("sum")
    inp = os.path.join(ROOT, "input")

    if a.verify:
        F, _ = flows_for("RP100_all", gs, jn)
        bad = 0
        for _, d in dom.iterrows():
            D = d.domain
            names, M = domain_hyg(d, F, gs, jn)
            new = hyg_text(D, "RP100_all", names, M)
            old = open(os.path.join(inp, f"{NAME}_{D}", f"{NAME}_{D}_RP100_all.hyg")).read()
            src_n = sum(1 for ln in open(os.path.join(inp, f"{NAME}_{D}", f"{NAME}_{D}.src"))
                        if not ln.startswith("%"))
            ok = new == old and src_n == len(names)
            bad += not ok
            print(f"{D}: {'identical' if ok else 'DIFFERENT'} ({len(names)} sources, .src {src_n})")
        raise SystemExit(1 if bad else 0)

    targets = [os.path.join(inp, f"{NAME}_{D}", f"{NAME}_{D}_{c}{ext}")
               for D in dom.domain for c in CASES for ext in (".hyg", "_huv.cfg")]
    tar = os.path.join(ROOT, "upload", f"{NAME}_duration_upload.tar.gz")
    fs_path = os.path.join(ROOT, "flows_summary_duration.csv")
    exist = [p for p in targets + [tar, fs_path] if os.path.exists(p)]
    if exist:
        raise SystemExit(f"{len(exist)} targets already exist (e.g. {exist[0]}); not overwriting")

    written, fsum = [], []
    for case in CASES:
        F, rows = flows_for(case, gs, jn)
        fsum += rows
        for _, d in dom.iterrows():
            D = d.domain
            names, M = domain_hyg(d, F, gs, jn)
            rel_h = os.path.join("input", f"{NAME}_{D}", f"{NAME}_{D}_{case}.hyg")
            with open(os.path.join(ROOT, rel_h), "w") as f:
                f.write(hyg_text(D, case, names, M))
            tpl = open(os.path.join(inp, f"{NAME}_{D}", f"{NAME}_{D}_{TEMPLATE}_huv.cfg")).read()
            assert tpl.count(TEMPLATE) == 3, (D, tpl.count(TEMPLATE))   # header, output, hyg
            cfg = tpl.replace(TEMPLATE, case).replace(
                "# Output settings changed by docs/archive/2026-11_triton_first_runs/scripts/make_triton_gauge_inflow_mainstem_huv_cfgs.py",
                "# Output settings changed by docs/archive/2026-11_triton_first_runs/scripts/make_triton_gauge_inflow_mainstem_huv_cfgs.py\n"
                "# Duration case: hyg + cfg by docs/archive/2026-11_triton_first_runs/scripts/build_triton_gauge_inflow_mainstem_duration_inputs.py", 1)
            assert "sim_duration=345600" in cfg
            rel_c = os.path.join("input", f"{NAME}_{D}", f"{NAME}_{D}_{case}_huv.cfg")
            with open(os.path.join(ROOT, rel_c), "w") as f:
                f.write(cfg)
            written += [rel_h, rel_c]
    pd.DataFrame(fsum).to_csv(fs_path, index=False)
    with tarfile.open(tar, "w:gz") as tz:
        for rel in written:
            tz.add(os.path.join(ROOT, rel), arcname=rel)
    print(pd.DataFrame(fsum).to_string(index=False))
    print(f"{len(written)} files; upload: {tar} ({os.path.getsize(tar) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
